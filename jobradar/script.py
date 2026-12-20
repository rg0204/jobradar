"""Step 4 - Write the reel script.

With Claude (ANTHROPIC_API_KEY or `ant auth login`): natural Hindi/Hinglish script.
Without it: a fixed Hindi template, so the pipeline still runs for free.

Either way the model only rewrites facts we pass in. Links and dates in the
caption are added by code, never by the model, so they can't be invented.
"""
import json
import os
from datetime import date

from pydantic import BaseModel, Field

MODEL = "claude-opus-5-5"

QUAL_HI = {"8th": "8वीं पास", "10th": "10वीं पास", "12th": "12वीं पास", "ITI": "ITI",
           "Diploma": "डिप्लोमा", "BCom": "B.Com", "Engineer": "इंजीनियर", "Graduate": "ग्रेजुएट",
           "Any": "सभी"}
TYPE_HI = {"govt": "सरकारी", "psu": "PSU", "contract": "संविदा / कॉन्ट्रैक्ट",
           "apprentice": "अप्रेंटिस", "private": "प्राइवेट"}


class Slide(BaseModel):
    headline: str = Field(description="Organisation or post name, max 6 words")
    lines: list[str] = Field(description="2-4 short lines: who can apply, salary, last date, posts")


class ReelScript(BaseModel):
    hook: str = Field(description="First on-screen line, max 8 words, makes the viewer stop")
    slides: list[Slide] = Field(description="Exactly one slide per job, same order as input")
    voiceover: str = Field(description="Spoken text for the whole reel, 55-75 words")
    caption_intro: str = Field(description="1-2 line Instagram caption opener, no links")
    hashtags: list[str] = Field(description="8-12 hashtags without the # sign")


def job_facts(job: dict) -> dict:
    return {
        "title": job["title"],
        "who_can_apply": [QUAL_HI.get(q, q) for q in job.get("qualifications") or []],
        "states": job.get("states") or [],
        "type": job.get("job_type"),
        "salary": job.get("salary"),
        "last_date": date.fromisoformat(job["last_date"]).strftime("%d/%m/%Y") if job.get("last_date") else None,
        "posts": job.get("vacancies"),
    }


SYSTEM = """You write Instagram reel scripts for a job-alert channel. The viewers are job seekers
in India: 10th/12th pass, ITI, diploma, graduates. Many are on low budgets and read Hindi best.

Rules:
- Use ONLY the facts given. If a fact is null, write "नोटिफिकेशन देखें" for it. Never guess a
  salary, date, fee, age limit or number of posts.
- Write in {language}, in simple everyday words. English job words (Apply, Salary, Last Date,
  Posts) are fine.
- Never promise selection or a guaranteed job. Never ask anyone to pay for a job.
- The voiceover is read aloud in about 25 seconds: 55-75 words. End by asking viewers to follow
  for daily job alerts and to check the official link in the caption."""


def write_with_claude(theme: str, jobs: list[dict], language: str) -> ReelScript:
    import anthropic

    client = anthropic.Anthropic()
    facts = [job_facts(j) for j in jobs]
    prompt = (f"Theme: jobs for {QUAL_HI.get(theme, theme)} candidates.\n"
              f"Jobs (JSON):\n{json.dumps(facts, ensure_ascii=False, indent=1)}")
    response = client.beta.messages.parse(
        model=MODEL,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "low"},  # short, factual rewrite: low effort is enough
        system=SYSTEM.format(language=language),
        messages=[{"role": "user", "content": prompt}],
        output_format=ReelScript,
    )
    if response.stop_reason == "refusal" or response.parsed_output is None:
        raise RuntimeError(f"Claude returned no script (stop_reason={response.stop_reason})")
    script = response.parsed_output
    if len(script.slides) != len(jobs):
        raise RuntimeError("Claude returned a different number of slides than jobs")
    return script


def write_with_template(theme: str, jobs: list[dict]) -> ReelScript:
    who = QUAL_HI.get(theme, theme)
    slides = []
    for j in jobs:
        f = job_facts(j)
        slides.append(Slide(
            headline=j["title"][:60],
            lines=[
                f"योग्यता: {', '.join(f['who_can_apply']) or 'नोटिफिकेशन देखें'}",
                f"सैलरी: {f['salary'] or 'नोटिफिकेशन देखें'}",
                f"लास्ट डेट: {f['last_date'] or 'नोटिफिकेशन देखें'}",
                f"टाइप: {TYPE_HI.get(f['type'], f['type'] or '-')}"
                + (f" | पद: {f['posts']}" if f["posts"] else ""),
            ],
        ))
    names = ", ".join(j["title"].split(" Recruitment")[0][:30] for j in jobs[:3])
    return ReelScript(
        hook=f"{who} के लिए {len(jobs)} नई नौकरियां!",
        slides=slides,
        voiceover=(f"{who} वालों के लिए इस हफ्ते {len(jobs)} नई नौकरियां आई हैं: {names}। "
                   "योग्यता, सैलरी और लास्ट डेट स्क्रीन पर देखें। "
                   "ऑफिशियल लिंक कैप्शन में है। रोज़ नई जॉब अपडेट के लिए फॉलो करें।"),
        caption_intro=f"{who} के लिए नई नौकरियां। लास्ट डेट से पहले अप्लाई करें।",
        hashtags=["sarkarinaukri", "govtjobs", "jobalert", "naukri", f"{theme.lower()}passjobs",
                  "rojgar", "vacancy2027", "jobsinindia", "sarkariresult"],
    )


def build_caption(script: ReelScript, jobs: list[dict]) -> str:
    lines = [script.caption_intro, ""]
    for i, j in enumerate(jobs, 1):
        last = date.fromisoformat(j["last_date"]).strftime("%d/%m/%Y") if j.get("last_date") else "notification देखें"
        label = "Source" if j.get("source_kind") == "news" else "Official"  # news sites are not official
        lines.append(f"{i}. {j['title']}\n   Last date: {last}\n   {label}: {j['url']}")
    lines += ["", "⚠️ हमेशा ऑफिशियल वेबसाइट से जानकारी चेक करें। नौकरी के लिए किसी को पैसे न दें।", "",
              " ".join("#" + h.lstrip("#").replace(" ", "") for h in script.hashtags)]
    return "\n".join(lines)[:2200]  # Instagram caption limit


def write_script(theme: str, jobs: list[dict], language: str = "Hindi (Devanagari script)") -> dict:
    use_claude = os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("JOBRADAR_USE_CLAUDE") == "1"
    source = "template"
    script = None
    if use_claude:
        try:
            script, source = write_with_claude(theme, jobs, language), "claude"
        except Exception as e:  # never block the pipeline on the LLM
            print(f"  Claude script failed, using template: {e}")
    if script is None:
        script = write_with_template(theme, jobs)
    data = script.model_dump()
    data["caption"] = build_caption(script, jobs)
    data["written_by"] = source
    return data
