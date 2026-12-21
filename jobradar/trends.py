"""Topic evidence for planning a jobs reel. Network sources are optional."""
import re
from dataclasses import dataclass, field
from xml.etree import ElementTree

import requests

GOOGLE_TRENDS = "https://trends.google.com/trending/rss"
YOUTUBE_SUGGEST = "https://suggestqueries.google.com/complete/search"

JOB_WORDS = re.compile(r"job|naukri|vacanc|bharti|recruit|नौकरी|भर्ती|जॉब")
NOISE = re.compile(r"song|movie|film|series|motivation|status|video|gana|गाना|shayari|comedy|kumar")
STOPWORDS = set("""from home work full time part with without for and the near how this that kaun kaise kya list pass
form apply online latest new today notification salary govt government private
company jobs job vacancy vacancies recruitment sarkari naukri bharti hindi
हिंदी सरकारी नौकरी भर्ती जॉब""".split())


def normalized(text: str) -> str:
    # Include Devanagari vowel marks in a word. Splitting on \W breaks Hindi terms.
    return " ".join(re.findall(r"[a-z0-9\u0900-\u0963\u0966-\u097f]+", text.casefold()))


def matches(title: str, term: str) -> bool:
    term = normalized(term)
    return bool(term) and f" {term} " in f" {normalized(title)} "


def autocomplete(seed: str, youtube: bool = True) -> list[str]:
    params = {"client": "firefox", "q": seed, "hl": "hi", "gl": "in"}
    if youtube:
        params["ds"] = "yt"
    response = requests.get(YOUTUBE_SUGGEST, params=params, timeout=5)
    response.raise_for_status()
    body = response.json()
    if not isinstance(body, list) or len(body) < 2 or not isinstance(body[1], list):
        raise ValueError("unexpected autocomplete response")
    return [phrase.casefold() for phrase in body[1] if isinstance(phrase, str)]


def trending_searches() -> list[str]:
    response = requests.get(GOOGLE_TRENDS, params={"geo": "IN"}, timeout=5)
    response.raise_for_status()
    channel = ElementTree.fromstring(response.content).find("channel")
    if channel is None:
        raise ValueError("unexpected Trends feed")
    return [title.text.strip() for title in channel.findall("./item/title")
            if title.text and title.text.strip()]


@dataclass
class Signals:
    # Keep the actual query beside each keyword an editor may want to investigate.
    terms: dict[str, dict[str, str]] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    google_query_count: int | None = None

    def add(self, term: str, source: str, evidence: str) -> None:
        term = normalized(term)
        if term:
            self.terms.setdefault(term, {}).setdefault(source, evidence)


def discover(manual: list[str], settings: dict, offline: bool = False) -> Signals:
    signals = Signals()
    for term in manual:
        signals.add(term, "Editorial watchlist", term)
    if offline:
        return signals
    if settings.get("use_google_trends", False):
        try:
            queries = trending_searches()
            signals.google_query_count = len(queries)
            for query in queries:
                signals.add(query, "Google Trends India", query)
        except (requests.RequestException, ValueError, ElementTree.ParseError):
            signals.warnings.append("Google Trends India feed unavailable")
    if settings.get("use_autocomplete", True):
        for seed in settings.get("seeds", []):
            try:
                phrases = autocomplete(seed)
            except (requests.RequestException, ValueError):
                signals.warnings.append(f"YouTube suggestions unavailable for '{seed}'")
                continue
            for phrase in phrases:
                if not JOB_WORDS.search(phrase) or NOISE.search(phrase):
                    continue
                for word in normalized(phrase).split():
                    if len(word) >= 3 and word not in STOPWORDS and not word.isdecimal():
                        signals.add(word, "YouTube suggestion", phrase)
    return signals


def topic_notices(topic: str, eligible: list[dict]) -> tuple[str | None, list[dict]]:
    """Resolve the labels printed by the planner against the same sorted inventory."""
    key = normalized(topic)
    if key.endswith(" openings"):
        for job in eligible:
            for qualification in job.get("qualifications") or []:
                if key == normalized(f"{qualification} openings"):
                    return qualification, [j for j in eligible if qualification in (j.get("qualifications") or [])]
    return None, [j for j in eligible if matches(j["title"], topic)]


def reel_ideas(signals: Signals, eligible: list[dict]) -> list[tuple[str, dict, list[dict]]]:
    """Group eligible notices by a matching search term or extracted qualification."""
    ideas = []
    for term, evidence in signals.terms.items():
        qualification, jobs = topic_notices(term, eligible)
        if jobs and qualification is None:
            ideas.append((term, evidence, jobs))
    # The feed can be dominated by non-job news. Offer a sourced audience angle
    # even on days when no outside signal matches any open recruitment.
    by_qualification = {}
    for job in eligible:
        for qual in job.get("qualifications") or []:
            by_qualification.setdefault(qual, []).append(job)
    for qual, jobs in by_qualification.items():
        ideas.append((f"{qual} openings", {"Eligibility in notice": qual}, jobs))

    def priority(idea):
        topic, evidence, jobs = idea
        return ("Google Trends India" not in evidence, "YouTube suggestion" not in evidence,
                "Editorial watchlist" not in evidence, -len(jobs), -jobs[0]["score"], topic)

    return sorted(ideas, key=priority)
