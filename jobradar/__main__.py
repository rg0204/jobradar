"""JobRadar command line.

  python -m jobradar run            collect -> tag -> rank -> make 1 reel (draft)
  add --channel NAME to use config/channels/NAME.yaml (e.g. --channel rajasthan)
  python -m jobradar collect        step 1 only
  python -m jobradar import FILE    add jobs by hand from a CSV (title,url,...)
  python -m jobradar tag            step 2
  python -m jobradar rank           step 3, prints the top jobs
  python -m jobradar trends         show topic evidence and open notices; --offline uses local data only
  python -m jobradar make           steps 4+5: script + video for the best unused jobs
  python -m jobradar list           show reels and their status
  python -m jobradar approve ID     mark a draft reel as checked and ready
  python -m jobradar reject ID
  python -m jobradar publish        step 6: post every approved reel to Instagram
  python -m jobradar updates        exam-updates reel (results, exam dates, answer keys...) from official news
  python -m jobradar voices [a,b]   short samples of the channel's voice, or of voices a, b... to compare
"""
import argparse
import os
import sys
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

# Install the operating system's trust store before HTTP clients create their contexts.
if __name__ == "__main__":
    import truststore
    truststore.inject_into_ssl()

import yaml

from . import ROOT, collect, db, produce, rank, script, tag, trends, updates

OUT = ROOT / "out"


def load_env(path: Path = ROOT / ".env") -> None:
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            value = value.split(" #", 1)[0].split("\t#", 1)[0].strip()  # drop comments after the value
            if value:
                os.environ.setdefault(key.strip(), value)


def load_yaml(name: str) -> dict:
    return yaml.safe_load((ROOT / "config" / name).read_text()) or {}


def merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in over.items():
        out[k] = merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def load_settings(channel: str | None) -> dict:
    settings = load_yaml("settings.yaml")
    if channel:
        path = ROOT / "config" / "channels" / f"{channel}.yaml"
        if not path.exists():
            sys.exit(f"no channel config at {path}")
        settings = merge(settings, yaml.safe_load(path.read_text()) or {})
    return settings


def manual_trends() -> list[str]:
    path = ROOT / "config" / "trends.txt"
    return [l for l in path.read_text().splitlines() if l.strip() and not l.startswith("#")] if path.exists() else []


def voice_args(reel_cfg: dict) -> dict:
    return {"voice": reel_cfg.get("voice", "hi-IN-Neural2-A"), "music": reel_cfg.get("music"),
            "voice_provider": reel_cfg.get("voice_provider", "google"), "voice_rate": reel_cfg.get("voice_rate")}


def cmd_collect(conn, settings):
    sources = load_yaml("sources.yaml").get("sources", [])
    report = collect.collect_all(conn, sources, delay=settings.get("collect", {}).get("delay_seconds", 2))
    for name, result in report.items():
        print(f"  {name}: {result if isinstance(result, str) else f'{result} new'}")


def cmd_tag(conn, settings):
    jobs = db.all_jobs(conn, "used_in_reel = 0")
    changed = 0
    for j in jobs:
        facts = tag.tag_job(j)
        if any(j[key] != value for key, value in facts.items()):
            db.update_job(conn, j["id"], **facts, score=0)
            changed += 1
    print(f"  checked {len(jobs)} unused jobs, updated tags for {changed}")


def topic_signals(settings, offline):
    signals = trends.discover(manual_trends(), settings.get("trends", {}), offline)
    for warning in signals.warnings:
        print(f"  {warning}", file=sys.stderr)
    return signals


def scored_jobs(conn, settings, terms):
    jobs = db.all_jobs(conn)
    for job in jobs:
        job["score"] = rank.score_job(job, settings.get("audience", {}), terms)
    return jobs


def cmd_rank(conn, settings, show: int = 10, offline: bool = False):
    signals = topic_signals(settings, offline)
    jobs = scored_jobs(conn, settings, list(signals.terms))
    for job in jobs:
        db.update_job(conn, job["id"], score=job["score"])
    print(f"  ranked {len(jobs)} jobs with {len(signals.terms)} topic keywords")
    for j in rank.eligible_jobs(jobs, settings.get("reel", {}).get("state"), date.today())[:show]:
        print(f"  {j['score']:5.1f}  {j['title'][:70]}  | {','.join(j['qualifications'])} | last {j['last_date']}")


def topic_inventory(conn, settings):
    # The preview and its draft use the same order even if live search signals change.
    jobs = scored_jobs(conn, settings, manual_trends())
    return rank.eligible_jobs(jobs, settings.get("reel", {}).get("state"), date.today())


