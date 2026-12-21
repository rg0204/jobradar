"""Step 4 - Write the reel script.

With Claude (ANTHROPIC_API_KEY or `ant auth login`): natural script in the channel's style.
Without it: a fixed template, so the pipeline still runs for free.

The hook, narration and caption opener can be generated. The fact cards,
featured deadline and notice links come directly from the tagged listings.

Styles:
  hindi    - Hindi in Devanagari script
  hinglish - Hindi + English mixed, written in English (Roman) letters
"""
import json
import os
import re
from datetime import date
from textwrap import shorten

from pydantic import BaseModel, Field

MODEL = "claude-opus-5-5"

LANGUAGE = {
    "hindi": "Hindi in Devanagari script",
    "hinglish": "Hinglish: everyday Hindi mixed with English, written ONLY in English (Roman) letters, "
                "the way young people text in India (e.g. 'Last date paas hai, jaldi apply karo')",
}

# Words the template and the video use, per style.
TEXT = {
    "hindi": {
        "qual": {"8th": "8वीं पास", "10th": "10वीं पास", "12th": "12वीं पास", "ITI": "ITI",
                 "Diploma": "डिप्लोमा", "BCom": "B.Com", "Engineer": "इंजीनियर", "Graduate": "ग्रेजुएट",
                 "Any": "नौकरी खोजने वालों"},
        "type": {"govt": "सरकारी", "psu": "PSU", "contract": "संविदा", "apprentice": "अप्रेंटिस",
                 "private": "प्राइवेट"},
        "label": {"qual": "योग्यता", "salary": "सैलरी", "last": "लास्ट डेट", "type": "टाइप", "posts": "पद"},
        "missing": "नोटिफिकेशन देखें",
        "hook_qual": "{who} के लिए {n} भर्ती नोटिस",
        "hook_state": "{who} वालों के लिए {n} भर्ती नोटिस",
        "voice": "{who} के लिए {n} भर्ती नोटिस हैं। {lead} पूरी योग्यता और आवेदन की शर्तें कैप्शन में दिए नोटिस में देखें।",
        "first_date": "इनमें सबसे पहले {name} के लिए आवेदन बंद होंगे, {last} को।",
        "opening": "पहला नोटिस है {name}।",
        "deadline_label": "सबसे नज़दीकी लास्ट डेट",
        "caption": "{who} के लिए भर्ती नोटिस। आवेदन से पहले योग्यता और ज़रूरी दस्तावेज़ जाँचें।",
        "warning": "हमेशा ऑफिशियल वेबसाइट से जानकारी चेक करें। नौकरी के लिए किसी को पैसे न दें।",
    },
    "hinglish": {
        "qual": {"8th": "8th pass", "10th": "10th pass", "12th": "12th pass", "ITI": "ITI",
                 "Diploma": "Diploma", "BCom": "B.Com", "Engineer": "Engineer", "Graduate": "Graduate",
                 "Any": "Job seekers"},
        "type": {"govt": "Sarkari", "psu": "PSU", "contract": "Contract", "apprentice": "Apprentice",
                 "private": "Private"},
        "label": {"qual": "Qualification", "salary": "Salary", "last": "Last date", "type": "Type",
                  "posts": "Posts"},
        "missing": "Notification dekho",
        "hook_qual": "{who} walon ke liye {n} bharti notices",
        "hook_state": "{who} walon ke liye {n} bharti notices",
        "voice": "{who} walon, aapke liye {n} bharti notices hain. {lead} Apply karne se pehle caption mein diye notice se qualification aur documents check karo.",
        "first_date": "Inmein sabse pehli last date {name} ki hai, {last}.",
        "opening": "Pehla notice hai {name}.",
        "deadline_label": "Sabse pehli last date",
        "caption": "{who} walon ke liye bharti notices. Apply karne se pehle qualification aur documents check karo.",
        "warning": "Hamesha official website se check karo. Naukri ke liye kisi ko paise mat do.",
    },
}


class Slide(BaseModel):
    headline: str = Field(description="Organisation and post name, max 6 words")
    lines: list[str] = Field(description="2-4 short lines, each 'Label: value', e.g. 'Salary: Rs 25,000'")


class ReelCopy(BaseModel):
    hook: str = Field(description="First on-screen line, max 8 words, makes the viewer stop scrolling")
    voiceover: str = Field(description="Spoken text for the whole reel, 55-75 words")
    caption_intro: str = Field(description="1-2 line Instagram caption opener, no links")
    hashtags: list[str] = Field(description="8-12 hashtags without the # sign")


