#!/usr/bin/env python3
"""align.py — word/sentence timing for the voiceover.

1. decodes the VO to 16 kHz mono PCM with the bundled ffmpeg
2. finds every pause >= 0.28 s (silence envelope, 40 ms frames, 120 ms smoothing)
3. aligns the 16 sentences of the script onto those pauses with a DP that keeps
   each sentence's spoken duration proportional to its Devanagari syllable weight

Writes build/timeline.json: {duration, sentences:[{text, start, end, chunks}]}
"""
import json
import os
import re
import subprocess
import sys
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VO = "ElevenLabs_audio_elevenlabs-v4_एक ऐसा योद्धा, _2026-12-01T03_37_32.mp3"

SCRIPT = [
    "एक ऐसा योद्धा, जिसके पास जन्म से कवच और कुंडल थे...",
    "लेकिन पूरी ज़िंदगी उसे पहचान और सम्मान के लिए लड़ना पड़ा।",
    "कर्ण महाभारत के सबसे महान धनुर्धरों में से एक थे।",
    "लेकिन जन्म के तुरंत बाद ही उन्हें त्याग दिया गया, और बड़े होने पर भी उन्हें यह कहकर ठुकराया गया कि वे सूतपुत्र हैं।",
    "योग्यता होने के बावजूद समाज ने उन्हें वह जगह नहीं दी जिसके वे हक़दार थे।",
    "जब दुर्योधन ने उन्हें मित्रता और सम्मान दिया, तो कर्ण ने अपना पूरा जीवन उसी मित्रता और वचन को सौंप दिया।",
    "यहाँ तक कि जब भगवान श्रीकृष्ण ने उन्हें सच्चाई बताई और पांडवों की ओर आने का अवसर दिया, तब भी कर्ण ने अपने मित्र का साथ नहीं छोड़ा।",
    "कर्ण जानते थे कि वे एक ऐसे पक्ष के साथ खड़े हैं जहाँ हार का खतरा बड़ा है...",
    "लेकिन उनके लिए वचन और स्वाभिमान, जीत और हार से बढ़कर थे।",
    "आज हमारी ज़िंदगी में भी कई बार हालात न्यायपूर्ण नहीं होते।",
    "कभी मेहनत का फल देर से मिलता है, कभी लोग हमें गलत समझते हैं...",
    "और कभी हमें अपने सिद्धांतों और रिश्तों के बीच कठिन चुनाव करना पड़ता है।",
    "इस कहानी की सबसे बड़ी सीख क्या है?",
    "ज़िंदगी हमेशा हमारे हिसाब से न्याय नहीं करती...",
    "लेकिन हम किस तरह निभाते हैं, किसके साथ खड़े रहते हैं, और कठिन समय में अपना चरित्र नहीं खोते—यही हमारी असली पहचान बनाता है।",
    "ऐसी ही पौराणिक कहानियों के लिए सब्सक्राइब करें।",
]

# subtitle chunks: sentence index -> list of on-screen lines (timed proportionally
# inside the sentence, snapped by syllable weight)
CHUNKS = {
    0: ["एक ऐसा योद्धा, जिसके पास", "जन्म से कवच और कुंडल थे..."],
    1: ["लेकिन पूरी ज़िंदगी उसे", "पहचान और सम्मान के लिए", "लड़ना पड़ा।"],
    2: ["कर्ण महाभारत के सबसे", "महान धनुर्धरों में से एक थे।"],
    3: ["लेकिन जन्म के तुरंत बाद ही", "उन्हें त्याग दिया गया,", "और बड़े होने पर भी उन्हें यह", "कहकर ठुकराया गया", "कि वे सूतपुत्र हैं।"],
    4: ["योग्यता होने के बावजूद", "समाज ने उन्हें वह जगह", "नहीं दी जिसके वे हक़दार थे।"],
    5: ["जब दुर्योधन ने उन्हें", "मित्रता और सम्मान दिया,", "तो कर्ण ने अपना पूरा जीवन", "उसी मित्रता और वचन को", "सौंप दिया।"],
    6: ["यहाँ तक कि जब भगवान", "श्रीकृष्ण ने उन्हें सच्चाई बताई", "और पांडवों की ओर आने का", "अवसर दिया, तब भी कर्ण ने", "अपने मित्र का साथ", "नहीं छोड़ा।"],
    7: ["कर्ण जानते थे कि वे एक", "ऐसे पक्ष के साथ खड़े हैं", "जहाँ हार का खतरा बड़ा है..."],
    8: ["लेकिन उनके लिए वचन और", "स्वाभिमान, जीत और हार से", "बढ़कर थे।"],
    9: ["आज हमारी ज़िंदगी में भी", "कई बार हालात", "न्यायपूर्ण नहीं होते।"],
    10: ["कभी मेहनत का फल", "देर से मिलता है,", "कभी लोग हमें", "गलत समझते हैं..."],
    11: ["और कभी हमें अपने", "सिद्धांतों और रिश्तों के बीच", "कठिन चुनाव करना पड़ता है।"],
    12: ["इस कहानी की सबसे", "बड़ी सीख क्या है?"],
    13: ["ज़िंदगी हमेशा हमारे", "हिसाब से न्याय नहीं करती..."],
    14: ["लेकिन हम किस तरह निभाते हैं,", "किसके साथ खड़े रहते हैं,", "और कठिन समय में अपना", "चरित्र नहीं खोते—", "यही हमारी असली पहचान", "बनाता है।"],
    15: ["ऐसी ही पौराणिक कहानियों के", "लिए सब्सक्राइब करें।"],
}