def cmd_trends(conn, settings, offline=False):
    signals = topic_signals(settings, offline)
    reel = settings.get("reel", {})
    eligible = topic_inventory(conn, settings)
    noun = "notice" if len(eligible) == 1 else "notices"
    print(f"{len(eligible)} open, unused {noun} for this channel")
    if not eligible:
        print("Collect and tag notices with an application deadline to see reel ideas.")
        return
    ideas = trends.reel_ideas(signals, eligible)
    if signals.google_query_count is not None:
        matched = sum("Google Trends India" in evidence for _, evidence, _ in ideas)
        print(f"Google Trends India: {matched} matching topics from {signals.google_query_count} feed queries")
        print("Search trend source: https://trends.google.com/trending?geo=IN")
    if not ideas:
        print("No topics match these notices. Review their titles or add a term to config/trends.txt.")
    for topic, evidence, notices in ideas[:8]:
        noun = "notice" if len(notices) == 1 else "notices"
        print(f"\n{topic} ({len(notices)} matching {noun})")
        for source, detail in evidence.items():
            print(f"  {source}: {detail}")
        for job in notices[:reel.get("max_jobs", 5)]:
            print(f"  - {job['title']} | last date {job['last_date']} | {job['url']}")


def save_draft(conn, theme, items, data, settings, channel, *, exam_updates=False):
    """Finish the video before consuming notices, including when two runs overlap."""
    OUT.mkdir(parents=True, exist_ok=True)
    design = settings.get("design", {})
    if exam_updates:
        design = {**design, "badge": settings.get("updates", {}).get("badge", "EXAM UPDATE")}
    with TemporaryDirectory(dir=OUT) as tmp:
        staged = Path(tmp) / "draft"
        video = produce.render_reel(data, staged, design, **voice_args(settings.get("reel", {})))
        (staged / "caption.txt").write_text(data["caption"], encoding="utf-8")
        with conn:
            rid = db.reserve_reel(conn, theme, [item["id"] for item in items], data, exam_updates=exam_updates)
            kind = "_updates" if exam_updates else ""
            dest = OUT / f"reel_{rid:04d}_{channel or 'main'}{kind}_{date.today().isoformat()}"
            if dest.exists():  # Another database may have rendered the same ID into OUT.
                dest = dest.with_name(f"{dest.name}_{Path(tmp).name}")
            conn.execute("UPDATE reels SET video_path = ? WHERE id = ?", (str(dest / video.name), rid))
            staged.rename(dest)
    return rid, dest / video.name


def cmd_make(conn, settings, channel: str | None = None, topic: str | None = None, offline: bool = False):
    reel_cfg = settings.get("reel", {})
    state = reel_cfg.get("state")
    limit = reel_cfg.get("max_jobs", 5)
    if topic is not None:
        topic = topic.strip()
        qualification, jobs = trends.topic_notices(topic, topic_inventory(conn, settings))
        jobs = jobs[:limit]
        if not jobs:
            print(f"  No open, unused notices match topic '{topic}' for this channel.")
            return None
        theme = qualification or state or "Any"
        state_hook = bool(state and not qualification)
    else:
        theme, jobs = rank.pick_reel_jobs(db.all_jobs(conn), limit, state=state)
        state_hook = bool(state)
    if not jobs:
        print("  no unused jobs with a positive score; run collect/tag/rank first")
        return None
    data = script.write_script(theme, jobs, reel_cfg.get("style", "hindi"), is_state=state_hook,
                               voice_style=reel_cfg.get("voice_style"), allow_ai=not offline)
    if topic is not None:
        if not qualification:
            label = "भर्ती नोटिस" if data["style"] == "hindi" else "bharti notices"
            data["hook"] = f"{topic} • {len(jobs)} {label}"
        theme = topic
    if offline and reel_cfg.get("voice_provider") != "macos":
        settings = merge(settings, {"reel": {"voice_provider": "none"}})
    rid, video = save_draft(conn, theme, jobs, data, settings, channel)
    print(f"  reel {rid} ({theme}, {len(jobs)} jobs, script by {data['written_by']}): {video}")
    print(f"  check the video and caption.txt, then: python -m jobradar approve {rid}")
    return rid


def cmd_updates(settings, db_path: str, channel: str | None = None):
    cfg = settings.get("updates", {})
    style = settings.get("reel", {}).get("style", "hinglish")
    who = settings.get("reel", {}).get("state") or "Sarkari"
    conn = updates.connect(db_path)
    report = updates.collect_updates(conn, load_yaml("sources.yaml").get("update_sources", []))
    for name, result in report.items():
        print(f"  {name}: {result if isinstance(result, str) else f'{result} new'}")
    items = updates.pick(conn, cfg.get("max_items", 4), cfg.get("days", 7), cfg.get("boost"))
    if not items:
        print("  no new updates in the last few days")
        return None
    for u in items:
        print(f"  - {u['published']}  {u['board']}  {u['exam']}  [{u['category']}]")
    data = updates.write_script(who, items, style, voice_style=settings.get("reel", {}).get("voice_style"))
    rid, video = save_draft(conn, "updates", items, data, settings, channel, exam_updates=True)
    print(f"  reel {rid} (exam updates, {len(items)} items): {video}")
    print(f"  check the video and caption.txt, then: python -m jobradar approve {rid}")
    return rid


