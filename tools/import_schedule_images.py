#!/usr/bin/env python3
"""Turn the organisers' per-session thumbnails into web images for the schedule.

    python3 -I tools/import_schedule_images.py DIR [DIR ...]

DIR is a folder (searched recursively) with the downloaded Butai / Dojo / Panel thumbnails.
For every entry in MAP it writes, into images/schedule/:
    <slug>.webp     the full picture, longest side <= 1000 px (shown when a card is expanded)
    <slug>-t.webp   240x240 thumbnail (centre/top crop, or letterboxed for banners and logos)
and records which sessions use it in images/schedule/map.json, which build_schedule.py reads.
EXIF and other metadata are stripped. Needs ImageMagick (`magick`). Run it before
tools/build_schedule.py. Sessions are found in schedule-data.js by (day, stage, title text).
"""
import json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "images" / "schedule"
CREAM = "#F4E7CF"

# (text in the source file name, slug, [(day, stage, text in the session title)], options)
# options: "contain" = letterbox the thumbnail instead of cropping (banners, logos, text);
#          "center" = crop around the centre instead of the top (portrait shots, default for landscape);
#          "west" = crop from the left edge (the person is on the left of a wide shot);
#          "split:F" = the source is two photos side by side meeting at F of the width: the
#          thumbnail shows each one cropped into half of the square.
# Left out on purpose: the Shidenryu thumbnails (too small, the site's tile is used) and
# (An earlier "Live Manga challenge.jpeg" was byte-identical to the Anime Matchmaker picture; the
# replacement "18.50_Live Manga challenge.jpeg" is used below.)
MAP = [
    # Butai
    ("Inauguration", "inauguration", [("sat", "butai", "Japan Habba Inauguration")], ""),
    ("Sat_10_30_Wadaiko", "wadaiko", [("sat", "butai", "Wadaiko"), ("sun", "butai", "Wadaiko")], ""),
    ("Sat_12_15_Kagami", "kagami-no-melody", [("sat", "butai", "Kagami no Melody")], ""),
    ("Sat_16_35_Song&Sword", "song-and-sword", [("sat", "butai", "Song and Sword")], "split:0.635"),
    ("Sat_12_45_J-Hind", "j-hind", [("sat", "butai", "J-Hind")], "center"),
    ("Sat_12_50_Catch the wave", "catch-the-wave", [("sat", "butai", "Catch the Wave")], ""),
    ("Sat_15_10_Para Para", "para-para", [("sat", "butai", "Para Para"), ("sun", "butai", "Para Para")], "contain"),
    ("Sat_15_40_Kyokushin Karate", "kyokushin-karate", [("sat", "butai", "Kyokushin Karate"), ("sun", "butai", "Kyokushin Karate")], ""),
    ("Sat_16_45_Bangalore Kei On Bu", "bangalore-kei-on-bu", [("sat", "butai", "Bangalore Kei-on Bu"), ("sun", "butai", "Bangalore Kei-on Bu")], ""),
    ("Sat_17_10_Harima", "harima-duo", [("sat", "butai", "Harima Duo")], ""),
    ("Sat_17_40_Kyoukai", "kyoukai-no-shometsu", [("sat", "butai", "Kyoukai No Shometsu"), ("sun", "butai", "Kyoukai No Shometsu")], "center"),
    ("Sat_18_15_J-pop", "j-pop-unplugged", [("sat", "butai", "J-Pop Unplugged"), ("sun", "butai", "J-Pop Unplugged")], ""),
    ("Sat_18_40_SNRC Drama", "snrc-drama", [("sat", "butai", "SNRC Drama")], "contain"),
    ("Sat_18_35_Retro", "japanizic-boy", [("sat", "butai", "Japanizic Boy"), ("sun", "butai", "Japanizic Boy")], ""),
    ("Sun_12_50_Japanese song covers", "qubila", [("sun", "butai", "Qubila")], ""),
    ("Sun_17_15_Yuusha", "yuusha-mixed-nuts", [("sun", "butai", "Yuusha Mixed Nuts")], ""),
    ("Sun_17_35_Royal Echo", "royal-echo", [("sun", "butai", "Royal Echo")], ""),
    ("Sun_18_35_Kyokushinkan", "kyokushinkan-karate", [("sun", "butai", "Kyokushinkan")], ""),
    ("Sun_18_50_Aromatica", "aromatica", [("sun", "butai", "AROMATICA")], ""),
    ("Sun_19_15_Coconut", "coconut-comets", [("sun", "butai", "Coconut Comets")], ""),
    # Dojo
    ("Pinan Kata", "pinan-kata", [("sat", "dojo", "Vinayak")], ""),
    ("Cosplay Workshop", "special-fx-makeup", [("sat", "dojo", "Special FX Makeup")], ""),
    ("Kobudo", "okinawa-kobudo", [("sat", "dojo", "Okinawa Traditional Kobudo")], "contain"),
    ("Ohara School", "ikebana-ohara", [("sat", "dojo", "Ikebana: Ohara")], "contain"),
    ("Kamishibai", "kamishibai", [("sat", "dojo", "Kamishibai")], ""),
    ("Sougetsu Ikebana", "ikebana-sogetsu", [("sun", "dojo", "Ikebana: Sogetsu")], "contain"),
    # Panel
    ("Shinto and the Japanese", "shinto-aoki-sensei", [("sat", "panel", "Shinto and the Japanese New Year")], ""),
    ("Justice Radhabinod", "justice-pal", [("sat", "panel", "Justice Radhabinod")], ""),
    ("Japan - Your next work", "next-work-destination", [("sat", "panel", "Next Work Destination")], "contain"),
    ("King Arthur", "king-arthur-waifu", [("sat", "panel", "King Arthur")], ""),
    ("Position zero", "position-zero", [("sat", "panel", "Position zero")], ""),
    ("In-Betweening", "in-betweening", [("sun", "panel", "In-Betweening")], ""),
    ("The Song God Only Knows", "song-god-only-knows", [("sat", "panel", "Song God Only Knows")], ""),
    ("Anime Matchmaker", "anime-matchmaker", [("sat", "panel", "Anime Matchmaker")], ""),
    ("Japanese cinema cine-clubs", "japanese-cinema-cine-clubs", [("sat", "panel", "Japanese cinema in Bangalore")], ""),
    ("India Card Show", "india-card-show", [("sat", "panel", "India Card Show")], ""),
    ("Speak Japanese", "speak-japanese-kana", [("sun", "panel", "Speak Japanese")], ""),
    ("My wallet", "figures-guide", [("sun", "panel", "My wallet")], ""),
    # Meet & Greet
    ("Shoujosei", "shoujosei-shuugou", [("sun", "meet", "Shoujosei Shuugou")], ""),
    # Job-Hunting (sun panel): image removed on request, AI-generated
    ("BL, GL", "bl-gl-beyond", [("sun", "panel", "BL, GL")], "contain"),
    ("Build Your First Gunpla.jpeg", "gunpla", [("sun", "panel", "Build Your First Gunpla")], "contain"),
    ("Gion Bells", "gion-bells", [("sat", "panel", "Gion Bells")], ""),
    ("Japan Travel 101", "japan-travel-101", [("sun", "panel", "Japan Travel 101")], ""),
    ("18.50_Live Manga challenge", "live-manga-challenge", [("sun", "panel", "Live Manga Challenge")], "west"),
    ("Otaku Mantra", "otaku-mantra-awards", [("sun", "panel", "Otaku Mantra Anime Awards")], ""),
    ("Builders Cup Winner", "plamo-winner", [("sun", "panel", "Winner Announcement")], "contain"),
]


