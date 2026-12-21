"""Step 1 - Collect job listings from the sources in config/sources.yaml.

Source types:
  rss  - an RSS/Atom feed
  html - a web page. Either every link matching `link_selector`, or, with
         `item_selector`, one job per repeated block (title, link and date inside it)
  json - a JSON list the site's own page loads (e.g. RSSB's advertisement table)

Optional per source:
  include_keywords / exclude_keywords - keep / drop titles containing these words
  max_age_days  - skip items published longer ago than this
  fetch_detail  - open each job's page or PDF to find last date, salary, qualification
  detail_refresh_days - recheck unused notices after this many days (default 7)
  legacy_tls    - for old government servers that need legacy TLS renegotiation
                  (certificates are still checked)

Polite by default: respects robots.txt, waits between requests, and sends a
plain User-Agent. Only scrape sites whose terms allow it.
"""
import csv
import io
import ssl
import time
import urllib.robotparser
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin, urlparse

import certifi
import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter

from . import db, tag

USER_AGENT = "JobRadarBot/0.1 (+job alerts)"
TIMEOUT = 30
_robots: dict[str, urllib.robotparser.RobotFileParser] = {}
_session = requests.Session()  # keeps cookies: some gov sites (e.g. CPPP) need a session
_session.headers["User-Agent"] = USER_AGENT


class LegacyTLSAdapter(HTTPAdapter):
    """Allows legacy TLS renegotiation, which some old servers need. Certificates are still verified."""

    def init_poolmanager(self, *args, **kwargs):
        ctx = ssl.create_default_context(cafile=certifi.where())
        ctx.options |= getattr(ssl, "OP_LEGACY_SERVER_CONNECT", 0x4)
        kwargs["ssl_context"] = ctx
        return super().init_poolmanager(*args, **kwargs)


def use_legacy_tls(url: str) -> None:
    _session.mount("{0.scheme}://{0.netloc}/".format(urlparse(url)), LegacyTLSAdapter())


def allowed_by_robots(url: str) -> bool:
    base = "{0.scheme}://{0.netloc}".format(urlparse(url))
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        resp = _session.get(base + "/robots.txt", timeout=TIMEOUT)
        if resp.status_code in (404, 410):
            rp.parse([])
        elif resp.status_code in (401, 403):
            rp.disallow_all = True
        else:
            # Let collection report a rate limit or outage and try again next run.
            resp.raise_for_status()
            rp.parse(resp.text.splitlines())
        _robots[base] = rp
    return _robots[base].can_fetch(USER_AGENT, url)


def _get(url: str) -> requests.Response:
    if not allowed_by_robots(url):
        raise PermissionError(f"robots.txt disallows {url}")
    resp = _session.get(url, timeout=TIMEOUT)
    resp.raise_for_status()
    return resp


def fetch(url: str) -> str:
    resp = _get(url)
    resp.encoding = resp.apparent_encoding or resp.encoding
    return resp.text


def to_iso_date(text: str | None) -> str | None:
    """'18 Dec 2026', '2026-11-17T10:00:00Z' or '17/11/2026' -> '2026-12-18'."""
    if not text:
        return None
    text = text.strip()
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")[:19]).date().isoformat()
    except ValueError:
        found = tag.parse_date(text)
        return found.isoformat() if found else None


def _text(el, *names) -> str:
    for name in names:
        found = el.find(name)
        if found is not None:
            if found.text and found.text.strip():
                return found.text.strip()
            if found.get("href"):
                return found.get("href")
    return ""


def _job(source: dict, title: str, url: str, summary: str = "", published: str | None = None) -> dict:
    return {"source": source["name"], "source_kind": source.get("kind"), "title": title.strip(),
            "url": url, "summary": summary[:2000], "published": published}


