#!/usr/bin/env python3
"""Rebuild schedule-data.js from the organisers' Google Sheet.

    python3 -I tools/build_schedule.py              # download the sheet, write ../schedule-data.js
    python3 -I tools/build_schedule.py sheet.xlsx   # use a local export instead

The sheet must be viewable by "anyone with the link". Standard library only.
Tabs used: Butai, Habba Live, Dojo, Panel, Meet & Greet. (The Experiences tab is not
part of the stage schedule.)

Images: performers who have a tile in images/guests/2027/ get it automatically (see
GUEST_TILES). Everything else uses the per-session pictures from the Drive folders, which
tools/import_schedule_images.py converts into images/schedule/ (with a map.json that says
which session uses which picture). Run that script first when pictures change.
"""
import json, re, sys, urllib.request, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

SHEET_ID = "1DTtL4EEx6prnSf7m5F6UtMn32Y1CN6sLo09FW9mJw0w"
OUT = Path(__file__).resolve().parent.parent / "schedule-data.js"

# Sheet tab -> (stage id, display name), in display order.
STAGES = [
    ("Butai", "butai", "Butai"),
    ("Habba Live", "live", "Habba Live"),
    ("Dojo", "dojo", "Dojo"),
    ("Panel", "panel", "Panel"),
    ("Meet & Greet", "meet", "Meet & Greet"),
]
DAYS = {46396: "sat", 46397: "sun"}  # Excel serial dates: 9 and 10 January 2027

# First match wins, so the more specific patterns come first.
GUEST_TILES = [
    (r"kureiji ollie.*vestia zeta", ["kureiji-ollie", "vestia-zeta"]),
    (r"yoshihiro watanabe.*kenji muto|studio orange", ["yoshihiro-watanabe", "kenji-muto"]),
    (r"nanometer|\bnm\b", ["nm"]),
    (r"kanapon", ["kanapon"]),
    (r"hitomi aizawa", ["hitomi-aizawa"]),
    (r"shiden", ["shiden-ryu"]),
    (r"drum tao", ["drum-tao"]),
    (r"kanna nakamura", ["kanna-nakamura"]),
    (r"kureiji ollie|\bollie\b", ["kureiji-ollie"]),
    (r"vestia zeta|\bzeta\b", ["vestia-zeta"]),
    (r"gemie|r!n", ["rin-gemie"]),
    (r"lotus juice", ["lotus-juice"]),
    (r"\bmwk\b", ["mwk"]),
    (r"takatsuki", ["kanako-takatsuki"]),
    (r"eriko nakamura", ["eriko-nakamura"]),
    (r"may'n|may’n", ["mayn"]),
    (r"hanakoloid", ["hanakoloid"]),
    (r"asaka", ["asaka"]),
]
# Rows hidden on the live site, same rule as the guest cards (data-local-only):
# shown on localhost / ?show=all, or alone with the unlisted review link.
HIDDEN = [(r"drum tao", "drumtao")]

# Title prefixes shown as a small label instead of part of the title.
BADGES = [
    ("Habba Specials:", "Habba Specials"),
    ("Fan Panel:", "Fan Panel"),
    ("Day Stage:", "Day Stage"),
    ("Habba Live!:", "Habba Live"),
    ("Meet & Greet:", None),  # the tab already says it
]
# Fix typos in the sheet's titles.
FIXES = [("Habbe Live!", "Habba Live!")]

IMAGES = Path(__file__).resolve().parent.parent / "images" / "schedule"

M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def load_sheet(path):
    if path:
        return Path(path).read_bytes()
    url = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=xlsx"
    with urllib.request.urlopen(url) as r:
        return r.read()


def read_rows(z, sheet_no, shared):
    root = ET.fromstring(z.read(f"xl/worksheets/sheet{sheet_no}.xml"))
    for row in root.iter(M + "row"):
        if int(row.get("r")) == 1:
            continue
        d = {}
        for c in row.findall(M + "c"):
            v = c.find(M + "v")
            if v is not None:
                d[re.match(r"[A-Z]+", c.get("r")).group()] = shared[int(v.text)] if c.get("t") == "s" else v.text
        if d:
            yield d


def hhmm(v):
    try:
        m = round(float(v) * 1440)
    except (TypeError, ValueError):
        return None
    return f"{m // 60:02d}:{m % 60:02d}"


def clean(s):
    return re.sub(r"[ \t]+", " ", (s or "").replace("\r", "")).strip()


def main():
    z = zipfile.ZipFile(__import__("io").BytesIO(load_sheet(sys.argv[1] if len(sys.argv) > 1 else None)))
    shared = [
        "".join(t.text or "" for t in si.iter(M + "t"))
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(M + "si")
    ]
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    tab_order = [s.get("name") for s in wb.iter(M + "sheet")]

    pics = json.loads((IMAGES / "map.json").read_text(encoding="utf-8")) if (IMAGES / "map.json").exists() else {}
    used = set()
    out, warnings = [], []
    for tab, sid, _ in STAGES:
        for r in read_rows(z, tab_order.index(tab) + 1, shared):
            title = clean(r.get("D"))
            if not title:
                continue
            for a, b in FIXES:
                title = title.replace(a, b)
            day = DAYS.get(int(float(r.get("A", 0))))
            if not day:
                warnings.append(f"{tab}: '{title}' has no valid date")
                continue
            start, end = hhmm(r.get("B")), hhmm(r.get("C"))
            if not start or not end:
                warnings.append(f"{tab}: '{title}' ({day}) is missing a start/end time, shown as 'Time to be confirmed'")
            badge = None
            for prefix, label in BADGES:
                if title.startswith(prefix):
                    title, badge = title[len(prefix):].strip(), label
                    break
            who = clean(r.get("F")).replace("\n", " & ")
            desc = clean(r.get("G"))
            if desc.upper() in ("N/A", "TBD", "-"):
                desc = ""
            hay = f"{title} {who}".lower()
            imgs = next((t for p, t in GUEST_TILES if re.search(p, hay)), [])
            hide = next((h for p, h in HIDDEN if re.search(p, hay)), None)
            ev = {"day": day, "stage": sid, "start": start, "end": end, "title": title}
            if badge: ev["badge"] = badge
            if who: ev["who"] = who
            if desc: ev["desc"] = desc
            slug = pics.get(f"{day}|{sid}|{title}")
            if slug: used.add(f"{day}|{sid}|{title}")
            if imgs:  # a performer tile always wins (it is the artist's own photo)
                ev["img"] = [f"images/guests/2027/{i}.webp" for i in imgs]
            elif slug:
                ev["img"] = f"images/schedule/{slug}-t.webp"
                ev["full"] = f"images/schedule/{slug}.webp"
            if hide: ev["hide"] = hide
            out.append(ev)

    for k in sorted(set(pics) - used):
        warnings.append(f"images/schedule/map.json: no session matches '{k}' (title changed in the sheet? re-run import_schedule_images.py)")

    body = json.dumps(out, ensure_ascii=False, indent=1)
    OUT.write_text(
        "/* Generated by tools/build_schedule.py from the organisers' Google Sheet. Do not edit by hand. */\n"
        f"window.JH_SCHEDULE = {body};\n",
        encoding="utf-8",
    )
    print(f"wrote {len(out)} sessions to {OUT}")
    for w in warnings:
        print("WARNING:", w)


if __name__ == "__main__":
    main()