def magick(*args):
    subprocess.run(["magick", *map(str, args)], check=True)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    files = [p for d in sys.argv[1:] for p in Path(d).rglob("*") if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".png")]
    text = (ROOT / "schedule-data.js").read_text(encoding="utf-8")
    events = json.loads(text[text.index("["): text.rindex("]") + 1])
    OUT.mkdir(parents=True, exist_ok=True)
    mapping, problems = {}, []
    for needle, slug, sessions, opt in MAP:
        found = [p for p in files if needle.lower() in p.name.lower()]
        if len(found) != 1:
            problems.append(f"{slug}: {len(found)} files match '{needle}' (need exactly 1)")
            continue
        src = f"{found[0]}[0]"
        keys = []
        for day, stage, frag in sessions:
            hit = [e for e in events if e["day"] == day and e["stage"] == stage and frag in e["title"]]
            if len(hit) != 1:
                problems.append(f"{slug}: {len(hit)} sessions match {day}/{stage}/'{frag}'")
            else:
                keys.append(f"{day}|{stage}|{hit[0]['title']}")
        if len(keys) != len(sessions):
            continue
        base = ["-auto-orient", "-strip", "-colorspace", "sRGB"]
        magick(src, *base, "-resize", "1000x1000>", "-quality", "78", OUT / f"{slug}.webp")
        if opt.startswith("split:"):
            w, h = map(int, subprocess.check_output(["magick", "identify", "-format", "%w %h", src]).split())
            cut = round(w * float(opt[6:]))
            halves = []
            for i, (x, cw) in enumerate(((0, cut), (cut, w - cut))):
                half = OUT / f"{slug}-half{i}.png"
                magick(src, *base, "-crop", f"{cw}x{h}+{x}+0", "+repage", "-thumbnail", "120x240^", "-gravity", "center", "-extent", "120x240", half)
                halves.append(half)
            magick(*halves, "+append", "-quality", "80", OUT / f"{slug}-t.webp")
            for half in halves:
                half.unlink()
            for k in keys:
                mapping[k] = slug
            continue
        if opt == "contain":
            thumb = ["-thumbnail", "240x240", "-background", CREAM, "-gravity", "center", "-extent", "240x240"]
        else:
            # landscape images read best cropped around the centre, portraits around the top (faces)
            gravity = "west" if opt == "west" else "center"
            if opt == "":
                w, h = map(int, subprocess.check_output(["magick", "identify", "-format", "%w %h", src]).split())
                gravity = "center" if w >= h else "north"
            thumb = ["-thumbnail", "240x240^", "-gravity", gravity, "-extent", "240x240"]
        magick(src, *base, *thumb, "-quality", "80", OUT / f"{slug}-t.webp")
        for k in keys:
            mapping[k] = slug
    (OUT / "map.json").write_text(json.dumps(mapping, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(mapping)} sessions mapped to {len({v for v in mapping.values()})} images in {OUT}")
    for p in problems:
        print("PROBLEM:", p)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