def parse_rss(xml_text: str, source: dict) -> list[dict]:
    root = ET.fromstring(xml_text.encode() if isinstance(xml_text, str) else xml_text)
    atom = "{http://www.w3.org/2005/Atom}"
    items = root.findall(".//item") or root.findall(f".//{atom}entry")
    jobs = []
    for it in items:
        title = _text(it, "title", f"{atom}title")
        link = _text(it, "link")
        if not link:
            # Atom often puts its API/self link before the human-readable notice.
            link = next((a.get("href") for a in it.findall(f"{atom}link")
                         if a.get("rel", "alternate") == "alternate" and a.get("href")), "")
        link = urljoin(source.get("url", ""), link) if link else ""
        if not title or not link:
            continue
        summary = BeautifulSoup(_text(it, "description", f"{atom}summary"), "html.parser").get_text(" ", strip=True)
        raw_date = _text(it, "pubDate", f"{atom}published", f"{atom}updated")
        try:
            published = parsedate_to_datetime(raw_date).date().isoformat()
        except (ValueError, TypeError, OverflowError):
            published = to_iso_date(raw_date)
        jobs.append(_job(source, title, link, summary, published))
    return jobs


def parse_html(html: str, source: dict) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    jobs, seen = [], set()

    def add(title: str, href: str | None, published: str | None = None):
        if not title or not href or href.startswith(("javascript:", "#", "mailto:")):
            return
        url = urljoin(source["url"], href)
        if url not in seen:
            seen.add(url)
            jobs.append(_job(source, title, url, published=to_iso_date(published)))

    if source.get("item_selector"):  # one job per repeated block
        for item in soup.select(source["item_selector"]):
            t = item.select_one(source["title_selector"])
            a = item.select_one(source.get("link_selector", "a"))
            d = item.select_one(source["date_selector"]) if source.get("date_selector") else None
            add(t.get_text(" ", strip=True) if t else "", a.get("href") if a else None,
                d.get_text(" ", strip=True) if d else None)
    else:
        for a in soup.select(source["link_selector"]):
            add(a.get_text(" ", strip=True), a.get("href"))
    return jobs


def parse_json(body: str, source: dict) -> list[dict]:
    """A JSON list: `items_key` holds the rows; `title` and `link` are templates over row fields."""
    import json

    rows = json.loads(body)
    for key in source.get("items_key", "").split("."):
        rows = rows[key] if key else rows
    jobs = []
    for row in rows:
        try:
            title = source["title"].format(**row)
            link = source["link"].format(**row)
        except (KeyError, IndexError):
            continue
        jobs.append(_job(source, title, link, published=to_iso_date(row.get(source.get("date_field", ""), ""))))
    return jobs


def keep(job: dict, source: dict, today: date) -> bool:
    title = job["title"].lower()
    include = [k.lower() for k in source.get("include_keywords", [])]
    exclude = [k.lower() for k in source.get("exclude_keywords", [])]
    if include and not any(k in title for k in include):
        return False
    if any(k in title for k in exclude):
        return False
    max_age = source.get("max_age_days")
    if max_age and job.get("published"):
        if date.fromisoformat(job["published"]) < today - timedelta(days=max_age):
            return False
    return True


def pdf_text(data: bytes, max_pages: int = 4) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    return " ".join((p.extract_text() or "") for p in reader.pages[:max_pages])


def detail_text(url: str, max_chars: int = 6000) -> str:
    """Visible text of a job's own page or PDF, used to find dates, salary and qualification."""
    resp = _get(url)
    if (urlparse(url).path.lower().endswith(".pdf") or "pdf" in resp.headers.get("Content-Type", "").lower()
            or resp.content.startswith(b"%PDF-")):
        return " ".join(pdf_text(resp.content).split())[:max_chars]
    soup = BeautifulSoup(resp.text, "html.parser")
    for t in soup(["script", "style", "nav", "header", "footer"]):
        t.decompose()
    return soup.get_text(" ", strip=True)[:max_chars]


PARSERS = {"rss": parse_rss, "html": parse_html, "json": parse_json}


