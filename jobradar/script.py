"""Step 4 - Write the reel script.

With Claude (ANTHROPIC_API_KEY or `ant auth login`): natural script in the channel's style.
Without it: a fixed template, so the pipeline still runs for free.

Either way the model only rewrites facts we pass in. Links, dates and the
"days left" countdown are added by code, never by the model, so they can't be invented.

Styles:
  hindi    - Hindi in Devanagari script
  hinglish - Hindi + English mixed, written in English (Roman) letters
"""
import json
import os
from datetime import date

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
                 "Any": "सभी"},
        "type": {"govt": "सरकारी", "psu": "PSU", "contract": "संविदा", "apprentice": "अप्रेंटिस",
                 "private": "प्राइवेट"},
        "label": {"qual": "योग्यता", "salary": "सैलरी", "last": "लास्ट डेट", "type": "टाइप", "posts": "पद"},
        "missing": "नोटिफिकेशन देखें",
        "hook_qual": "{who} के लिए {n} नई नौकरियां!",
        "hook_state": "{who} वालों के लिए {n} नई नौकरियां!",
        "voice": "{who} के लिए {n} नई नौकरियां आई हैं: {names}। योग्यता, सैलरी और लास्ट डेट स्क्रीन पर देखें। "
                 "ऑफिशियल लिंक कैप्शन में है। रोज़ जॉब अपडेट के लिए फॉलो करें।",
        "caption": "{who} के लिए नई नौकरियां। लास्ट डेट से पहले अप्लाई करें।",
        "warning": "हमेशा ऑफिशियल वेबसाइट से जानकारी चेक करें। नौकरी के लिए किसी को पैसे न दें।",
    },
    "hinglish": {
        "qual": {"8th": "8th pass", "10th": "10th pass", "12th": "12th pass", "ITI": "ITI",
                 "Diploma": "Diploma", "BCom": "B.Com", "Engineer": "Engineer", "Graduate": "Graduate",
                 "Any": "Sabhi"},
        "type": {"govt": "Sarkari", "psu": "PSU", "contract": "Contract", "apprentice": "Apprentice",
                 "private": "Private"},
        "label": {"qual": "Kaun apply kare", "salary": "Salary", "last": "Last date", "type": "Type",
                  "posts": "Posts"},
        "missing": "Notification dekho",
        "hook_qual": "{who} walon ke liye {n} nayi naukriyan!",
        "hook_state": "{who} walon ke liye {n} nayi naukriyan!",
        "voice": "{who} walon, dhyan do! {n} nayi naukriyan aayi hain: {names}. Kaun apply kar sakta hai, salary "
                 "aur last date screen pe dekho. Official link caption mein hai. Daily job updates ke liye follow karo "
                 "aur apne doston ko share karo.",
        "caption": "{who} walon ke liye nayi naukriyan. Last date se pehle apply karo!",
        "warning": "Hamesha official website se check karo. Naukri ke liye kisi ko paise mat do.",
    },
}


class Slide(BaseModel):
    headline: str = Field(description="Organisation and post name, max 6 words")
    lines: list[str] = Field(description="2-4 short lines, each 'Label: value', e.g. 'Salary: Rs 25,000'")


