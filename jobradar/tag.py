"""Step 2 - Tag each job: qualification, state, salary, last date, type, vacancies.

Plain rules (regex + keyword lists): free, fast and predictable. Anything a rule
can't find stays empty; the script step then says "check the notification"
instead of guessing.
"""
import re
from datetime import date

QUALIFICATIONS = {
    "8th": r"\b8th\b|8वीं|आठवीं",
    "10th": r"\b10th\b|matric(?:ulation)?|high ?school|10वीं|दसवीं",
    "12th": r"\b12th\b|intermediate|higher secondary|\bhsc\b|10\s*\+\s*2|12वीं|बारहवीं",
    "ITI": r"\biti\b",
    "Diploma": r"diploma|polytechnic",
    "BCom": r"\bb\.?\s?com\b",
    "Engineer": r"\bb\.?\s?tech\b|\bb\.\s?e\b|\bengineer(?:ing)?\b",
    "Graduate": r"graduat|any degree|bachelor|स्नातक",
}

STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat",
    "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh",
    "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan",
    "Sikkim", "Tamil Nadu", "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal",
    "Delhi", "Jammu and Kashmir", "Ladakh", "Puducherry", "Chandigarh",
]
STATE_ALIASES = {
    r"\bup\b(?=\s+(?:police|govt|sarkari|board|psc|sssc))|\buppsc\b|\bupsssc\b": "Uttar Pradesh",
    r"\bmp\b(?=\s+(?:police|govt|esb|psc))|\bmppsc\b": "Madhya Pradesh",
    r"\brpsc\b|\brsmssb\b": "Rajasthan", r"\bbpsc\b|\bbssc\b": "Bihar", r"\bhssc\b|\bhpsc\b": "Haryana",
    r"\bmpsc\b": "Maharashtra", r"\btnpsc\b": "Tamil Nadu", r"\bkpsc\b": "Karnataka",
    r"\bwbpsc\b|\bwbssc\b": "West Bengal", r"\bopsc\b|\bossc\b": "Odisha", r"\bgpsc\b|\bgsssb\b": "Gujarat",
    r"\bdsssb\b": "Delhi", r"\bjkssb\b": "Jammu and Kashmir", r"\bukpsc\b|\buksssc\b": "Uttarakhand",
    r"\bodisha\b|\borissa\b": "Odisha",
}
ALL_INDIA = r"all india|across india|\bssc\b|\bupsc\b|\brrb\b|railway|\bibps\b|\bsbi\b|indian army|navy|air force|central govt"

PSUS = r"\b(ongc|ntpc|bhel|sail|iocl|indian oil|bpcl|hpcl|gail|coal india|\bcil\b|bel|hal|nhpc|powergrid|pgcil|aai|rites|ircon|nlc|nmdc|bsnl|mtnl|ecil|beml|concor|irctc|ncl|secl|mcl|wcl|nbcc|engineers india|eil|oil india|rcf|nfl|bdl|mazagon|grse|cochin shipyard|hindustan copper|nalco|rinl|vizag steel|ireda|recl|pfc|sjvn|thdc|neepco)\b"
CONTRACT = r"contract|contractual|outsourc|temporary|fixed.?term|on deputation|tenure|daily wage|samvida|संविदा|manpower supply|\bgem\b"
GOVT = r"government|govt|sarkari|commission|recruitment board|ministry|department|directorate|nagar nigam|municipal|police|court|district|panchayat|सरकारी"
APPRENTICE = r"apprentice|अप्रेंटिस"

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}
DATE_NUMERIC = r"(\d{1,2})[./-](\d{1,2})[./-](\d{2,4})"
DATE_TEXT_DMY = r"(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,9})\.?,?\s+(\d{4})"
DATE_TEXT_MDY = r"([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})"
# The last four are "अंतिम तिथि / अन्तिम दिनांक" in Kruti Dev, the old Hindi font many Rajasthan PDFs use.
LAST_DATE_CUE = (r"last date|closing date|apply (?:by|before|till)|deadline|अंतिम तिथि|अन्तिम तिथि|आखिरी तारीख"
                 r"|vafre frfFk|vfUre frfFk|vafre fnukad|vfUre fnukad")


