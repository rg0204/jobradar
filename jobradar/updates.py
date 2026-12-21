"""Exam updates reels: results, cut-offs, exam dates, answer keys, interviews...

Reads the official news lists in config/sources.yaml -> update_sources, keeps the
last few days, sorts each item into a type, and picks the most useful ones.
Every fact (title, date, link) comes straight from the official list; nothing is guessed.
"""
import re
from datetime import date, timedelta

from . import collect, db

SCHEMA = """
CREATE TABLE IF NOT EXISTS updates (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    board TEXT,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    published TEXT,
    category TEXT,
    exam TEXT,
    what TEXT,
    fetched_at TEXT NOT NULL,
    used_in_reel INTEGER DEFAULT 0
);
"""

# (key, pattern, Hinglish label, Hindi label, priority). First match wins, so order matters.
CATEGORIES = [
    ("result", r"result|cut ?-?off|final recommendation|merit list|selection list|pickup list",
     "Result / Cut-off", "रिजल्ट / कट-ऑफ", 6),
    ("admit", r"admit card", "Admit card", "एडमिट कार्ड", 5),
    ("exam_date", r"exam schedule|exam date|time table|district list|exam city|exam calendar|typing test|schedule \(date",
     "Exam date / Center", "परीक्षा तिथि / केंद्र", 5),
    ("answer_key", r"answer key|objection|question ?paper", "Answer key / Objection", "आंसर की / आपत्ति", 4),
    ("interview", r"interview", "Interview", "इंटरव्यू", 3),
    ("dv", r"document verification|medical verification", "Document verification", "दस्तावेज़ सत्यापन", 3),
    ("form", r"editing|correction|application form|advertisement|advt", "Form / Bharti update", "फॉर्म / भर्ती अपडेट", 3),
    ("other", r".", "Notice", "सूचना", 1),
]

SHORT_NAMES = [
    (r"Raj\. State And Sub\. Services Comb\. Comp\.? Exam", "RAS Exam"),
    (r"Common Eligibility Test\s*\(Senior Secondary Level\)", "CET (12th level)"),
    (r"Common Eligibility Test\s*\(Graduation Level\)", "CET (Graduation level)"),
    (r"Comb\. Comp\.? Exam", "Exam"),
    (r"Comp\.? Exam", "Exam"),
]

TEXT = {
    "hinglish": {"what": "Kya aaya", "date": "Jaari hua", "board": "Board",
                 "hook": "{who} exam updates: {n} zaroori khabrein!",
                 "voice": "{who} walon, is hafte ke {n} zaroori exam updates: {names}. Details screen pe dekho, "
                          "official PDF ka link caption mein hai. Daily updates ke liye follow karo aur doston ko share karo.",
                 "caption": "{who} exam updates: is hafte ki zaroori khabrein. Official PDF zaroor padho.",
                 "warning": "Hamesha official website se check karo. Kisi ko paise mat do."},
    "hindi": {"what": "क्या आया", "date": "जारी", "board": "बोर्ड",
              "hook": "{who} परीक्षा अपडेट: {n} ज़रूरी खबरें!",
              "voice": "{who} वालों, इस हफ्ते के {n} ज़रूरी परीक्षा अपडेट: {names}। जानकारी स्क्रीन पर देखें, "
                       "ऑफिशियल PDF का लिंक कैप्शन में है। रोज़ अपडेट के लिए फॉलो करें।",
              "caption": "{who} परीक्षा अपडेट: इस हफ्ते की ज़रूरी खबरें। ऑफिशियल PDF ज़रूर पढ़ें।",
              "warning": "हमेशा ऑफिशियल वेबसाइट से जानकारी चेक करें। किसी को पैसे न दें।"},
}

DATE_PREFIX = re.compile(r"^\s*(\d{1,2}[/.-]\d{1,2}[/.-]\d{4})\s*[-–:]?\s*")


def connect(path=db.DEFAULT_DB):
    conn = db.connect(path)
    conn.executescript(SCHEMA)
    return conn


def categorize(title: str) -> tuple[str, int]:
    for key, pattern, _, _, priority in CATEGORIES:
        if re.search(pattern, title, re.I):
            return key, priority
    return "other", 1


def label(category: str, style: str) -> str:
    for key, _, hinglish, hindi, _ in CATEGORIES:
        if key == category:
            return hinglish if style == "hinglish" else hindi
    return category


def tidy(name: str, max_len: int = 60) -> str:
    name = " ".join(name.split())
    for pattern, short in SHORT_NAMES:
        name = re.sub(pattern, short, name, flags=re.I)
    # "UPPER PRIMARY SCHOOL TEACHER" -> "Upper Primary School Teacher"; keeps RAS, CET, LDC
    name = " ".join(w.capitalize() if w.isupper() and len(w) > 3 else w for w in name.split())
    if len(name) > max_len:
        name = name[:max_len].rsplit(" ", 1)[0] + "…"
    return name.strip(" -:")


