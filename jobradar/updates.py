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
                 "more": "+ {n} aur {who} exam updates",
                 "hook_countdown": "{who} ke {n} bade exam updates!", "wait": "Wait for #1: {label}!",
                 "new": "NEW!",
                 "caption": "{who} exam updates: is hafte ki zaroori khabrein. Official PDF zaroor padho.",
                 "warning": "Hamesha official website se check karo. Kisi ko paise mat do."},
    "hindi": {"what": "क्या आया", "date": "जारी", "board": "बोर्ड",
              "hook": "{who} परीक्षा अपडेट: {n} ज़रूरी खबरें!",
              "more": "+ {who} के {n} और परीक्षा अपडेट",
              "hook_countdown": "{who} के {n} बड़े परीक्षा अपडेट!", "wait": "#1 का इंतज़ार करें: {label}!",
              "new": "नया!",
              "caption": "{who} परीक्षा अपडेट: इस हफ्ते की ज़रूरी खबरें। ऑफिशियल PDF ज़रूर पढ़ें।",
              "warning": "हमेशा ऑफिशियल वेबसाइट से जानकारी चेक करें। किसी को पैसे न दें।"},
}

# Exact words for what a notice announces, checked against its title in this order.
# (pattern, on-screen Hinglish, on-screen Hindi, spoken Hindi, spoken Hinglish)
DETAILS = [
    (r"cut ?-?off", "Cut-off jaari", "कट-ऑफ जारी", "कट-ऑफ जारी हुआ", "cut-off jaari hua"),
    (r"final recommendation|final (result|select)", "Final selection list", "अंतिम चयन सूची",
     "फाइनल चयन सूची जारी हुई", "final selection list jaari hui"),
    (r"pickup list", "Pickup list jaari", "पिकअप लिस्ट जारी", "पिकअप लिस्ट जारी हुई", "pickup list jaari hui"),
    (r"result", "Result jaari", "रिजल्ट जारी", "रिजल्ट जारी हुआ", "result jaari hua"),
    (r"admit card", "Admit card notice", "एडमिट कार्ड सूचना", "एडमिट कार्ड की सूचना आई", "admit card ka notice aaya"),
    (r"district list", "Exam district list", "परीक्षा ज़िला सूची", "एग्ज़ाम डिस्ट्रिक्ट लिस्ट आई", "exam district list aayi"),
    (r"typing test", "Typing test schedule", "टाइपिंग टेस्ट शेड्यूल", "टाइपिंग टेस्ट का शेड्यूल आया",
     "typing test ka schedule aaya"),
    (r"exam schedule|schedule \(date|exam date|time table|exam calendar", "Exam schedule", "परीक्षा कार्यक्रम",
     "एग्ज़ाम शेड्यूल आया", "exam schedule aaya"),
    (r"answer key", "Answer key jaari", "आंसर की जारी", "आंसर की जारी हुई", "answer key jaari hui"),
    (r"objection", "Objection notice", "आपत्ति सूचना", "आपत्ति की सूचना आई", "objection ka notice aaya"),
    (r"question ?paper", "Question paper", "प्रश्न पत्र", "प्रश्न पत्र जारी हुआ", "question paper jaari hua"),
    (r"interview", "Interview notice", "इंटरव्यू सूचना", "इंटरव्यू की सूचना आई", "interview ka notice aaya"),
    (r"last chance.*(document|verification)|(document|verification).*last chance", "DV last chance",
     "डीवी का आखिरी मौका", "डॉक्यूमेंट वेरिफिकेशन का आखिरी मौका", "document verification ka last chance"),
    (r"document verification.*schedule|schedule.*document verification", "DV schedule", "डीवी शेड्यूल",
     "डॉक्यूमेंट वेरिफिकेशन का शेड्यूल आया", "document verification ka schedule aaya"),
    (r"document verification|medical verification", "Document verification", "दस्तावेज़ सत्यापन",
     "डॉक्यूमेंट वेरिफिकेशन की सूचना आई", "document verification ka notice aaya"),
    (r"withdraw", "Form withdrawal notice", "फॉर्म वापसी सूचना", "फॉर्म वापस लेने की सूचना आई",
     "form withdrawal ka notice aaya"),
]