def _make_date(d, m, y) -> date | None:
    y = int(y)
    y = y + 2000 if y < 100 else y
    try:
        return date(y, int(m), int(d))
    except ValueError:
        return None


def parse_date(text: str) -> date | None:
    if m := re.search(DATE_NUMERIC, text):
        return _make_date(*m.groups())  # Indian order: day/month/year
    if m := re.search(DATE_TEXT_DMY, text):
        mon = MONTHS.get(m.group(2)[:3].lower())
        return _make_date(m.group(1), mon, m.group(3)) if mon else None
    if m := re.search(DATE_TEXT_MDY, text):
        mon = MONTHS.get(m.group(1)[:3].lower())
        return _make_date(m.group(2), mon, m.group(3)) if mon else None
    return None


def find_last_date(text: str) -> date | None:
    for cue in re.finditer(LAST_DATE_CUE, text, re.I):
        if found := parse_date(text[cue.end(): cue.end() + 60]):
            return found
    return None


def find_qualifications(text: str) -> list[str]:
    found = [q for q, pat in QUALIFICATIONS.items() if re.search(pat, text, re.I)]
    # A BCom or engineering job is also a graduate job.
    if ("BCom" in found or "Engineer" in found) and "Graduate" not in found:
        found.append("Graduate")
    return found


def find_states(text: str) -> list[str]:
    found = [s for s in STATES if re.search(r"\b" + re.escape(s) + r"\b", text, re.I)]
    for pat, state in STATE_ALIASES.items():
        if re.search(pat, text, re.I) and state not in found:
            found.append(state)
    if not found and re.search(ALL_INDIA, text, re.I):
        found.append("All India")
    return found


def find_salary(text: str) -> str | None:
    label = (r"(?:\b(?:salary|basic pay|monthly pay|pay scale|pay level[\s-]*\d{1,2}|"
             r"remuneration|honorarium|stipend|wages?)\b|वेतनमान|वेतन|मानदेय)")
    currency = r"(?:₹|Rs\.?|INR)"
    amount = r"(\d+(?:,\d+)*(?:\.\d+)?(?:\s*(?:lakhs?|lacs?|crores?|LPA|thousand|k)\b)?)"
    pay = (rf"{label}\s*(?:is|of)?\s*[:,–-]?\s*{currency}\s*{amount}"
           rf"(?:\s*(?:[-–]|to)\s*{currency}?\s*{amount})?"
           r"(?:\s*((?:per\s+|/)(?:month|annum|year|day|hour)))?")
    if m := re.search(pay, text, re.I):
        lo, hi, period = m.groups()
        result = f"₹{lo} - ₹{hi}" if hi else f"₹{lo}"
        return f"{result} {period}" if period else result
    if m := re.search(r"pay level[\s-]*(\d{1,2})", text, re.I):
        return f"Pay Level {m.group(1)}"
    return None


def find_vacancies(text: str) -> int | None:
    m = re.search(r"(\d[\d,]*)\s*(?:\+\s*)?(?:posts?|vacanc(?:y|ies)|seats|पद|पदों)", text, re.I)
    if not m:
        return None
    n = int(m.group(1).replace(",", ""))
    return n if 0 < n < 500000 else None


def find_type(text: str, source_kind: str | None) -> str:
    t = text.lower()
    if re.search(APPRENTICE, t):
        return "apprentice"
    if re.search(CONTRACT, t):
        return "contract"
    if re.search(PSUS, t, re.I) or source_kind == "psu":
        return "psu"
    if source_kind in ("govt", "private"):
        return source_kind
    return "govt" if re.search(GOVT, t) else "private"


def tag_job(job: dict) -> dict:
    text = f"{job['title']} {job.get('summary') or ''}"
    last = find_last_date(text)
    states = find_states(text)
    if job.get("source") in {"RSSB - Advertisements", "RPSC - Recruitment Advertisements"} and "Rajasthan" not in states:
        states.append("Rajasthan")
    return {
        "qualifications": find_qualifications(text),
        "states": states,
        "salary": find_salary(text),
        "last_date": last.isoformat() if last else None,
        "job_type": find_type(text, job.get("source_kind")),
        "vacancies": find_vacancies(text),
    }
