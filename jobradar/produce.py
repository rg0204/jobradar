"""Step 5 - Turn a script into a 1080x1920 MP4 reel.

Pillow draws one image per slide (hook, one per job, outro); FFmpeg joins them
with the voiceover and optional background music.

Designed for reading on a phone:
  - progress bar at the top, so viewers know how many jobs are left
  - each fact on its own card: small label, big value
  - a coloured "X din baaki" badge from the real last date (red when 5 days or less)
  - key content kept out of the areas Instagram covers (top bar, caption, buttons)

Colours, badge text and the optional arch frame come from the channel's `design` settings.
"""
import re
import subprocess
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import ROOT, tts

W, H = 1080, 1920
TOP, BOTTOM = 300, 1520          # content area; Instagram covers above and below
ARCH_TOP, ARCH_RISE = 300, 150   # arch peak y, and how far it drops to its springing line
MARGIN = 90
FONT = ROOT / "assets" / "fonts" / "NotoSansDevanagari.ttf"

DEFAULT_DESIGN = {
    "bg_top": "#0B1F3A", "bg_bottom": "#12355B", "accent": "#FFC93C", "urgent": "#FF5A5F",
    "ok": "#3DDC97", "text": "#FFFFFF", "muted": "#C9D6E8", "card": "#FFFFFF1A",
    "channel": "@your_channel", "badge": "JOB ALERT", "arch": False,
}

UI = {
    "hindi": {"sub": "पूरी जानकारी अगली स्लाइड में", "before_apply": "आवेदन से पहले",
              "check_job": "अपनी योग्यता और ज़रूरी दस्तावेज़ जाँचें।",
              "exam_notice": "परीक्षा का नोटिस", "check_exam": "परीक्षा का नाम, वर्ष और तारीख मिलाएँ।",
              "link": "नोटिस का लिंक कैप्शन में है",
              "days": "सिर्फ {n} दिन बाकी", "today": "आज आखिरी दिन!",
              "tomorrow": "कल आखिरी दिन!"},
    "hinglish": {"sub": "Poori details agle slides mein", "before_apply": "Apply karne se pehle",
                 "check_job": "Apni qualification aur documents check karo.",
                 "exam_notice": "Exam notice", "check_exam": "Exam ka naam, saal aur date mila lo.",
                 "link": "Notice ka link caption mein hai",
                 "days": "Sirf {n} din baaki",
                 "today": "Aaj last day!", "tomorrow": "Kal last day!"},
}


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONT), size, layout_engine=ImageFont.Layout.RAQM)
    try:
        f.set_variation_by_name("Bold" if bold else "Regular")
    except (OSError, ValueError):
        pass  # static font file: weight is fixed
    return f


def rgba(hex_color: str) -> tuple:
    h = hex_color.lstrip("#")
    vals = [int(h[i:i + 2], 16) for i in range(0, len(h), 2)]
    return tuple(vals) if len(vals) == 4 else (*vals, 255)


def wrap(draw: ImageDraw.ImageDraw, text: str, fnt, max_width: int) -> list[str]:
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if draw.textlength(trial, font=fnt) <= max_width:
            line = trial
        else:
            if line:
                lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def days_left_text(last_date: str | None, style: str, today: date | None = None) -> tuple[str, bool] | None:
    """('Sirf 9 din baaki', urgent?) from the real last date; None if unknown or passed."""
    if not last_date:
        return None
    left = (date.fromisoformat(last_date) - (today or date.today())).days
    ui = UI[style]
    if left < 0:
        return None
    if left == 0:
        return ui["today"], True
    if left == 1:
        return ui["tomorrow"], True
    return ui["days"].format(n=left), left <= 5


