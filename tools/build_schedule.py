#!/usr/bin/env python3
"""Rebuild schedule-data.js from the organisers' Google Sheet.

    python3 -I tools/build_schedule.py              # download the sheet, write ../schedule-data.js
    python3 -I tools/build_schedule.py sheet.xlsx   # use a local export instead

The sheet must be viewable by "anyone with the link". Standard library only.
Tabs used: Butai, Habba Live, Dojo, Panel, Meet & Greet. (The Experiences tab is not
part of the stage schedule.)

Timings: tools/stage_timings.json (copied from the stage tantou sheet) overrides the master
sheet's times. Edit or empty that file once the master sheet has caught up.

Descriptions: guest sessions the sheet has no text for use the guest's bio from index.html.

Images: performers who have a tile in images/guests/2027/ get it automatically (see
GUEST_TILES). Everything else uses the per-session pictures from the Drive folders, which
tools/import_schedule_images.py converts into images/schedule/ (with a map.json that says
which session uses which picture). Run that script first when pictures change.
"""
import html, json, re, sys, urllib.request, zipfile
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
    (r"drum tao", ["drum-tao-troupe"]),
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
HIDDEN = []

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
# Same, for descriptions (plain text).
DESC_FIXES = [
    ("Keiichi Toyoda is a Japanese martial artist holding a 4th-dan black belt in Battojutsu and a 3rd-dan black belt in Aikido. He will demonstrate Battojutsu, a form of Japanese swordsmanship.",
     "Two performers share the stage in a duet that pairs live Japanese karaoke singing with a Bushido-inspired Japanese swordsmanship performance. As one performer sings, the other interprets the music through precise, graceful movement of the katana."),
    ("performed by Mr. Sato, Director General, and Mr. Toyomaru,", "performed by Koji Sato, Director General, and Toyomaru,")]
# Same, for the performer line (regex, replacement). hololive is always written in lowercase.
WHO_FIXES = [(r"\s*\(Hololive, via Zoom\)", ""), (r"\bHololive\b", "hololive"),
             # Full names, no honorifics (from the stage tantou sheet and mastersheets); surname alone where that is all we have
             (r"^Toyoda san and (Akiko|Felix) san$", "Keiichi Toyoda and Akiko Yamamura"),
             (r"^Tanaka\ san\ and\ group$", "Keisuke Tanaka and group"),
             (r"^Ueda\ san\ and\ 23\ children$", "Takayuki Ueda and 23 children"),
             (r"^Takehara\ san\ and\ group$", "Tatsunori Takehara and group"),
             (r"^Sato\ san$", "Koji Sato and Toyomaru"),
             (r"^Ito\ san\ and\ daughter$", "Yuka Ito and daughter"),
             (r"^Sasaki\ san\ and\ 20\ singers$", "Sasaki and 20 singers"),
             (r"^Honma(\ san)?$", "Omote-Senke Domon kai, Ohga Shachu"),
             (r"^Shingo Hoshino \(Consulate-General of Japan in Bengaluru\)$", "Consulate-General of Japan in Bengaluru"),
             (r"^Katniss Mae Lynn$", "Katniss Mae Lynn, Ruchir Badgujar")]  # per the stage tantou sheet

CONCERT = ("18:00", "22:00")
# Habba Live stage sessions, besides the concert, that need the Habba Live ticket.
NEEDS_LIVE_TICKET = r"oshikatsu"

IMAGES = Path(__file__).resolve().parent.parent / "images" / "schedule"


def webp_size(path):
    """[width, height] of a .webp, so the page can reserve space before the photo loads."""
    b = path.read_bytes()[:30]
    if b[12:16] == b"VP8X":
        return [int.from_bytes(b[24:27], "little") + 1, int.from_bytes(b[27:30], "little") + 1]
    if b[12:16] == b"VP8L":
        n = int.from_bytes(b[21:25], "little")
        return [(n & 0x3FFF) + 1, (n >> 14 & 0x3FFF) + 1]
    return [int.from_bytes(b[26:28], "little") & 0x3FFF, int.from_bytes(b[28:30], "little") & 0x3FFF]


