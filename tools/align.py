"""
Aligns caption sentences to the voiceover.

Hindi speech duration tracks SYLLABLES (aksharas), not characters, and
sentence boundaries land on real pauses. So:
  1. weight each sentence by akshara count (+ punctuation pauses),
  2. estimate boundaries proportionally,
  3. snap each boundary to the nearest detected silence via a DP that keeps
     boundaries monotonic, penalises big moves, and allows a boundary to sit
     off-pause when nothing is close enough.
"""

from __future__ import annotations

VOWEL_IND = set("अआइईउऊऋॠएऐओऔ")
MATRAS = set("ािीुूृॄेैोौॉ")
VIRAMA = "्"
NUKTA = "़"
IGNORE = set("ंःँॐ")
CONSONANTS = set(
    "कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसह"
    "क़ख़ग़ज़ड़ढ़फ़य़ळ"
)
PUNCT_PAUSE = {"।": 1.0, ",": 0.45, "...": 0.9, "—": 0.4, "?": 0.6, "!": 0.6}


def aksharas(text: str) -> float:
    """Approximate syllable count of a Devanagari string, plus punctuation weight."""
    t = text.replace("^", "")
    n = 0.0
    i = 0
    L = len(t)
    while i < L:
        ch = t[i]
        if ch in VIRAMA or ch in IGNORE or ch in MATRAS or ch in NUKTA:
            i += 1
            continue
        if ch in CONSONANTS:
            # look past nukta for a virama -> this consonant joins the next cluster
            j = i + 1
            if j < L and t[j] in NUKTA:
                j += 1
            if j < L and t[j] == VIRAMA:
                i = j + 1          # consumed the virama; next consonant counts
                continue
            n += 1.0
            i += 1
            continue
        if ch in VOWEL_IND:
            n += 1.0
            i += 1
            continue
        if ch in PUNCT_PAUSE:
            n += PUNCT_PAUSE[ch]
            i += 1
            continue
        i += 1
    return max(n, 1.0)


def align(sentences, speech_start, speech_end, pause_starts,
          max_snap=2.6, off_pause_cost=0.55):
    """Return list of (start, end) per sentence."""
    weights = [sum(aksharas(line[0]) for line in s) for s in sentences]
    total = sum(weights)
    span = speech_end - speech_start
    est = []
    acc = 0.0
    for w in weights:
        acc += w
        est.append(speech_start + span * acc / total)
    est[-1] = speech_end

    cands = sorted(p for p in pause_starts if speech_start < p < speech_end)
    n = len(est)
    INF = float("inf")
    # dp[i][k]: cost of assigning boundary i (0..n-1) to candidate k
    dp = [[INF] * (len(cands) + 1) for _ in range(n)]
    back = [[None] * (len(cands) + 1) for _ in range(n)]

    def cost(i, k):
        if k == len(cands):                      # "free" boundary at estimate
            if i == n - 1:
                return 0.0
            return off_pause_cost * 3.0
        d = abs(cands[k] - est[i])
        if i == n - 1:
            return 6.0 + d * 0.5                 # last boundary should be speech_end
        if d > max_snap:
            return INF
        return d

    for k in range(len(cands) + 1):
        if cands[k] if k < len(cands) else None:
            dp[0][k] = cost(0, k)
    for i in range(1, n):
        for k in range(len(cands) + 1):
            c = cost(i, k)
            if c >= INF:
                continue
            best, bk = INF, None
            for pk in range(k + 1):
                if dp[i - 1][pk] >= INF:
                    continue
                # forbid choosing the same pause twice
                if pk == k and k != len(cands):
                    continue
                if dp[i - 1][pk] < best:
                    best, bk = dp[i - 1][pk], pk
            if bk is not None:
                dp[i][k] = c + best
                back[i][k] = bk

    kmax = min(range(len(cands) + 1), key=lambda k: dp[n - 1][k])
    chosen = [None] * n
    k = kmax
    for i in range(n - 1, -1, -1):
        chosen[i] = cands[k] if k < len(cands) else est[i]
        k = back[i][k]
        if i > 0 and k is None:
            # fall back to estimates for the remainder
            for j in range(i - 1, -1, -1):
                chosen[j] = est[j]
            break
    times = []
    start = speech_start
    for i, b in enumerate(chosen):
        times.append((start, b if i < n - 1 else speech_end))
        start = b if i < n - 1 else speech_end
    return times, est