class ReelScript(BaseModel):
    hook: str = Field(description="First on-screen line, max 8 words, makes the viewer stop scrolling")
    slides: list[Slide] = Field(description="Exactly one slide per job, same order as input")
    voiceover: str = Field(description="Spoken text for the whole reel, 55-75 words")
    caption_intro: str = Field(description="1-2 line Instagram caption opener, no links")
    hashtags: list[str] = Field(description="8-12 hashtags without the # sign")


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
- Slide lines use the form "Label: value" with these labels: {labels}.
- Never promise selection or a guaranteed job. Never ask anyone to pay for a job.
- The voiceover is read aloud in about 25 seconds: 55-75 words, written in {voice_language}.
  End by asking viewers to follow for daily job alerts, share with friends, and check the
  official link in the caption."""


def write_with_claude(jobs: list[dict], style: str, audience: str, voice_style: str) -> ReelScript:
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
                             labels=", ".join(t["label"].values()), voice_language=LANGUAGE[voice_style]),
        messages=[{"role": "user", "content": prompt}],
        output_format=ReelScript,
    )
    if response.stop_reason == "refusal" or response.parsed_output is None:
        raise RuntimeError(f"Claude returned no script (stop_reason={response.stop_reason})")
    script = response.parsed_output
    if len(script.slides) != len(jobs):
        raise RuntimeError("Claude returned a different number of slides than jobs")
    return script


def short_name(title: str) -> str:
    for cut in (" Recruitment", " Bharti", " Vacancy", " 20"):
        title = title.split(cut)[0]
    return title.replace("SAMPLE ", "")[:30]


def write_with_template(who: str, jobs: list[dict], style: str, is_state: bool) -> ReelScript:
    t = TEXT[style]
    lab, miss = t["label"], t["missing"]
    slides = []
    for j in jobs:
        f = job_facts(j, style)
        lines = [f"{lab['qual']}: {', '.join(f['who_can_apply']) or miss}",
                 f"{lab['salary']}: {f['salary'] or miss}",
                 f"{lab['last']}: {f['last_date'] or miss}",
                 f"{lab['type']}: {f['type'] or '-'}"]
        if f["posts"]:
            lines.append(f"{lab['posts']}: {f['posts']:,}")
        slides.append(Slide(headline=j["title"][:60], lines=lines))
    n = len(jobs)
    names = ", ".join(short_name(j["title"]) for j in jobs[:3])
    hashtags = ["sarkarinaukri", "govtjobs", "jobalert", "naukri", "rojgar", "vacancy", "jobsinindia"]
    if is_state:
        tag = who.lower().replace(" ", "")
        hashtags = [f"{tag}jobs", f"{tag}govtjobs"] + hashtags
    return ReelScript(
        hook=(t["hook_state"] if is_state else t["hook_qual"]).format(who=who, n=n),
        slides=slides,
        voiceover=t["voice"].format(who=who, n=n, names=names),
        caption_intro=t["caption"].format(who=who),
        hashtags=hashtags,
    )


def build_caption(script: ReelScript, jobs: list[dict], style: str) -> str:
    t = TEXT[style]
    lines = [script.caption_intro, ""]
    for i, j in enumerate(jobs, 1):
        last = fmt_date(j.get("last_date")) or t["missing"]
        label = "Source" if j.get("source_kind") == "news" else "Official"  # news sites are not official
        lines.append(f"{i}. {j['title']}\n   Last date: {last}\n   {label}: {j['url']}")
    lines += ["", "⚠️ " + t["warning"], "",
              " ".join("#" + h.lstrip("#").replace(" ", "") for h in script.hashtags)]
    return "\n".join(lines)[:2200]  # Instagram caption limit


def write_script(theme: str, jobs: list[dict], style: str = "hindi", is_state: bool = False,
                 voice_style: str | None = None) -> dict:
    """style: language on screen. voice_style: language spoken (default: same as on screen)."""
    voice_style = voice_style or style
    if style not in TEXT or voice_style not in TEXT:
        raise ValueError(f"style and voice_style must be one of {list(TEXT)}")
    who = theme if is_state else TEXT[style]["qual"].get(theme, theme)
    audience = f"people from {theme}" if is_state else f"{who} candidates"
    use_claude = os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("JOBRADAR_USE_CLAUDE") == "1"
    source, script = "template", None
    if use_claude:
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
    data = script.model_dump()
    for slide, job in zip(data["slides"], jobs):
        slide["last_date"] = job.get("last_date")  # for the "X days left" badge; from code, not the model
    data["caption"] = build_caption(script, jobs, style)
    data["written_by"] = source
    data["style"] = style
    return data
