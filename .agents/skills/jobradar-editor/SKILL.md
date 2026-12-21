---
name: jobradar-editor
description: Plan a JobRadar reel from collected recruitment notices or exam news, investigate source coverage, and review a Hindi or Hinglish draft against the official notice.
---

# JobRadar editorial workflow

Start with the channel and the audience's question. For a Rajasthan job reel, run the following from the repository root against the same database:

```sh
python -m jobradar collect --channel rajasthan
python -m jobradar tag --channel rajasthan
python -m jobradar trends --channel rajasthan
```

Use the report to choose a topic with an open, unused notice. Record the source of interest separately from the source of facts. A YouTube completion suggests wording. An India-wide Trending Now entry shows search activity across India. Neither proves an opening, a Rajasthan-specific audience, or demand on Instagram. Use `--offline` to plan from local evidence.

**Choose a format.** For new openings, lead with who can apply and the closest verified deadline. For an exam result, answer key, or schedule change, use the separate `updates --channel rajasthan` workflow and say exactly what the board announced. A notice about an objection window is different from a final answer key. If nothing qualifies, report what was checked and which facts are missing.

**Trace the notice.** Open the official link. Match the exam name, year, board and application closing date. Distinguish the closing date from exam, fee and correction dates. For an amended advertisement, check which details it supersedes. When collection looks empty, compare the source report to the live list and inspect a list entry plus its linked page or PDF. Capture a minimal fixture before changing a selector.

**Review the draft.** For a topic from the report, run `make --channel rajasthan --topic "12th openings"` with the selected topic and channel. For the default shortlist, run `rank` followed by `make` with the same channel. Open the MP4 and caption together. Check on a phone-sized view that the qualification, last date, and board are legible and the narration matches the card. Use the bundled ffmpeg-usage skill for export or frame inspection. The default deliverable is a draft for the channel owner to review.

Background on trend discovery and monitoring known terms: [Google Trends Skills](https://github.com/WaytoAIC/google-trends-skills/tree/e56550b17a7f1b1ea8b76da479856d91cc5c6e72).