class ReelScript(ReelCopy):
    slides: list[Slide]


def fmt_date(iso: str | None) -> str | None:
    return date.fromisoformat(iso).strftime("%d/%m/%Y") if iso else None


def job_facts(job: dict, style: str) -> dict:
    t = TEXT[style]
    return {
        "title": job["title"],
        "who_can_apply": [t["qual"].get(q, q) for q in job.get("qualifications") or []],
        "states": job.get("states") or [],
        "type": t["type"].get(job.get("job_type"), job.get("job_type")),
        "salary": job.get("salary"),
        "last_date": fmt_date(job.get("last_date")),
        "posts": job.get("vacancies"),
    }


SYSTEM = """You write Instagram reel scripts for a job-alert channel. The viewers are job seekers
in India: 10th/12th pass, ITI, diploma, graduates. Many are on low budgets and want it quick and clear.

Rules:
- Use ONLY the facts given. If a fact is null, write "{missing}" for it. Never guess a
  salary, date, fee, age limit or number of posts.
- Write in {language}. Simple everyday words, friendly, like an elder brother giving a tip.
- Use the opener to identify the audience or the earliest closing role in this shortlist.
  Avoid generic hype, unverified claims of novelty, and urgency unrelated to an application deadline.
- Never promise selection or a guaranteed job. Never ask anyone to pay for a job.
- The voiceover is read aloud in about 25 seconds: 55-75 words, written in {voice_language}.
  End by asking viewers to follow for daily job alerts, share with friends, and check the
  official link in the caption."""


def write_with_claude(jobs: list[dict], style: str, audience: str, voice_style: str) -> ReelCopy:
    import anthropic

    t = TEXT[style]
    client = anthropic.Anthropic()
    facts = [job_facts(j, style) for j in jobs]
    prompt = (f"Audience: {audience}.\n"
              f"Jobs (JSON):\n{json.dumps(facts, ensure_ascii=False, indent=1)}")
    response = client.beta.messages.parse(
        model=MODEL,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "low"},  # short, factual rewrite: low effort is enough
        system=SYSTEM.format(language=LANGUAGE[style], missing=t["missing"],
                             voice_language=LANGUAGE[voice_style]),
        messages=[{"role": "user", "content": prompt}],
        output_format=ReelCopy,
    )
    if response.stop_reason == "refusal" or response.parsed_output is None:
        raise RuntimeError(f"Claude returned no script (stop_reason={response.stop_reason})")
    return response.parsed_output


def display_title(title: str) -> str:
    """Drop RPSC/RSSB notice boilerplate, retaining amendments and exam years."""
    role = re.sub(r"^Advt\.?\s+No\.?\s+[\d/-]+\s+for\s+", "", title, flags=re.I)
    return re.sub(r"\s+-\s+Detailed Advertisement$", "", role, flags=re.I).strip() or title


def fact_slide(job: dict, style: str) -> Slide:
    """Keep the same source-backed factual cards for generated and template copy."""
    facts = job_facts(job, style)
    labels = TEXT[style]["label"]
    values = [("qual", ", ".join(facts["who_can_apply"]) or TEXT[style]["missing"]),
              ("salary", facts["salary"]), ("type", facts["type"]),
              ("posts", f"{facts['posts']:,}" if facts["posts"] else None),
              ("last", facts["last_date"])]
    return Slide(headline=shorten(display_title(job["title"]), width=64, placeholder="…"),
                 lines=[f"{labels[key]}: {value}" for key, value in values if value])


def earliest_closing(jobs: list[dict]) -> dict | None:
    return min((j for j in jobs if j.get("last_date")), key=lambda j: j["last_date"], default=None)


def write_with_template(who: str, jobs: list[dict], style: str, is_state: bool) -> ReelCopy:
    t = TEXT[style]
    n = len(jobs)
    first = earliest_closing(jobs)
    lead = ""
    if first:
        name = shorten(display_title(first["title"]), width=80, placeholder="…")
        lead = t["first_date"].format(name=name, last=fmt_date(first["last_date"]))
    elif jobs:
        name = shorten(display_title(jobs[0]["title"]), width=80, placeholder="…")
        lead = t["opening"].format(name=name)
    hashtags = ["sarkarinaukri", "govtjobs", "jobalert", "naukri", "rojgar", "vacancy", "jobsinindia"]
    if is_state:
        tag = who.lower().replace(" ", "")
        hashtags = [f"{tag}jobs", f"{tag}govtjobs"] + hashtags
    return ReelCopy(
        hook=(t["hook_state"] if is_state else t["hook_qual"]).format(who=who, n=n),
        voiceover=t["voice"].format(who=who, n=n, lead=lead),
        caption_intro=t["caption"].format(who=who),
        hashtags=hashtags,
    )


