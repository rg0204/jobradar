# JobRadar

Finds jobs for 10th/12th pass, ITI, diploma and graduate candidates, and turns them into
Hindi Instagram reels.

```
1 collect -> 2 tag -> 3 rank -> 4 script -> 5 video -> (you check) -> 6 publish
```

| Step | What it does | File | Needs |
|---|---|---|---|
| 1 Collect | Reads job pages and RSS feeds in `config/sources.yaml`. Follows robots.txt and waits between requests | `collect.py` | nothing |
| 2 Tag | Finds qualification, state, salary, last date, type (govt / PSU / contract / apprentice / private), number of posts | `tag.py` | nothing |
| 3 Rank | Scores jobs by audience match, deadline, freshness, size and trending keywords, then picks a theme (e.g. "12th pass") | `rank.py` | nothing |
| 4 Script | Writes the hook, slides, voiceover and caption | `script.py` | optional: Claude API |
| 5 Video | 1080x1920 MP4 with Hindi text, voiceover and music | `produce.py`, `tts.py` | FFmpeg; optional: Google TTS key |
| 6 Publish | Posts approved reels with the Instagram Graph API | `publish.py` | Instagram Business account + token |

Every step works without paid keys: without Claude it uses a fixed Hindi template, and without
TTS the reel has text, plus background music if you configure a track.

## Setup

```bash
cd jobradar                        # Python 3.10+
pip install -r requirements.txt     # also install ffmpeg: apt install ffmpeg / brew install ffmpeg
cp .env.example .env                # fill in only the keys you have
```

On macOS, install FriBidi (`brew install fribidi`) for Hindi text shaping with Pillow.

## Daily use

```bash
python -m jobradar run              # collect, tag, rank, make one draft reel in out/
python -m jobradar list             # see drafts
python -m jobradar approve 3        # after watching out/reel_0003_*/reel.mp4 and caption.txt
python -m jobradar publish          # post all approved reels
```

To try it without the internet: `python -m jobradar import tests/fixtures/sample_jobs.csv`,
then `tag`, `rank` and `make`. Those jobs are fake (marked SAMPLE): never publish them.

To run it every morning, use cron (Linux/Mac) or Task Scheduler (Windows):

```
30 7 * * * cd /path/to/jobradar && python -m jobradar run >> data/run.log 2>&1
```

## Choose a topic for a reel

Run these before making a draft when you want to see what the channel could cover:

```bash
python -m jobradar collect --channel rajasthan
python -m jobradar tag --channel rajasthan
python -m jobradar trends --channel rajasthan
```

Each idea lists its evidence and matching open notices. Google Trends shows search activity across India. YouTube autocomplete suggests search wording. The local watchlist and qualifications offer ideas even on quiet days. Use `trends --offline --channel rajasthan` to skip network lookups. A matching topic adds a small ranking boost. An unused notice with an application deadline is still required for a job reel.

For example, if the report lists `railway`, run `python -m jobradar make --topic railway --channel rajasthan`. Use a quoted qualification topic such as `--topic "12th openings"` for a reel about eligibility.

The opening frame highlights the nearest closing date in the shortlist. Each job card shows the role and available facts from the notice, with extra reading time for denser cards. Captions keep the source links and dates. A failed render leaves the notices available to retry.

## Channels (one config per Instagram account)

Each channel is a file in `config/channels/` that overrides `config/settings.yaml`.
`rajasthan.yaml` is the first one: Rajasthan jobs first, then All-India ones, in Hinglish,
with a maroon/saffron look and an arch frame.

```bash
python -m jobradar run --channel rajasthan
```

To add a channel (another state, or a different language), copy `rajasthan.yaml` and change:
- `reel.state`: the state whose jobs come first, or remove it to group jobs by qualification
- `reel.style`: `hindi` (Devanagari) or `hinglish` (Roman letters)
- `design`: handle, badge text, colours, `arch`

Each reel shows a "X din baaki" badge worked out from the real last date. It turns red at
5 days or less. The count is from the day the reel is made, so post it the same day.

## How reels look

- Each update or job slide gets its own background colour (for example green for a cut-off,
  blue for an exam schedule, indigo for document verification). Turn off with `design.themes: false`.
- Slides zoom in slowly and slide into each other. Still slides: `design.animate: false`.
- When a notice links an official PDF, the top of its first page appears on the slide as a paper
  card that rises into view, so viewers see the real document. Turn off with
  `design.notice_pictures: false`. The picture is downloaded when the reel is made.
- **Countdown:** items run from #n down to #1, so the biggest comes last; the hook teases it
  ("Wait for #1: Cut-off jaari!") and the voice counts down. Turn off per call with `countdown=False`.
- **Builds up:** on each slide the card lines and a sticker (salary, NEW!) appear one after another.
- **Sound:** long pauses in the voice are shortened, soft music plays underneath (`reel.music: builtin`,
  or a path to your own royalty-free track), and the mix is set to -14 LUFS, Instagram's level.
- **Ending:** SAVE • SHARE, "COMMENT karo: aapki qualification?" and a FOLLOW button, also in the voice.
- Exam updates name exactly what the notice announces ("Cut-off jaari", "DV last chance"), the hook
  leads with the top update, and the last slide shows a FOLLOW button with the channel handle.

## Exam-updates reels