class Canvas:
    """One slide: background, badge, progress bar, arch frame and handle."""

    def __init__(self, design: dict, step: int, steps: int):
        self.d = design
        t, b = rgba(design["bg_top"]), rgba(design["bg_bottom"])
        self.img = Image.new("RGBA", (W, H))
        draw = ImageDraw.Draw(self.img)
        for y in range(H):
            k = y / H
            draw.line([(0, y), (W, y)], fill=tuple(int(t[i] + (b[i] - t[i]) * k) for i in range(3)))
        self.overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.draw = ImageDraw.Draw(self.overlay)
        self._chrome(step, steps)

    def _chrome(self, step: int, steps: int):
        d, draw = self.d, self.draw
        # badge
        f = font(40, True)
        tw = draw.textlength(d["badge"], font=f)
        draw.rounded_rectangle([W / 2 - tw / 2 - 36, 170, W / 2 + tw / 2 + 36, 236], radius=33, fill=rgba(d["accent"]))
        draw.text((W / 2, 203), d["badge"], font=f, fill=rgba(d["bg_top"]), anchor="mm")
        # progress segments, like stories
        gap = 10
        seg = (W - 2 * MARGIN - gap * (steps - 1)) / steps
        for i in range(steps):
            x0 = MARGIN + i * (seg + gap)
            fill = rgba(d["accent"]) if i <= step else rgba(d["muted"])[:3] + (90,)
            draw.rounded_rectangle([x0, 262, x0 + seg, 270], radius=4, fill=fill)
        # arch frame (jharokha style), optional: a flat arch so text below its springing line stays clear
        if d.get("arch"):
            line = rgba(d["accent"])[:3] + (150,)
            draw.arc([60, ARCH_TOP, W - 60, ARCH_TOP + 2 * ARCH_RISE], 180, 360, fill=line, width=5)
            for x in (60, W - 60):
                draw.line([(x, ARCH_TOP + ARCH_RISE), (x, BOTTOM + 40)], fill=line, width=5)
        draw.text((W / 2, BOTTOM - 10), d["channel"], font=font(42, True), fill=rgba(d["accent"]), anchor="mm")

    def text_block(self, lines: list[str], fnt, y: int, fill, max_width: int = W - 2 * MARGIN - 40,
                   gap: int = 14) -> int:
        for raw in lines:
            for line in wrap(self.draw, raw, fnt, max_width):
                self.draw.text((W / 2, y), line, font=fnt, fill=fill, anchor="ma")
                y += int(fnt.size * 1.3) + gap
        return y

    def pill(self, text: str, y: int, fill, text_fill, size: int = 48, outline=None) -> int:
        f = font(size, True)
        tw = self.draw.textlength(text, font=f)
        h = int(size * 1.7)
        self.draw.rounded_rectangle([W / 2 - tw / 2 - 40, y, W / 2 + tw / 2 + 40, y + h], radius=h // 2,
                                    fill=fill, outline=outline, width=4 if outline else 0)
        self.draw.text((W / 2, y + h / 2), text, font=f, fill=text_fill, anchor="mm")
        return y + h

    def card(self, label: str, value: str, y: int, x0: int = MARGIN, x1: int = W - MARGIN) -> int:
        """Rounded card: small label on top, big value below. Returns the bottom y."""
        d, draw = self.d, self.draw
        fl, fv = font(30), font(48, True)
        values = wrap(draw, value, fv, x1 - x0 - 70)
        if len(values) > 2:  # at most 2 lines; show that it was cut
            values = values[:2]
            values[1] = values[1].rstrip(" ,.:;-") + "…"
        h = 22 + 42 + len(values) * 62 + 14
        draw.rounded_rectangle([x0, y, x1, y + h], radius=26, fill=rgba(d["card"]))
        draw.text((x0 + 34, y + 20), label.upper(), font=fl, fill=rgba(d["muted"]))
        vy = y + 62
        for v in values:
            draw.text((x0 + 34, vy), v, font=fv, fill=rgba(d["text"]))
            vy += 62
        return y + h

    def image(self) -> Image.Image:
        return Image.alpha_composite(self.img, self.overlay).convert("RGB")