TIMINGS = Path(__file__).resolve().parent / "stage_timings.json"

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


def guest_bios():
    """Guest tile name -> (guest name, bio text), read from the guest cards in index.html."""
    page = (OUT.parent / "index.html").read_text(encoding="utf-8")
    bios = {}
    for card in re.findall(r'<article class="guest.*?</article>', page, re.S):
        tile = re.search(r"images/guests/2027/([\w-]+)\.webp", card)
        name = re.search(r'class="guest-name[^>]*>(.*?)</span>', card, re.S)
        paras = re.findall(r"<p>(.*?)</p>", card, re.S)  # the links paragraph has a class, so it is skipped
        if tile and name and paras:
            text = lambda t: html.unescape(re.sub(r"<[^>]+>", "", t)).strip()
            bios.setdefault(tile[1], (text(name[1]), "\n".join(map(text, paras))))
    return bios


def apply_timings(out, warnings):
    """Put the tantou sheet's times on top of the master sheet's (see stage_timings.json)."""
    if not TIMINGS.exists():
        return out
    t = json.loads(TIMINGS.read_text(encoding="utf-8"))
    key = lambda e: f"{e['day']}|{e['stage']}|{e['title']}"
    drop, times = set(t["drop"]), {f"{k}|{name}": (a, b) for k, rows in t["times"].items() for a, b, name in rows}
    for k in sorted((drop | set(times)) - {key(e) for e in out}):
        warnings.append(f"stage_timings.json: no session matches '{k}'")
    out = [e for e in out if key(e) not in drop] + [dict(e) for e in t["add"]]
    for e in out:
        if key(e) in times:
            e["start"], e["end"] = times[key(e)]
    # Re-sort only the stages touched above; the others keep the sheet's order.
    touched = set(t["times"]) | {f"{e['day']}|{e['stage']}" for e in t["add"]}
    groups = {}
    for e in out:
        groups.setdefault(f"{e['stage']}|{e['day']}", []).append(e)
    for g in groups.values():
        if f"{g[0]['day']}|{g[0]['stage']}" in touched:
            g.sort(key=lambda e: e["start"] or "99")
    return [e for g in groups.values() for e in g]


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
    bios = guest_bios()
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
            if sid == "live" and title.startswith("Habba Live!:"):
                start, end = CONCERT  # one slot for the whole concert: no per-artist times on the site
            if not start or not end:
                warnings.append(f"{tab}: '{title}' ({day}) is missing a start/end time, shown as 'Time to be confirmed'")
            badge = None
            for prefix, label in BADGES:
                if title.startswith(prefix):
                    title, badge = title[len(prefix):].strip(), label
                    break
            who = clean(r.get("F")).replace("\n", " & ")
            for a, b in WHO_FIXES:
                who = re.sub(a, b, who)
            desc = clean(r.get("G"))
            for a, b in DESC_FIXES:
                desc = desc.replace(a, b)
            if desc.upper() in ("N/A", "TBD", "-"):
                desc = ""
            desc = re.sub(r"^Public Description:\s*", "", desc)
            hay = f"{title} {who}".lower()
            imgs = next((t for p, t in GUEST_TILES if re.search(p, hay)), [])
            if not desc:
                found = [bios[i] for i in imgs if i in bios]
                desc = found[0][1] if len(found) == 1 else "\n".join(f"[{n}]\n{b}" for n, b in found)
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
                ev["size"] = webp_size(IMAGES / f"{slug}.webp")
            if hide: ev["hide"] = hide
            if sid == "live" and re.search(NEEDS_LIVE_TICKET, title, re.I): ev["ticket"] = True
            out.append(ev)

    for k in sorted(set(pics) - used):
        warnings.append(f"images/schedule/map.json: no session matches '{k}' (title changed in the sheet? re-run import_schedule_images.py)")

    out = apply_timings(out, warnings)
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