When no new job is open, the audience still needs exam news: results, cut-offs, exam dates,
answer keys, interviews and document checks. This reads the official RSSB and RPSC news lists,
keeps the last 7 days, and picks the most useful 4 (exams in `updates.boost` first, one per
exam and type).

```bash
python -m jobradar updates --channel rajasthan
```

Titles, dates and PDF links come straight from the official lists. Lists of individual
candidates (e.g. "Disqualified Candidates") are skipped.

## Why there is a manual check before publishing

One wrong last date or a fake notice can lose the channel's trust. So:
- the model only rewrites facts the tagger found; if a fact is missing it writes "नोटिफिकेशन देखें"
- links and dates in the caption come from code, not from the model
- nothing is posted until you run `approve`

## Keys and accounts

- **Claude (step 4):** run `ant auth login`, or set `ANTHROPIC_API_KEY`. Uses `claude-opus-5-5` at low
  effort, with automatic fallback if a request is declined. Roughly a few cents a day at 1-3 reels.
- **Voiceover (step 5):** three choices, set per channel with `reel.voice_provider`:
  - `maya` (the Rajasthan channel): Maya 2 Native, a local Indian voice model. Free, no key, works
    offline on an Apple-silicon Mac with mlx-audio installed (default `~/AI/voice-env`; change with
    `MAYA_PYTHON`). The channel uses **Charvi**, a young, upbeat female voice; others are Ahana,
    Jahnavi, Vaidehi and Malini. Compare them with
    `python -m jobradar voices Charvi,Ahana,Jahnavi --channel rajasthan`.
  - `sarvam`: Sarvam AI Bulbul, natural Indian voices that handle Hindi–English
    mixed speech. Create a key at Sarvam's dashboard and set `SARVAM_API_KEY` in `.env`. The channel
    uses `ritu_hi_reels` (female, Hindi, reels style). Compare others with
    `python -m jobradar voices ritu_hi_reels,simran_enhi_companion,ishita_hi_social --channel rajasthan`
    (samples go to `out/voice_samples/`).
  - `macos`: the Mac's built-in voices, free, no key. The Rajasthan channel uses **Lekha**, a female
    Hindi voice. She reads Hindi script best, so that channel sets `voice_style: hindi`: slides stay
    in Hinglish and the spoken text is in Hindi.
  - `google`: Google Cloud Text-to-Speech, more natural. Enable the API in a Google Cloud project,
    create an API key, set `GOOGLE_TTS_API_KEY`. The free tier covers far more than a few reels a day.
- **Instagram (step 6):**
  1. Switch the Instagram account to Business or Creator and link it to a Facebook Page.
  2. Create an app at developers.facebook.com and add the Instagram Graph API.
  3. Get a long-lived token with `instagram_basic` and `instagram_content_publish`.
  4. Set `IG_USER_ID` (the Instagram business account id) and `IG_ACCESS_TOKEN`.
  5. Set `IG_GRAPH_VERSION` to the current Graph API version.

## Tuning

- **Audience:** `config/settings.yaml` -> `audience` (qualifications, states, job types).
- **Sources:** `config/sources.yaml`. RSSB and RPSC recruitment sources are enabled. Check how many listings were read, passed the filters, and returned readable details. A source may have zero eligible openings even when collection succeeds. Unused detail pages are rechecked after seven days by default (override with `detail_refresh_days` per source), sooner if their listing changes. Missing downloads are retried. Run `tag` and `rank` to update unused jobs after collection. JavaScript-heavy sites
  (e.g. the NCS portal) need a browser-based scraper; add one only if a source is worth it.
  Don't scrape private job portals (Naukri, Indeed) — their terms forbid it.
- **Trends:** add words to `config/trends.txt`. Set `trends.use_autocomplete` and `trends.use_google_trends` in the channel or base settings to choose online inputs. The report warns when a source is unavailable.
- **Look:** `config/settings.yaml` -> `design` (colours, channel handle), `reel.music` (royalty-free MP3).
- **Other languages:** set `reel.language`. The included font covers Hindi, Marathi and English.
  For Tamil, Bengali and other scripts, add the matching Noto font in `produce.py`.

Instagram captions don't make links clickable. Put a "link in bio" page or a Telegram/WhatsApp
channel in your bio and point people there.

## Repository skills

- [JobRadar editor](.agents/skills/jobradar-editor/SKILL.md) guides topic selection, checks against board notices, source troubleshooting and Hindi/Hinglish draft review. The workflow draws on the distinction between finding trending searches and monitoring known keywords in [Google Trends Skills](https://github.com/WaytoAIC/google-trends-skills/tree/e56550b17a7f1b1ea8b76da479856d91cc5c6e72).
- [FFmpeg usage](.agents/skills/ffmpeg-usage/SKILL.md) provides export, audio and frame-inspection recipes. The Markdown skill and MIT license are vendored from [muhammaddadu/ffmpeg-skill at f6482b6](https://github.com/muhammaddadu/ffmpeg-skill/tree/f6482b65e7cc4f25d4b368e24f419eec945744ca).

These skills are available to agents working in this checkout. The Python pipeline runs independently of them.

## Tests

```bash
python -m pytest -q tests
```

Font: Noto Sans Devanagari, SIL Open Font License (`assets/fonts/OFL.txt`).