def build_caption(script: ReelScript, jobs: list[dict], style: str) -> str:
    t = TEXT[style]
    limit = 2200
    titles, entries = [], []
    for i, job in enumerate(jobs, 1):
        last = fmt_date(job.get("last_date")) or t["missing"]
        label = "Source" if job.get("source_kind") == "news" else "Official"
        entries.append((f"{i}. ", f"\n   Last date: {last}\n   {label}: {job['url']}"))
        titles.append(job["title"])

    # Reserve every link, date and slide number before allocating space to titles and copy.
    fixed_length = len("\n".join(prefix + details for prefix, details in entries))
    title_budget = limit - fixed_length
    if title_budget < len(entries):
        advice = ("Reduce reel.max_jobs in the channel settings and run make again." if len(entries) > 1
                  else "Use a shorter official notice URL or select a different notice.")
        raise ValueError(f"The notice links and deadlines exceed Instagram's 2,200-character caption limit. {advice}")
    if sum(map(len, titles)) > title_budget:
        width = title_budget // len(entries)
        titles = [shorten(title, width=width, placeholder="…") for title in titles]
    body = "\n".join(prefix + title + details for (prefix, details), title in zip(entries, titles))
    warning = "\n\n⚠️ " + t["warning"]
    if len(body + warning) <= limit:
        body += warning
    intro = script.caption_intro + "\n\n"
    if len(intro + body) <= limit:
        body = intro + body
    tags = " ".join("#" + h.lstrip("#").replace(" ", "") for h in script.hashtags)
    if tags and len(body) + 2 + len(tags) <= limit:
        body += "\n\n" + tags
    return body


def write_script(theme: str, jobs: list[dict], style: str = "hindi", is_state: bool = False,
                 voice_style: str | None = None, allow_ai: bool = True, countdown: bool = True) -> dict:
    """style: language on screen. voice_style: language spoken (default: same as on screen)."""
    voice_style = voice_style or style
    if style not in TEXT or voice_style not in TEXT:
        raise ValueError(f"style and voice_style must be one of {list(TEXT)}")
    who = theme if is_state else TEXT[style]["qual"].get(theme, theme)
    audience = f"people from {theme}" if is_state else f"{who} candidates"
    use_claude = os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("JOBRADAR_USE_CLAUDE") == "1"
    source, script = "template", None
    if allow_ai and use_claude:
        try:
            script, source = write_with_claude(jobs, style, audience, voice_style), "claude"
        except Exception as e:  # never block the pipeline on the LLM
            print(f"  Claude script failed, using template: {e}")
    if script is None:
        script = write_with_template(who, jobs, style, is_state)
        if voice_style != style:  # same reel, spoken in the voice's language
            from .updates import STATE_HI
            spoken_who = (STATE_HI.get(theme, theme) if voice_style == "hindi" else theme) if is_state \
                else TEXT[voice_style]["qual"].get(theme, theme)
            spoken = write_with_template(spoken_who, jobs, voice_style, is_state)
            script.voiceover = spoken.voiceover
    script = ReelScript(**script.model_dump(), slides=[fact_slide(job, style) for job in jobs])
    data = script.model_dump()
    first = earliest_closing(jobs)
    if first:
        data["deadline_label"] = TEXT[style]["deadline_label"]
        data["deadline_spotlight"] = (f"{fmt_date(first['last_date'])}  •  "
                                      f"{shorten(display_title(first['title']), width=52, placeholder='…')}")

    for rank, (slide, job) in enumerate(zip(data["slides"], jobs), 1):
        states = job.get("states") or []
        if len(states) == 1:
            slide["location"] = states[0]
        slide["last_date"] = job.get("last_date")  # for the "X days left" badge; from code, not the model
        slide["rank"] = rank  # jobs arrive best first
        if job.get("vacancies"):
            slide["seats"] = f"{job['vacancies']:,} {TEXT[style]['label']['posts'].upper()}"
        if job.get("salary"):
            slide["sticker"] = job["salary"]
    if countdown and len(data["slides"]) > 1:
        data["slides"] = data["slides"][::-1]  # #n first, best (#1) last
    data["caption"] = build_caption(script, jobs, style)
    data["written_by"] = source
    data["style"] = style
    return data