def _centered(build, design: dict, step: int, steps: int) -> Image.Image:
    """Draw once on a scratch canvas to measure height, then again centred in the content area."""
    scratch = Canvas(design, step, steps)
    height = build(scratch, 0)
    c = Canvas(design, step, steps)
    top = ARCH_TOP + ARCH_RISE + 20 if design.get("arch") else TOP + 40
    build(c, max(top, top + (BOTTOM - 60 - top - height) // 2))
    return c.image()


def hook_slide(script: dict, design: dict, steps: int) -> Image.Image:
    ui = UI[script.get("style", "hindi")]

    def build(c: Canvas, y: int) -> int:
        y0 = y
        spotlight = script.get("deadline_spotlight")
        y = c.text_block([script["hook"]], font(76 if spotlight else 100, True), y, rgba(design["text"]))
        if spotlight:
            y = c.card(script["deadline_label"], spotlight, y + 30)
        else:
            y = c.pill(ui["sub"], y + 50, rgba(design["accent"])[:3] + (40,), rgba(design["accent"]), size=42)
        return y - y0

    return _centered(build, design, 0, steps)


DATE_LABEL = re.compile(r"last|date|deadline|लास्ट|तिथि|तारीख", re.I)


def headline_font(c: "Canvas", text: str) -> ImageFont.FreeTypeFont:
    """Biggest size (66 down to 48) that fits the headline in 2 lines."""
    for size in (66, 60, 54, 48):
        f = font(size, True)
        if len(wrap(c.draw, text, f, W - 2 * MARGIN - 60)) <= 2:
            return f
    return font(48, True)


def job_slide(slide: dict, index: int, design: dict, steps: int, style: str) -> Image.Image:
    rows = [(l.partition(":")[0].strip(), l.partition(":")[2].strip()) for l in slide["lines"]]
    badge = days_left_text(slide.get("last_date"), style)
    if badge:  # the date goes in the badge, so drop its card
        rows = [r for r in rows if not DATE_LABEL.search(r[0])]

    def build(c: Canvas, y: int) -> int:
        y0 = y
        kicker = f"#{index}  •  {slide['location']}" if slide.get("location") else f"#{index}"
        c.draw.text((W / 2, y), kicker, font=font(40, True), fill=rgba(design["muted"]), anchor="ma")
        y = c.text_block([slide["headline"]], headline_font(c, slide["headline"]), y + 58, rgba(design["accent"]),
                         max_width=W - 2 * MARGIN - 60)
        if badge:
            text, urgent = badge
            date_txt = date.fromisoformat(slide["last_date"]).strftime("%d/%m")
            y = c.pill(f"{date_txt}  •  {text}", y + 6, rgba(design["urgent"] if urgent else design["ok"]),
                       rgba("#FFFFFF") if urgent else rgba(design["bg_top"]), size=42) + 24
        elif slide.get("pill"):  # exam updates: the update's type, e.g. "Result / Cut-off"
            y = c.pill(slide["pill"], y + 6, rgba(design["ok"]), rgba(design["bg_top"]), size=42) + 24
        y += 10
        full, pair = (rows[:-2], rows[-2:]) if len(rows) >= 4 else (rows, [])
        for label, value in full:
            y = (c.card(label, value, y) if value else c.text_block([label], font(48), y, rgba(design["text"]))) + 16
        if pair:
            mid = W // 2
            y = max(c.card(*pair[0], y, MARGIN, mid - 8), c.card(*pair[1], y, mid + 8, W - MARGIN)) + 16
        return y - y0

    return _centered(build, design, index, steps)


def outro_slide(script: dict, design: dict, steps: int) -> Image.Image:
    ui = UI[script.get("style", "hindi")]

    def build(c: Canvas, y: int) -> int:
        y0 = y
        is_update = script.get("kind") == "updates"
        label = ui["exam_notice" if is_update else "before_apply"]
        y = c.pill(label, y, rgba(design["accent"]), rgba(design["bg_top"]), size=48)
        action = ui["check_exam" if is_update else "check_job"]
        y = c.text_block([action], font(72, True), y + 34, rgba(design["text"]))
        y = c.text_block([ui["link"]], font(48), y + 32, rgba(design["accent"]))
        return y - y0

    return _centered(build, design, steps - 1, steps)


def audio_seconds(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def slide_durations(n_jobs: int, total: float | None, script: dict | None = None) -> list[float]:
    """Reserve reading time for each slide and distribute any extra narration time."""
    durations = [2.5] + [4.5] * n_jobs + [3.0]
    if script:
        hook = f"{script['hook']} {script.get('deadline_label', '')} {script.get('deadline_spotlight', '')}"
        texts = [hook, *(" ".join([s["headline"], *s["lines"], s.get("pill", ""), s.get("location", "")])
                         for s in script["slides"])]
        for i, text in enumerate(texts):
            durations[i] = max(durations[i], min(10.0, 0.8 + len(text.split()) / 3.0))
    reading_time = sum(durations)
    if total and total > reading_time:
        return [d * total / reading_time for d in durations]
    return durations


def render_slides(script: dict, design: dict | None = None) -> list[Image.Image]:
    design = {**DEFAULT_DESIGN, **(design or {})}
    style = script.get("style", "hindi")
    slides = script["slides"]
    steps = len(slides) + 2
    images = [hook_slide(script, design, steps)]
    images += [job_slide(s, i, design, steps, style) for i, s in enumerate(slides, 1)]
    images.append(outro_slide(script, design, steps))
    return images


def render_reel(script: dict, out_dir: Path, design: dict | None = None,
                voice: str = "hi-IN-Neural2-A", music: str | None = None,
                voice_provider: str = "google", voice_rate=None) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    images = render_slides(script, design)

    voice_path = None
    try:
        voice_path = tts.synthesize(script["voiceover"], out_dir / "voice.mp3", voice=voice,
                                    rate=voice_rate, provider=voice_provider)
    except Exception as e:
        print(f"  voiceover skipped: {e}")
    total = audio_seconds(voice_path) + 0.6 if voice_path else None
    durations = slide_durations(len(script["slides"]), total, script)

    lines = []
    for i, (img, sec) in enumerate(zip(images, durations)):
        png = out_dir / f"slide_{i:02d}.png"
        img.save(png)
        lines += [f"file '{png.name}'", f"duration {sec:.2f}"]
    lines.append(f"file '{png.name}'")  # concat demuxer needs the last file twice
    (out_dir / "slides.txt").write_text("\n".join(lines) + "\n")

    video = out_dir / "reel.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "slides.txt"]
    audio_inputs = []
    if voice_path:
        audio_inputs.append(str(voice_path.resolve()))
    if music and Path(music).exists():
        audio_inputs.append(str(Path(music).resolve()))
    for a in audio_inputs:
        cmd += ["-i", a]

    vf = "fps=30,format=yuv420p"
    if not audio_inputs:
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
        cmd += ["-map", "0:v", "-map", "1:a", "-vf", vf]
    elif len(audio_inputs) == 1:  # voice only, or music only (quieter)
        cmd += ["-map", "0:v", "-map", "1:a", "-vf", vf, "-af", "apad" if voice_path else "volume=0.6,apad"]
    else:  # voice + quiet music underneath
        cmd += ["-filter_complex",
                f"[0:v]{vf}[v];[2:a]volume=0.12[m];[1:a][m]amix=inputs=2:duration=first,apad[a]",
                "-map", "[v]", "-map", "[a]"]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "128k",
            "-ar", "44100", "-shortest",  # video length decides; audio is padded
            "-movflags", "+faststart", video.name]
    subprocess.run(cmd, cwd=out_dir, check=True)
    return video