SAMPLE_TEXT = {
    "hindi": "{who} वालों, आज के ज़रूरी अपडेट! Conductor 2024 का cut-off जारी हुआ है, और Lab Attendant की exam "
             "district list आ गई है। Official link caption में है। रोज़ updates के लिए follow करो!",
    "hinglish": "{who} walon, aaj ke zaroori updates! Conductor 2024 ka cut-off jaari hua hai, aur Lab Attendant ki "
                "exam district list aa gayi hai. Official link caption mein hai. Roz updates ke liye follow karo!",
}


def cmd_voices(settings, names: str | None):
    from . import tts
    from .updates import STATE_HI
    reel = settings.get("reel", {})
    style = reel.get("voice_style") or reel.get("style", "hindi")
    who = reel.get("state") or "Sarkari"
    text = SAMPLE_TEXT[style].format(who=STATE_HI.get(who, who) if style == "hindi" else who)
    out = OUT / "voice_samples"
    out.mkdir(parents=True, exist_ok=True)
    for voice in (names.split(",") if names else [reel.get("voice", "hi-IN-Neural2-A")]):
        voice = voice.strip()
        try:
            path = tts.synthesize(text, out / voice, voice=voice, rate=reel.get("voice_rate"),
                                  provider=reel.get("voice_provider", "google"))
            print(f"  {voice}: {path or 'skipped'}")
        except Exception as e:
            print(f"  {voice}: failed: {e}")


def cmd_list(conn):
    for r in db.reels(conn):
        print(f"  #{r['id']:<4} {r['status']:<10} {r['theme']:<9} {len(r['job_ids'])} jobs  {r['video_path'] or ''}")


def cmd_publish(conn):
    from . import publish
    todo = db.reels(conn, "approved")
    if not todo:
        print("  nothing approved to publish")
    for r in todo:
        try:
            media_id = publish.publish_reel(Path(r["video_path"]), r["script"]["caption"])
            db.update_reel(conn, r["id"], status="published", ig_media_id=media_id)
            print(f"  reel {r['id']} published: media id {media_id}")
        except publish.InstagramError as e:
            print(f"  reel {r['id']} failed: {e}")


def main(argv=None):
    load_env()
    p = argparse.ArgumentParser(prog="jobradar", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["run", "collect", "import", "tag", "rank", "trends", "make", "list",
                                       "approve", "reject", "publish", "updates", "voices"])
    p.add_argument("arg", nargs="?", help="CSV path for import, reel id for approve/reject, voice names for voices")
    p.add_argument("--db", default=str(db.DEFAULT_DB))
    p.add_argument("--channel", help="channel config in config/channels/, e.g. rajasthan")
    p.add_argument("--offline", action="store_true", help="use local sources only for rank, trends or make")
    p.add_argument("--topic", help="make a reel for a topic shown by trends")
    a = p.parse_args(argv)
    if a.offline and a.command not in ("rank", "trends", "make"):
        p.error("--offline applies to rank, trends and make")
    if a.topic is not None and a.command != "make":
        p.error("--topic applies to make")
    conn = db.connect(a.db)
    settings = load_settings(a.channel)

    if a.command == "run":
        print("1. collect"); cmd_collect(conn, settings)
        print("2. tag"); cmd_tag(conn, settings)
        print("3. rank"); cmd_rank(conn, settings, show=5)
        print("4-5. script + video"); cmd_make(conn, settings, a.channel)
    elif a.command == "collect":
        cmd_collect(conn, settings)
    elif a.command == "import":
        if not a.arg:
            sys.exit("usage: python -m jobradar import jobs.csv")
        print(f"  imported {collect.import_csv(conn, a.arg)} new jobs")
    elif a.command == "tag":
        cmd_tag(conn, settings)
    elif a.command == "rank":
        cmd_rank(conn, settings, offline=a.offline)
    elif a.command == "trends":
        cmd_trends(conn, settings, offline=a.offline)
    elif a.command == "make":
        cmd_make(conn, settings, a.channel, topic=a.topic, offline=a.offline)
    elif a.command == "list":
        cmd_list(conn)
    elif a.command in ("approve", "reject"):
        if not a.arg or not db.get_reel(conn, int(a.arg)):
            sys.exit("give a reel id from `python -m jobradar list`")
        db.update_reel(conn, int(a.arg), status="approved" if a.command == "approve" else "rejected")
        print(f"  reel {a.arg} {a.command}d")
    elif a.command == "publish":
        cmd_publish(conn)
    elif a.command == "updates":
        cmd_updates(settings, a.db, a.channel)
    elif a.command == "voices":
        cmd_voices(settings, a.arg)


if __name__ == "__main__":
    main()
