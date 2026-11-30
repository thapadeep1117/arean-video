"""Generate the styled ASS caption track (Devanagari, gold emphasis runs)."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
from timeline import SEGS, BADGES, HOOK, CTA, W, H, VIDEO_DURATION

GOLD = "&H004AD2FF&"      # #FFD24A  (ASS is BGR)
WHITE = "&H00FFFFFF&"
OUT = "work/captions.ass"

HEADER = f"""[Script Info]
Title: Ravana Final Teaching - Hindi Short
ScriptType: v4.00+
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
PlayResX: {W}
PlayResY: {H}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Mukta ExtraBold,76,{WHITE},&H000000FF,&H00100A06&,&H96000000&,0,0,0,0,100,100,0,0,1,6,3,2,80,80,420,1
Style: Hook,Rozha One,92,&H0046D8FF&,&H000000FF,&H00120A04&,&HB4000000&,0,0,0,0,100,100,0,0,1,6,4,8,80,80,0,1
Style: Badge,Rozha One,150,&H004AD2FF&,&H000000FF,&H00140A02&,&HC8000000&,0,0,0,0,100,100,0,0,1,9,6,5,60,60,0,1
Style: CTA,Mukta ExtraBold,60,{WHITE},{WHITE},&H001721E6&,&HB4000000&,0,0,0,0,100,100,0,0,3,24,0,5,60,60,0,1
Style: Sub,Mukta Bold,48,&H00E8F4FF&,&H000000FF,&H00100A06&,&H96000000&,0,0,0,0,100,100,0,0,1,4,2,5,80,80,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def ts(t):
    t = max(0.0, t)
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def plain(card):
    return re.sub(r"\*", "", card)


def styled(card):
    """Turn *word* runs into gold colour overrides."""
    parts = card.split("*")
    out = []
    for i, p in enumerate(parts):
        if not p:
            continue
        if i % 2 == 1:
            out.append("{\\c" + GOLD + "\\b1}" + p + "{\\c" + WHITE + "\\b0}")
        else:
            out.append(p)
    return "".join(out)


def main():
    os.makedirs("work", exist_ok=True)
    ev = []

    # ---- opening hook -------------------------------------------------
    h0, h1, htxt = HOOK
    ev.append(
        f"Dialogue: 3,{ts(h0)},{ts(h1)},Hook,,0,0,0,,"
        "{\\an8\\pos(540,250)\\fad(320,320)\\fscx86\\fscy86\\t(0,420,\\fscx100\\fscy100)}"
        + htxt
    )

    # ---- captions -----------------------------------------------------
    for idx, (a, b, cards) in enumerate(SEGS):
        if idx in BADGES:
            b0, b1 = BADGES[idx]
            txt = plain(cards[0])
            ev.append(
                f"Dialogue: 4,{ts(b0)},{ts(b1)},Badge,,0,0,0,,"
                "{\\an5\\pos(540,900)\\fad(90,110)\\fscx60\\fscy60\\t(0,220,\\fscx112\\fscy112)"
                "\\t(220,420,\\fscx100\\fscy100)}" + txt
            )
            continue

        weights = [max(6, len(plain(c))) for c in cards]
        total = sum(weights)
        span = b - a
        gap = 0.05 if len(cards) > 1 else 0.0
        usable = span - gap * (len(cards) - 1)
        t = a
        for c, wgt in zip(cards, weights):
            d = usable * wgt / total
            c0, c1 = t, t + d
            t = c1 + gap
            margin = 570 if idx == len(SEGS) - 1 else 420
            body = "\\N".join(styled(line) for line in c.split("\n"))
            ev.append(
                f"Dialogue: 2,{ts(c0)},{ts(c1)},Cap,,0,0,{margin},,"
                "{\\fad(110,110)\\fscx94\\fscy94\\t(0,170,\\fscx100\\fscy100)}" + body
            )

    # ---- closing CTA --------------------------------------------------
    c0, c1 = CTA
    ev.append(
        f"Dialogue: 5,{ts(c0)},{ts(c1)},CTA,,0,0,0,,"
        "{\\an5\\pos(540,1520)\\fad(260,200)\\fscx88\\fscy88\\t(0,300,\\fscx100\\fscy100)"
        "\\t(300,1400,\\fscx104\\fscy104)}सब्सक्राइब करें"
    )
    ev.append(
        f"Dialogue: 5,{ts(c0 + 0.35)},{ts(c1)},Sub,,0,0,0,,"
        "{\\an5\\pos(540,1640)\\fad(300,200)}नई कहानी हर रोज़"
    )

    with open(OUT, "w", encoding="utf-8") as f:
        f.write(HEADER)
        f.write("\n".join(ev))
        f.write("\n")
    print(f"wrote {OUT}  ({len(ev)} events, last out {ts(c1)})")


if __name__ == "__main__":
    main()
