"""A picture of the official notice for the reel: the top of the PDF's first page.

Shows viewers the real document (board name, notice title, date), which makes the
reel easier to trust and to check. Only PDFs are supported; for anything else, or
if the download fails, there is simply no picture.
"""
import io
from pathlib import Path
from urllib.parse import urlparse

from PIL import Image, ImageDraw, ImageFilter

from . import collect

# Boards whose servers need legacy TLS renegotiation (see config/sources.yaml).
LEGACY_TLS_HOSTS = {"rssb.rajasthan.gov.in"}


def render_pdf_top(data: bytes, width: int = 1000, keep: float = 0.30) -> Image.Image:
    """First page rendered to `width` pixels, cropped to its top `keep` share: on most notices that is
    the letterhead plus the subject line, wide enough to stay readable on a phone."""
    import pypdfium2 as pdfium

    pdf = pdfium.PdfDocument(io.BytesIO(data))
    page = pdf[0]
    scale = width / page.get_width()
    img = page.render(scale=scale).to_pil().convert("RGB")
    return img.crop((0, 0, img.width, int(img.height * keep)))


def card(img: Image.Image, max_w: int, max_h: int, tilt: float = -2.0) -> Image.Image:
    """The notice as a paper card: white border, soft shadow, slight tilt. RGBA."""
    img = img.copy()
    img.thumbnail((max_w - 40, max_h - 40))
    pad = 14
    paper = Image.new("RGB", (img.width + 2 * pad, img.height + 2 * pad), "white")
    paper.paste(img, (pad, pad))
    shadow_pad = 30
    canvas = Image.new("RGBA", (paper.width + 2 * shadow_pad, paper.height + 2 * shadow_pad), (0, 0, 0, 0))
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rectangle([shadow_pad + 8, shadow_pad + 12, shadow_pad + paper.width + 8,
                                      shadow_pad + paper.height + 12], fill=(0, 0, 0, 120))
    canvas = Image.alpha_composite(canvas, shadow.filter(ImageFilter.GaussianBlur(12)))
    canvas.paste(paper, (shadow_pad, shadow_pad))
    card_img = canvas.rotate(tilt, resample=Image.BICUBIC, expand=True)
    card_img.thumbnail((max_w, max_h), Image.LANCZOS)  # shadow and tilt included, it fits the box
    return card_img


def notice_snapshot(url: str, out_png: Path, max_w: int, max_h: int) -> Path | None:
    """Save the notice card for `url` to `out_png`; None if it isn't a readable PDF."""
    try:
        if urlparse(url).hostname in LEGACY_TLS_HOSTS:
            collect.use_legacy_tls(url)
        resp = collect._get(url)
        if not (url.lower().endswith(".pdf") or "pdf" in resp.headers.get("Content-Type", "")):
            return None
        card(render_pdf_top(resp.content), max_w, max_h).save(out_png)
        return out_png
    except Exception as e:  # a missing picture must never stop a reel
        print(f"  notice picture skipped for {url}: {e}")
        return None