def detail(title: str, category: str, style: str) -> tuple[str, str]:
    """(on-screen label, spoken line) for what this notice announces, in the given styles."""
    for pattern, scr_en, scr_hi, say_hi, say_en in DETAILS:
        if re.search(pattern, title, re.I):
            return (scr_en if style == "hinglish" else scr_hi), (say_hi if style == "hindi" else say_en)
    sp = SPOKEN["hindi" if style == "hindi" else "hinglish"]
    return label(category, style), sp.get(category, sp["other"])


# What the voice says when no exact wording matches. Kept general: the official PDF has the details.
SPOKEN = {
    "hindi": {"result": "चयन प्रक्रिया पर बोर्ड की सूचना आई है", "admit": "एडमिट कार्ड के बारे में बोर्ड की सूचना आई है",
              "exam_date": "एग्ज़ाम की तारीख या सेंटर की जानकारी आई है",
              "answer_key": "आंसर की या आपत्ति की जानकारी आई है", "interview": "इंटरव्यू की जानकारी आई है",
              "dv": "डॉक्यूमेंट वेरिफिकेशन की जानकारी आई है", "form": "फॉर्म या भर्ती का अपडेट आया है",
              "other": "नई सूचना आई है",
              "intro": "{who} वालों, इस हफ्ते के {n} ज़रूरी एग्ज़ाम अपडेट। और नंबर वन सबसे बड़ा है!",
              "number": "नंबर {k}",
              "outro": "ऑफिशियल लिंक कैप्शन में है। रील सेव करो, दोस्तों को शेयर करो, "
                       "और कमेंट में अपनी क्वालिफिकेशन लिखो। रोज़ अपडेट के लिए फॉलो करो!"},
    "hinglish": {"result": "selection process par board ka notice aaya hai", "admit": "admit card ke baare mein board ka notice aaya hai",
                 "exam_date": "exam date ya center ki jaankari aayi hai",
                 "answer_key": "answer key ya objection ki jaankari aayi hai", "interview": "interview ki jaankari aayi hai",
                 "dv": "document verification ki jaankari aayi hai", "form": "form ya bharti ka update aaya hai",
                 "other": "nayi soochna aayi hai",
                 "intro": "{who} walon, is hafte ke {n} zaroori exam updates. Aur number one sabse bada hai!",
                 "number": "Number {k}",
                 "outro": "Official link caption mein hai. Reel save karo, doston ko share karo, "
                          "aur comment mein apni qualification likho. Daily updates ke liye follow karo!"},
}

# State names in Devanagari, so a Hindi voice pronounces them well.
STATE_HI = {"Rajasthan": "राजस्थान", "Uttar Pradesh": "उत्तर प्रदेश", "Bihar": "बिहार", "Madhya Pradesh": "मध्य प्रदेश",
            "Haryana": "हरियाणा", "Delhi": "दिल्ली", "Punjab": "पंजाब", "Gujarat": "गुजरात", "Maharashtra": "महाराष्ट्र",
            "Uttarakhand": "उत्तराखंड", "Himachal Pradesh": "हिमाचल प्रदेश", "Jharkhand": "झारखंड",
            "Chhattisgarh": "छत्तीसगढ़", "Odisha": "ओडिशा", "West Bengal": "पश्चिम बंगाल", "Sarkari": "सरकारी"}


