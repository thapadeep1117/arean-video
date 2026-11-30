"""Export a plain SRT alongside the burned-in captions (for re-editing / YouTube)."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
from timeline import SEGS, BADGES


def ts(t):
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = int(t % 60)
    ms = int(round((t - int(t)) * 1000))
    if ms == 1000:
        s, ms = s + 1, 0
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def main():
    os.makedirs("video", exist_ok=True)
    rows, n = [], 0
    for idx, (a, b, cards) in enumerate(SEGS):
        if idx in BADGES:
            b0, b1 = BADGES[idx]
            n += 1
            rows.append(f"{n}\n{ts(b0)} --> {ts(b1)}\n{re.sub(r'[*]', '', cards[0])}\n")
            continue
        w = [max(6, len(re.sub(r"[*]", "", c))) for c in cards]
        tot = sum(w)
        gap = 0.05 if len(cards) > 1 else 0.0
        usable = (b - a) - gap * (len(cards) - 1)
        t = a
        for c, wg in zip(cards, w):
            d = usable * wg / tot
            n += 1
            rows.append(f"{n}\n{ts(t)} --> {ts(t + d)}\n{re.sub(r'[*]', '', c)}\n")
            t += d + gap
    with open("video/captions-hi.srt", "w", encoding="utf-8") as f:
        f.write("\n".join(rows))
    print(f"video/captions-hi.srt  ({n} cues)")


if __name__ == "__main__":
    main()
