"""JobRadar command line.

  python -m jobradar run            collect -> tag -> rank -> make 1 reel (draft)
  add --channel NAME to use config/channels/NAME.yaml (e.g. --channel rajasthan)
  python -m jobradar collect        step 1 only
  python -m jobradar import FILE    add jobs by hand from a CSV (title,url,...)
  python -m jobradar tag            step 2
  python -m jobradar rank           step 3, prints the top jobs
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

import yaml

from . import ROOT, collect, db, produce, rank, script, tag, updates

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
    jobs = db.all_jobs(conn, "job_type IS NULL")
    for j in jobs:
        db.update_job(conn, j["id"], **tag.tag_job(j))
    print(f"  tagged {len(jobs)} jobs")


def cmd_rank(conn, settings, show: int = 10):
    t = settings.get("trends", {})
    trends = rank.trend_keywords(manual_trends(), t.get("seeds", []), t.get("use_autocomplete", True))
    jobs = db.all_jobs(conn)
    for j in jobs:
        db.update_job(conn, j["id"], score=rank.score_job(j, settings.get("audience", {}), trends))
    print(f"  ranked {len(jobs)} jobs with {len(trends)} trend keywords")
    for j in sorted(db.all_jobs(conn, "score > 0 AND used_in_reel = 0"), key=lambda j: -j["score"])[:show]:
        print(f"  {j['score']:5.1f}  {j['title'][:70]}  | {','.join(j['qualifications'])} | last {j['last_date'] or '?'}")


def cmd_make(conn, settings, channel: str | None = None):
    reel_cfg = settings.get("reel", {})
    state = reel_cfg.get("state")
    theme, jobs = rank.pick_reel_jobs(db.all_jobs(conn), reel_cfg.get("max_jobs", 5), state=state)
    if not jobs:
        print("  no unused jobs with a positive score; run collect/tag/rank first")
        return None
    data = script.write_script(theme, jobs, reel_cfg.get("style", "hindi"), is_state=bool(state),
                               voice_style=reel_cfg.get("voice_style"))
    rid = db.insert_reel(conn, theme, [j["id"] for j in jobs], data)
    out_dir = OUT / f"reel_{rid:04d}_{channel or 'main'}_{date.today().isoformat()}"
    video = produce.render_reel(data, out_dir, settings.get("design"), **voice_args(reel_cfg))
    (out_dir / "caption.txt").write_text(data["caption"], encoding="utf-8")
    db.update_reel(conn, rid, video_path=str(video))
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
    rid = db.insert_reel(conn, "updates", [u["id"] for u in items], data)
    updates.mark_used(conn, items)
    out_dir = OUT / f"reel_{rid:04d}_{channel or 'main'}_updates_{date.today().isoformat()}"
    design = {**settings.get("design", {}), "badge": cfg.get("badge", "EXAM UPDATE")}
    video = produce.render_reel(data, out_dir, design, **voice_args(settings.get("reel", {})))
    (out_dir / "caption.txt").write_text(data["caption"], encoding="utf-8")
    db.update_reel(conn, rid, video_path=str(video))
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
    p.add_argument("command", choices=["run", "collect", "import", "tag", "rank", "make", "list",
                                       "approve", "reject", "publish", "updates", "voices"])
    p.add_argument("arg", nargs="?", help="CSV path for import, reel id for approve/reject, voice names for voices")
    p.add_argument("--db", default=str(db.DEFAULT_DB))
    p.add_argument("--channel", help="channel config in config/channels/, e.g. rajasthan")
    a = p.parse_args(argv)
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
        cmd_rank(conn, settings)
    elif a.command == "make":
        cmd_make(conn, settings, a.channel)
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