def split_title(title: str) -> tuple[str, str]:
    """(exam, what). RSSB: 'Exam : what'. RPSC: 'what for Exam'."""
    if " : " in title:
        exam, what = title.split(" : ", 1)
        return tidy(exam), tidy(what, 80)
    no_brackets = re.sub(r"\([^)]*\)", lambda m: " " * len(m.group(0)), title)  # ignore 'for' inside brackets
    cut = no_brackets.rfind(" for ")
    if cut > 0:
        exam = re.sub(r"((?:19|20)\d{2})\s*\(.*$", r"\1", title[cut + 5:])  # drop paper/department after the year
        return tidy(exam), tidy(title[:cut], 80)
    return tidy(title), ""


def parse_items(body: str, source: dict) -> list[dict]:
    items = collect.parse_html(body, source)
    for it in items:
        if source.get("date_prefix") and (m := DATE_PREFIX.match(it["title"])):
            it["published"] = collect.to_iso_date(m.group(1))
            it["title"] = it["title"][m.end():].strip()
    return items


def collect_updates(conn, sources: list[dict], today: date | None = None) -> dict[str, int | str]:
    today = today or date.today()
    report = {}
    for src in sources:
        if not src.get("enabled", True):
            continue
        try:
            if src.get("legacy_tls"):
                collect.use_legacy_tls(src["url"])
            new = 0
            for it in parse_items(collect.fetch(src["url"]), src):
                if not collect.keep(it, src, today) or not it.get("published"):
                    continue
                category, _ = categorize(it["title"])
                exam, what = split_title(it["title"])
                cur = conn.execute(
                    "INSERT OR IGNORE INTO updates (id, source, board, title, url, published, category, exam, what, fetched_at)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (db.job_id(it["url"]), src["name"], src.get("board", src["name"]), it["title"], it["url"],
                     it["published"], category, exam, what, db.now()))
                new += cur.rowcount
            conn.commit()
            report[src["name"]] = new
        except Exception as e:  # one broken source must not stop the others
            report[src["name"]] = f"error: {e}"
    return report


def pick(conn, max_items: int = 4, days: int = 7, boost: list[str] | None = None,
         today: date | None = None) -> list[dict]:
    """Most useful unused updates from the last `days` days: one per exam + type, mass exams first."""
    today = today or date.today()
    since = (today - timedelta(days=days)).isoformat()
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM updates WHERE used_in_reel = 0 AND published >= ? ORDER BY published DESC", (since,))]
    boost = [b.lower() for b in boost or []]

    def score(u):
        s = categorize(u["title"])[1]
        s += 3 if any(b in u["title"].lower() for b in boost) else 0
        s += max(0, 2 - (today - date.fromisoformat(u["published"])).days * 0.3)  # newer first
        return s

    seen, picked = set(), []
    for u in sorted(rows, key=score, reverse=True):
        key = (u["exam"].lower(), u["category"])
        if key in seen:
            continue
        seen.add(key)
        picked.append(u)
        if len(picked) == max_items:
            break
    return picked


def write_script(who: str, items: list[dict], style: str = "hinglish") -> dict:
    t = TEXT[style]
    slides = []
    for u in items:
        lines = [f"{t['what']}: {u['what'] or u['title']}",
                 f"{t['date']}: {date.fromisoformat(u['published']).strftime('%d/%m/%Y')}",
                 f"{t['board']}: {u['board']}"]
        slides.append({"headline": u["exam"], "lines": lines, "pill": label(u["category"], style), "last_date": None})
    names = ", ".join(u["exam"] for u in items[:3])
    caption = [t["caption"].format(who=who), ""]
    for i, u in enumerate(items, 1):
        caption.append(f"{i}. {u['exam']}: {label(u['category'], style)}\n   "
                       f"{date.fromisoformat(u['published']).strftime('%d/%m/%Y')} | Official: {u['url']}")
    tag = who.lower().replace(" ", "")
    hashtags = [f"{tag}exam", f"{tag}govtjobs", "rssb", "rpsc", "examupdate", "sarkarinaukri", "result", "admitcard"]
    caption += ["", "⚠️ " + t["warning"], "", " ".join("#" + h for h in hashtags)]
    return {
        "hook": t["hook"].format(who=who, n=len(items)),
        "slides": slides,
        "voiceover": t["voice"].format(who=who, n=len(items), names=names),
        "caption": "\n".join(caption)[:2200],
        "hashtags": hashtags,
        "written_by": "template",
        "style": style,
        "kind": "updates",
    }


def mark_used(conn, items: list[dict]) -> None:
    conn.executemany("UPDATE updates SET used_in_reel = 1 WHERE id = ?", [(u["id"],) for u in items])
    conn.commit()
