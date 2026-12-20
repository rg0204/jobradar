"""Step 5 - Turn a script into a 1080x1920 MP4 reel.

Pillow draws one image per slide (hook, one per job, outro); FFmpeg joins them
with the voiceover and optional background music. Fonts: Noto Sans Devanagari
(Hindi + English). Change colours and sizes in config/settings.yaml -> design.
"""
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import ROOT, tts

W, H = 1080, 1920
FONT = ROOT / "assets" / "fonts" / "NotoSansDevanagari.ttf"
DEFAULT_DESIGN = {
    "bg_top": "#0B1F3A", "bg_bottom": "#12355B", "accent": "#FFC93C",
    "text": "#FFFFFF", "muted": "#C9D6E8", "channel": "@your_channel",
}


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONT), size, layout_engine=ImageFont.Layout.RAQM)
    try:
        f.set_variation_by_name("Bold" if bold else "Regular")
    except (OSError, ValueError):
        pass  # static font file: weight is fixed
    return f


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


def _background(design: dict) -> Image.Image:
    top, bottom = Image.new("RGB", (1, 1), design["bg_top"]), Image.new("RGB", (1, 1), design["bg_bottom"])
    t, b = top.getpixel((0, 0)), bottom.getpixel((0, 0))
    img = Image.new("RGB", (W, H))
    draw = ImageDraw.Draw(img)
    for y in range(H):
        k = y / H
        draw.line([(0, y), (W, y)], fill=tuple(int(t[i] + (b[i] - t[i]) * k) for i in range(3)))
    return img


def _frame(design: dict) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = _background(design)
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, W, 150], fill=design["accent"])
    draw.text((W // 2, 75), "JOB ALERT  •  नौकरी अपडेट", font=font(52, True), fill=design["bg_top"], anchor="mm")
    draw.text((W // 2, H - 110), design["channel"], font=font(46, True), fill=design["accent"], anchor="mm")
    return img, draw


def _block(draw, lines: list[str], fnt, y: int, fill, max_width: int = W - 160, gap: int = 18) -> int:
    for raw in lines:
        for line in wrap(draw, raw, fnt, max_width):
            draw.text((W // 2, y), line, font=fnt, fill=fill, anchor="ma")
            y += int(fnt.size * 1.35) + gap
    return y


def hook_slide(script: dict, design: dict) -> Image.Image:
    img, draw = _frame(design)
    y = _block(draw, [script["hook"]], font(96, True), 640, design["text"])
    _block(draw, ["पूरी जानकारी अगली स्लाइड में"], font(50), y + 60, design["muted"])
    return img


def _job_content(draw, slide: dict, index: int, total: int, design: dict, y: int) -> int:
    draw.text((W // 2, y), f"{index} / {total}", font=font(44, True), fill=design["muted"], anchor="ma")
    y = _block(draw, [slide["headline"]], font(74, True), y + 110, design["accent"])
    draw.rounded_rectangle([70, y + 30, W - 70, y + 34], radius=2, fill=design["muted"])
    y += 90
    for line in slide["lines"]:
        y = _block(draw, [line], font(56), y, design["text"], max_width=W - 180) + 20
    return y


def job_slide(slide: dict, index: int, total: int, design: dict) -> Image.Image:
    # measure on a scratch image first, then draw centred (Instagram covers the bottom area)
    height = _job_content(ImageDraw.Draw(Image.new("RGB", (W, H))), slide, index, total, design, 0)
    img, draw = _frame(design)
    top = max(220, (H - 300 - height) // 2 + 100)
    _job_content(draw, slide, index, total, design, top)
    return img


def outro_slide(design: dict) -> Image.Image:
    img, draw = _frame(design)
    y = _block(draw, ["रोज़ नई जॉब अपडेट के लिए", "FOLLOW करें"], font(84, True), 620, design["text"])
    y = _block(draw, ["ऑफिशियल लिंक कैप्शन में"], font(54), y + 60, design["accent"])
    _block(draw, ["नौकरी के लिए किसी को पैसे न दें"], font(46), y + 40, design["muted"])
    return img


def audio_seconds(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def slide_durations(n_jobs: int, total: float | None) -> list[float]:
    if total is None:
        return [2.5] + [4.0] * n_jobs + [2.5]
    edge = max(2.0, total * 0.12)
    middle = max(2.5, (total - 2 * edge) / max(1, n_jobs))
    return [edge] + [middle] * n_jobs + [edge]


def render_reel(script: dict, out_dir: Path, design: dict | None = None,
                voice: str = "hi-IN-Neural2-A", music: str | None = None) -> Path:
    design = {**DEFAULT_DESIGN, **(design or {})}
    out_dir.mkdir(parents=True, exist_ok=True)

    slides = script["slides"]
    images = [hook_slide(script, design)]
    images += [job_slide(s, i, len(slides), design) for i, s in enumerate(slides, 1)]
    images.append(outro_slide(design))

    voice_path = None
    try:
        voice_path = tts.synthesize(script["voiceover"], out_dir / "voice.mp3", voice=voice)
    except Exception as e:
        print(f"  voiceover skipped: {e}")
    total = audio_seconds(voice_path) + 0.6 if voice_path else None
    durations = slide_durations(len(slides), total)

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
