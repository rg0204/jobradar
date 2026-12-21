"""Step 3 - Rank jobs by what helps the audience most right now.

score = audience match + deadline urgency + freshness + size + trend boost

Trend keywords come from:
  - config/trends.txt (your own list; always works)
  - Google/YouTube autocomplete for seed terms (unofficial endpoint; skipped if it fails)
"""
import json
import math
import re
from datetime import date, datetime

import requests

SUGGEST_URL = "https://suggestqueries.google.com/complete/search"


def autocomplete(seed: str, youtube: bool = True) -> list[str]:
    params = {"client": "firefox", "q": seed, "hl": "hi"}
    if youtube:
        params["ds"] = "yt"
    try:
        resp = requests.get(SUGGEST_URL, params=params, timeout=10)
        resp.raise_for_status()
        return [s.lower() for s in json.loads(resp.text)[1]]
    except (requests.RequestException, ValueError, IndexError):
        return []


def trend_keywords(manual: list[str], seeds: list[str], use_autocomplete: bool = True) -> list[str]:
    words = {w.strip().lower() for w in manual if w.strip()}
    if use_autocomplete:
        for seed in seeds:
            for phrase in autocomplete(seed):
                if not re.search(JOB_WORDS, phrase) or re.search(NOISE, phrase):
                    continue  # e.g. "sarkari naukri song" is not a job search
                # keep the distinctive words, e.g. "railway", "anganwadi", "bihar"
                words.update(t for t in re.findall(r"[a-z\u0900-\u097f]{4,}", phrase)
                             if t not in STOPWORDS)
    return sorted(words)


JOB_WORDS = r"job|naukri|vacanc|bharti|recruit|नौकरी|भर्ती|जॉब"
NOISE = r"song|movie|film|series|web ?series|motivation|status|video|gana|गाना|shayari|comedy|kumar"
STOPWORDS = {"from", "home", "work", "full", "time", "part", "sector", "with", "kaun", "kaise", "kya", "list", "हिंदी", "सरकारी", "नौकरी","jobs", "job", "vacancy", "vacancies", "recruitment", "sarkari", "naukri", "pass",
             "form", "apply", "online", "kaise", "2025", "2026", "2027", "latest", "new", "today",
             "notification", "bharti", "with", "salary", "govt", "government", "private", "company"}


def days_left(last_date: str | None, today: date) -> int | None:
    if not last_date:
        return None
    return (date.fromisoformat(last_date) - today).days


def score_job(job: dict, audience: dict, trends: list[str], today: date | None = None) -> float:
    today = today or date.today()
    left = days_left(job.get("last_date"), today)
    if left is not None and left < 0:
        return -1.0  # expired: never show

    score = 0.0
    wanted = set(audience.get("qualifications", []))
    if wanted & set(job.get("qualifications") or []):
        score += 3
    states = set(job.get("states") or [])
    if audience.get("states") and states & (set(audience["states"]) | {"All India"}):
        score += 2
    if job.get("job_type") in audience.get("job_types", []):
        score += 1

    if left is not None:
        score += 3 if 3 <= left <= 21 else (1.5 if left > 21 else 0.5)  # 0-2 days: too late to prepare
    if job.get("fetched_at"):
        seen = datetime.fromisoformat(job["fetched_at"][:19]).date()
        score += max(0, 2 - (today - seen).days * 0.5)  # new listings first
    if job.get("vacancies"):
        score += min(3, math.log10(job["vacancies"]))

    title = job["title"].lower()
    score += min(3, sum(1 for t in trends if t in title))
    if not job.get("qualifications"):
        score -= 1  # hard to explain in a reel without knowing who can apply
    return round(score, 2)


def pick_reel_jobs(jobs: list[dict], max_jobs: int = 5, state: str | None = None) -> tuple[str, list[dict]]:
    """Pick the best unused jobs for one reel.

    With a state (a state channel, e.g. Rajasthan): that state's jobs first, then
    All-India jobs its people can also apply for. Theme = the state.
    Without: group by qualification, e.g. all '12th pass' jobs.
    """
    # Only jobs with a confirmed, future last date: a closed job must never reach a reel.
    fresh = [j for j in jobs if j["score"] > 0 and not j["used_in_reel"] and j.get("last_date")]
    fresh.sort(key=lambda j: j["score"], reverse=True)
    if state:
        local = [j for j in fresh if state in (j.get("states") or [])]
        national = [j for j in fresh if "All India" in (j.get("states") or [])]
        picked = (local + national)[:max_jobs]
        return (state, picked) if picked else ("", [])
    if not fresh:
        return "", []
    by_qual: dict[str, list[dict]] = {}
    for j in fresh:
        for q in j.get("qualifications") or ["Any"]:
            by_qual.setdefault(q, []).append(j)
    # theme = the qualification whose top jobs score highest in total
    theme = max(by_qual, key=lambda q: sum(j["score"] for j in by_qual[q][:max_jobs]))
    return theme, by_qual[theme][:max_jobs]
