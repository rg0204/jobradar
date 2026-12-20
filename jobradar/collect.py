"""Step 1 - Collect job listings from the sources in config/sources.yaml.

Two source types cover most job sites:
  rss  - an RSS/Atom feed
  html - a page with a list of links; you give a CSS selector for the links

Polite by default: respects robots.txt, waits between requests, and sends a
plain User-Agent. Only scrape sites whose terms allow it.
"""
import csv
import time
import urllib.robotparser
import xml.etree.ElementTree as ET
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from . import db

USER_AGENT = "JobRadarBot/0.1 (+job alerts)"
TIMEOUT = 20
_robots: dict[str, urllib.robotparser.RobotFileParser] = {}
_session = requests.Session()  # keeps cookies: some gov sites (e.g. CPPP) need a session
_session.headers["User-Agent"] = USER_AGENT


def allowed_by_robots(url: str) -> bool:
    base = "{0.scheme}://{0.netloc}".format(urlparse(url))
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            resp = requests.get(base + "/robots.txt", headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
            rp.parse(resp.text.splitlines() if resp.status_code == 200 else [])
        except requests.RequestException:
            rp.parse([])  # robots.txt unreachable: treat as no rules
        _robots[base] = rp
    return _robots[base].can_fetch(USER_AGENT, url)


def fetch(url: str) -> str:
    if not allowed_by_robots(url):
        raise PermissionError(f"robots.txt disallows {url}")
    resp = _session.get(url, timeout=TIMEOUT)
    resp.raise_for_status()
    resp.encoding = resp.apparent_encoding or resp.encoding
    return resp.text


def _text(el, *names) -> str:
    for name in names:
        found = el.find(name)
        if found is not None:
            if found.text and found.text.strip():
                return found.text.strip()
            if found.get("href"):
                return found.get("href")
    return ""


def parse_rss(xml_text: str, source: dict) -> list[dict]:
    root = ET.fromstring(xml_text.encode() if isinstance(xml_text, str) else xml_text)
    atom = "{http://www.w3.org/2005/Atom}"
    items = root.findall(".//item") or root.findall(f".//{atom}entry")
    jobs = []
    for it in items:
        title = _text(it, "title", f"{atom}title")
        link = _text(it, "link", f"{atom}link")
        if not title or not link:
            continue
        summary = BeautifulSoup(_text(it, "description", f"{atom}summary"), "html.parser").get_text(" ", strip=True)
        jobs.append({
            "source": source["name"], "source_kind": source.get("kind"),
            "title": title, "url": link, "summary": summary[:2000],
            "published": _text(it, "pubDate", f"{atom}updated") or None,
        })
    return jobs


def parse_html(html: str, source: dict) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    include = [k.lower() for k in source.get("include_keywords", [])]
    jobs, seen = [], set()
    for a in soup.select(source["link_selector"]):
        title = a.get_text(" ", strip=True)
        href = a.get("href")
        if not title or not href or href.startswith(("javascript:", "#", "mailto:")):
            continue
        url = urljoin(source["url"], href)
        if url in seen:
            continue
        if include and not any(k in title.lower() for k in include):
            continue
        seen.add(url)
        jobs.append({"source": source["name"], "source_kind": source.get("kind"), "title": title, "url": url})
    return jobs


def detail_text(url: str, max_chars: int = 4000) -> str:
    """Visible text of a job's own page, used to find dates, salary and qualification."""
    if url.lower().endswith(".pdf"):
        return ""  # PDFs need a PDF reader; the title alone is used
    soup = BeautifulSoup(fetch(url), "html.parser")
    for tag in soup(["script", "style", "nav", "header", "footer"]):
        tag.decompose()
    return soup.get_text(" ", strip=True)[:max_chars]


def collect_source(conn, source: dict, delay: float = 2.0) -> int:
    body = fetch(source["url"])
    jobs = parse_rss(body, source) if source["type"] == "rss" else parse_html(body, source)
    jobs = jobs[: source.get("max_items", 50)]
    new = 0
    for job in jobs:
        if db.insert_job(conn, job):
            new += 1
            if source.get("fetch_detail"):
                time.sleep(delay)
                try:
                    text = detail_text(job["url"])
                    db.update_job(conn, db.job_id(job["url"]), summary=(job.get("summary", "") + " " + text).strip())
                except (requests.RequestException, PermissionError) as e:
                    print(f"  detail skipped for {job['url']}: {e}")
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