def weight(s):
    s = re.sub(r'[.,;:—"\'?!|।]', "", s)
    matras = len(re.findall(r"[\u093e-\u094c\u0951\u0952]", s))
    base = len(re.findall(r"[\u0900-\u097F]", s))
    return base + 0.55 * matras


def decode(ff, src, dst):
    subprocess.run([ff, "-y", "-hide_banner", "-loglevel", "error", "-i", src,
                    "-ac", "1", "-ar", "16000", dst], check=True)
    with wave.open(dst) as w:
        sr, n = w.getframerate(), w.getnframes()
        a = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32) / 32768.0
    return a, sr


def pauses(a, sr):
    win, hop = int(0.04 * sr), int(0.01 * sr)
    frames = np.lib.stride_tricks.sliding_window_view(a, win)[::hop]
    db = 20 * np.log10(np.sqrt((frames ** 2).mean(axis=1) + 1e-12))
    k = 12
    db = np.convolve(db, np.ones(k) / k, mode="same")
    quiet = db < -34.0
    runs, i = [], 0
    while i < len(quiet):
        if quiet[i]:
            j = i
            while j < len(quiet) and quiet[j]:
                j += 1
            if (j - i) * 0.01 >= 0.28:
                runs.append([i * 0.01, j * 0.01])
            i = j
        else:
            i += 1
    merged = []
    for s, e in runs:
        if merged and s - merged[-1][1] < 0.08:
            merged[-1][1] = e
        else:
            merged.append([s, e])
    return merged


def align(gaps, dur, wts, n):
    """DP: put n-1 sentence breaks on gap indices, minimising duration/weight error."""
    rate = sum(wts) / sum(wts) * (dur / sum(wts))
    nG = len(gaps)
    idx = None
    for _ in range(60):
        INF = 1e18
        dp = [[INF] * nG for _ in range(n - 1)]
        back = [[-1] * nG for _ in range(n - 1)]
        for j in range(nG):
            exp = wts[0] * rate
            dp[0][j] = ((gaps[j][0] - exp) / exp) ** 2 * 100
        for i in range(1, n - 1):
            for j in range(nG):
                exp = wts[i] * rate
                for k in range(j):
                    d = gaps[j][0] - gaps[k][1]
                    c = dp[i - 1][k] + ((d - exp) / exp) ** 2 * 100
                    if c < dp[i][j]:
                        dp[i][j], back[i][j] = c, k
        exp = wts[-1] * rate
        best, bj = INF, -1
        for j in range(nG):
            c = dp[n - 2][j] + ((dur - gaps[j][1] - exp) / exp) ** 2 * 100
            if c < best:
                best, bj = c, j
        chain = [bj]
        for i in range(n - 2, 0, -1):
            bj = back[i][bj]
            chain.append(bj)
        idx = chain[::-1]
        segs = [[0.0, gaps[idx[0]][0]]]
        for k in range(len(idx) - 1):
            segs.append([gaps[idx[k]][1], gaps[idx[k + 1]][0]])
        segs.append([gaps[idx[-1]][1], dur])
        newrate = sum(e - s for s, e in segs) / sum(wts)
        if abs(newrate - rate) < 1e-5:
            rate = newrate
            break
        rate = newrate
    return segs


def main():
    ff = os.environ.get("FF") or __import__("imageio_ffmpeg").get_ffmpeg_exe()
    os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
    wav = os.path.join(ROOT, "build", "vo16k.wav")
    a, sr = decode(ff, os.path.join(ROOT, VO), wav)
    dur = len(a) / sr
    gaps = pauses(a, sr)
    gaps = [g for g in gaps if g[1] < dur - 0.05]  # drop trailing silence
    wts = [weight(s) for s in SCRIPT]
    segs = align(gaps, dur, wts, len(SCRIPT))

    out = {"duration": dur, "vo": VO, "sentences": []}
    for i, (s, e) in enumerate(segs):
        lines = CHUNKS[i]
        # split points inside the sentence: prefer real pauses, else syllable weight
        inner = [g for g in gaps if g[0] > s + 0.15 and g[1] < e - 0.15]
        if len(inner) == len(lines) - 1:
            cuts = [s] + [round((g[0] + g[1]) / 2.0, 3) for g in inner] + [e]
        else:
            lw = np.array([weight(l) for l in lines], dtype=float)
            lw /= lw.sum()
            cuts = list(np.concatenate([[0.0], np.cumsum(lw)]) * (e - s) + s)
            cuts[-1] = e
        chunks = [{"text": lines[k], "start": round(float(cuts[k]), 3),
                   "end": round(float(cuts[k + 1]), 3)} for k in range(len(lines))]
        out["sentences"].append({"i": i, "text": SCRIPT[i], "start": round(s, 3),
                                 "end": round(e, 3), "chunks": chunks})
    with open(os.path.join(ROOT, "build", "timeline.json"), "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    print(f"duration {dur:.2f}s  pauses {len(gaps)}  sentences {len(segs)}")
    for s, (a_, b_) in zip(SCRIPT, segs):
        print(f"  {a_:6.2f}-{b_:6.2f}  {s[:52]}")


if __name__ == "__main__":
    main()
