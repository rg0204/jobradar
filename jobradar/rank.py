"""Step 3 - Rank jobs by what helps the audience most right now.

score = audience match + deadline urgency + freshness + size + trend boost

Trend keywords come from:
  - config/trends.txt (your own list; always works)
  - Google/YouTube autocomplete for seed terms (unofficial endpoint; skipped if it fails)
"""
import math
from datetime import date, datetime

import requests

from . import trends as topic_signals


def autocomplete(seed: str, youtube: bool = True) -> list[str]:
    try:
        return topic_signals.autocomplete(seed, youtube=youtube)
    except (requests.RequestException, ValueError):
        return []


def trend_keywords(manual: list[str], seeds: list[str], use_autocomplete: bool = True) -> list[str]:
    settings = {"seeds": seeds, "use_autocomplete": use_autocomplete}
    return sorted(topic_signals.discover(manual, settings).terms)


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

    score += min(3, sum(topic_signals.matches(job["title"], term) for term in trends))
    if not job.get("qualifications"):
        score -= 1  # hard to explain in a reel without knowing who can apply
    return round(score, 2)


def eligible_jobs(jobs: list[dict], state: str | None, today: date) -> list[dict]:
    """Only unused, positively ranked notices still open on the day of selection."""
    fresh = []
    for job in jobs:
        left = days_left(job.get("last_date"), today)
        if left is None or left < 0 or job["used_in_reel"] or job["score"] <= 0:
            continue
        states = job.get("states") or []
        if state and state not in states and "All India" not in states:
            continue
        fresh.append(job)
    return sorted(fresh, key=lambda j: (bool(state and state not in (j.get("states") or [])), -j["score"]))


def pick_reel_jobs(jobs: list[dict], max_jobs: int = 5, state: str | None = None,
                   today: date | None = None) -> tuple[str, list[dict]]:
    """Pick one state or qualification theme for the best open, unused jobs."""
    fresh = eligible_jobs(jobs, state, today or date.today())
    if not fresh:
        return "", []
    if state:
        return state, fresh[:max_jobs]
    by_qual: dict[str, list[dict]] = {}
    for j in fresh:
        for q in j.get("qualifications") or ["Any"]:
            by_qual.setdefault(q, []).append(j)
    # theme = the qualification whose top jobs score highest in total
    theme = max(by_qual, key=lambda q: sum(j["score"] for j in by_qual[q][:max_jobs]))
    return theme, by_qual[theme][:max_jobs]