def voiceover(who: str, items: list[dict], voice_style: str, countdown: bool = True) -> str:
    """items are best first. With countdown, they are read from #n down to #1, so the best comes last."""
    sp = SPOKEN[voice_style]
    name = STATE_HI.get(who, who) if voice_style == "hindi" else who
    stop = "।" if voice_style == "hindi" else "."
    intro = sp["intro"].format(who=name, n=len(items))
    if not countdown or len(items) < 2:
        intro = intro.split(stop)[0] + stop
    lines = [intro]
    order = list(enumerate(items, 1))[::-1] if countdown else list(enumerate(items, 1))
    for rank, u in order:
        prefix = f"{sp['number'].format(k=rank)}, " if countdown and len(items) > 1 else ""
        lines.append(f"{prefix}{u['exam']}: {detail(u['title'], u['category'], voice_style)[1]}{stop}")
    lines.append(sp["outro"])
    return " ".join(lines)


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
    if days < 1 or max_items < 1:
        return []
    since = (today - timedelta(days=days - 1)).isoformat()
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM updates WHERE used_in_reel = 0 AND published BETWEEN ? AND ? ORDER BY published DESC",
        (since, today.isoformat()))]
    boost = [b.lower() for b in boost or []]

    def boosted(u):
        text = f"{u['title']} {u['exam']}".lower()
        return any(re.search(r"\b" + re.escape(b) + r"\b", text) for b in boost)

    def score(u):
        s = categorize(u["title"])[1]
        s += 3 if boosted(u) else 0
        s += max(0, 2 - (today - date.fromisoformat(u["published"])).days * 0.3)  # newer first
        return s

    ranked, seen = [], set()
    for u in sorted(rows, key=score, reverse=True):
        key = (u["exam"].lower(), u["category"])
        if key not in seen:  # one per exam and type
            seen.add(key)
            ranked.append(u)
    # Variety first: at most one item of each type, then fill any free places in rank order.
    picked, types = [], set()
    for u in ranked:
        if u["category"] not in types and len(picked) < max_items:
            picked.append(u)
            types.add(u["category"])
    for u in ranked:
        if len(picked) >= max_items:
            break
        if u not in picked:
            picked.append(u)
    return sorted(picked, key=score, reverse=True)


def write_script(who: str, items: list[dict], style: str = "hinglish", voice_style: str | None = None,
                 countdown: bool = True, today: date | None = None) -> dict:
    """style: language on screen. voice_style: language spoken (default: same as on screen).
    items are best first; with countdown the slides run from #n down to #1 so the best comes last."""
    t = TEXT[style]
    today = today or date.today()
    slides = []
    for rank, u in enumerate(items, 1):
        lines = [f"{t['what']}: {u['what'] or u['title']}",
                 f"{t['date']}: {date.fromisoformat(u['published']).strftime('%d/%m/%Y')}",
                 f"{t['board']}: {u['board']}"]
        fresh = (today - date.fromisoformat(u["published"])).days <= 1
        slides.append({"headline": u["exam"], "lines": lines, "pill": detail(u["title"], u["category"], style)[0],
                       "last_date": None, "category": u["category"], "source_url": u["url"], "rank": rank,
                       "sticker": t["new"] if fresh else None})
    if countdown and len(slides) > 1:
        slides = slides[::-1]
    top = items[0]
    caption = [f"{top['exam']}: {detail(top['title'], top['category'], style)[0]}! "
               + t["caption"].format(who=who), ""]
    for i, u in enumerate(items, 1):
        caption.append(f"{i}. {u['exam']}: {u['what'] or label(u['category'], style)}\n   "
                       f"{date.fromisoformat(u['published']).strftime('%d/%m/%Y')} | Official: {u['url']}")
    tag = who.lower().replace(" ", "")
    boards = dict.fromkeys(u["board"].lower() for u in items if u["board"])
    hashtags = [f"{tag}exam", *boards, "examupdate"]
    body = "\n".join(caption)
    if len(body) > 2200:
        raise ValueError("Exam notice links and details exceed the caption limit. Reduce updates.max_items.")
    for extra in ("⚠️ " + t["warning"], " ".join("#" + h for h in hashtags)):
        if len(body) + len(extra) + 2 <= 2200:
            body += "\n\n" + extra
    return {
        "hook": (t["hook_countdown"].format(who=who, n=len(items)) if countdown and len(items) > 1
                 else f"{items[0]['exam']}: {detail(items[0]['title'], items[0]['category'], style)[0]}!"),
        "hook_sub": ((t["wait"].format(label=detail(items[0]["title"], items[0]["category"], style)[0])
                      if countdown else t["more"].format(who=who, n=len(items) - 1)) if len(items) > 1 else None),
        "slides": slides,
        "voiceover": voiceover(who, items, voice_style or style, countdown),
        "caption": body,
        "hashtags": hashtags,
        "written_by": "template",
        "style": style,
        "kind": "updates",
    }


def mark_used(conn, items: list[dict]) -> None:
    conn.executemany("UPDATE updates SET used_in_reel = 1 WHERE id = ?", [(u["id"],) for u in items])
    conn.commit()