def refresh_notice(conn, job: dict, source: dict, delay: float, today: date) -> str:
    """Recover missing detail and recheck a still-listed notice while it is unused."""
    jid = db.job_id(job["url"])
    old = conn.execute(
        "SELECT j.title, j.published, j.summary, d.listing_summary, d.checked_on "
        "FROM jobs j LEFT JOIN notice_details d ON d.job_id = j.id "
        "WHERE j.id = ? AND j.source = ? AND j.used_in_reel = 0", (jid, job["source"])
    ).fetchone()
    if old is None:
        return "skipped"
    summary = job.get("summary", "")
    changed_listing = ((old["title"], old["published"]) != (job["title"], job.get("published"))
                       or (old["listing_summary"] is not None and old["listing_summary"] != summary))
    if old["checked_on"] and not changed_listing:
        age = (today - date.fromisoformat(old["checked_on"])).days
        if age < source.get("detail_refresh_days", 7):
            return "skipped"

    time.sleep(delay)
    try:
        text = detail_text(job["url"])
        if not text.strip():
            raise ValueError("no readable text in the notice")
        combined = (summary + " " + text).strip()
        result = "checked"
    except Exception as exc:  # a bad page or PDF must not stop the source
        print(f"  detail unavailable for {job['url']}: {exc}")
        if not changed_listing:
            return "failed"  # retain the previous text, if any, and retry next run
        # A revised listing invalidates the facts extracted from its old document.
        combined = summary
        result = "failed"

    with conn:
        if changed_listing or combined != old["summary"]:
            # The normal tag step picks up NULL job_type; old dates/scores must
            # not qualify the changed notice for a reel in the meantime.
            conn.execute(
                "UPDATE jobs SET title = ?, published = ?, summary = ?, qualifications = '[]', states = '[]', "
                "salary = NULL, last_date = NULL, job_type = NULL, vacancies = NULL, score = 0 "
                "WHERE id = ? AND used_in_reel = 0", (job["title"], job.get("published"), combined, jid)
            )
        if result == "checked":
            conn.execute("INSERT OR REPLACE INTO notice_details (job_id, listing_summary, checked_on) VALUES (?,?,?)",
                         (jid, summary, today.isoformat()))
        else:
            conn.execute("DELETE FROM notice_details WHERE job_id = ?", (jid,))
    return result


def collect_source(conn, source: dict, delay: float = 2.0, today: date | None = None) -> int:
    today = today or date.today()
    if source.get("legacy_tls"):
        use_legacy_tls(source["url"])
    rows = PARSERS[source["type"]](fetch(source["url"]), source)
    unique = {}
    for job in rows:
        if keep(job, source, today):
            unique.setdefault(job["url"], job)
    jobs = list(unique.values())[: source.get("max_items", 50)]
    new = checked = failed = 0
    for job in jobs:
        new += db.insert_job(conn, job)
        if source.get("fetch_detail"):
            result = refresh_notice(conn, job, source, delay, today)
            checked += result == "checked"
            failed += result == "failed"
    print(f"  {source['name']}: {len(rows)} listings read, {len(jobs)} in scope, "
          f"{checked} details checked, {failed} unavailable")
    return new


def collect_all(conn, sources: list[dict], delay: float = 2.0) -> dict[str, int | str]:
    report = {}
    for src in sources:
        if not src.get("enabled", True):
            continue
        try:
            report[src["name"]] = collect_source(conn, src, delay)
        except Exception as e:  # one broken source must not stop the others
            report[src["name"]] = f"error: {e}"
        time.sleep(delay)
    return report


def import_csv(conn, path: str) -> int:
    """Manual fallback: a CSV with columns title,url[,summary,source,source_kind]."""
    new = 0
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if not row.get("title") or not row.get("url"):
                continue
            row.setdefault("source", "manual")
            row["source"] = row["source"] or "manual"
            new += db.insert_job(conn, row)
    return new
