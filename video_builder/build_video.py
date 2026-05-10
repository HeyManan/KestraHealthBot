#!/usr/bin/env python3
"""
Build a 30-60 second vertical health video with Gujarati narration and subtitles.

Inputs (env vars):
  SCRIPT_TEXT       - the Gujarati narration text
  AUDIO_FILE        - path to the audio file (mp3/wav)
  IMAGE_QUERY       - English keywords for Pexels image search
  TITLE             - Gujarati title shown on the first slide
  PEXELS_API_KEY    - Pexels API key
  OUTPUT_PATH       - where to write the mp4 (default: ./video.mp4)
"""

import os
import math
import tempfile
from pathlib import Path

import requests
from PIL import Image

from moviepy.editor import (
    ImageClip,
    AudioFileClip,
    CompositeVideoClip,
    concatenate_videoclips,
    TextClip,
)

# Vertical 9:16 — works well in WhatsApp, Reels, Shorts
VIDEO_W, VIDEO_H = 1080, 1920

# ImageMagick name for the Gujarati font installed via fonts-noto.
# If your image uses a different name, run `convert -list font | grep -i gujarati`
# inside the container to find the right one.
import glob
import numpy as np
from PIL import ImageDraw, ImageFont

def text_to_imageclip(text, font_path, fontsize, color, max_width, duration,
                     stroke_color=None, stroke_width=0):
    """Render Gujarati (or any) text via PIL → transparent ImageClip. No ImageMagick."""
    font = ImageFont.truetype(font_path, fontsize)

    # word-wrap to max_width
    words, lines, current = text.split(), [], []
    for w in words:
        test = " ".join(current + [w])
        if font.getbbox(test)[2] > max_width and current:
            lines.append(" ".join(current))
            current = [w]
        else:
            current.append(w)
    if current:
        lines.append(" ".join(current))

    line_h = int(fontsize * 1.4)
    pad = stroke_width * 2 + 10
    img = Image.new("RGBA", (max_width, line_h * len(lines) + pad * 2), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    for i, line in enumerate(lines):
        line_w = font.getbbox(line)[2]
        x = (max_width - line_w) // 2
        y = pad + i * line_h
        if stroke_color and stroke_width > 0:
            draw.text((x, y), line, font=font, fill=color,
                      stroke_width=stroke_width, stroke_fill=stroke_color)
        else:
            draw.text((x, y), line, font=font, fill=color)

    return ImageClip(np.array(img), transparent=True).set_duration(duration)
    
def _find_gujarati_font():
    for pattern in [
        "/usr/share/fonts/**/NotoSansGujarati-Regular.ttf",
        "/usr/share/fonts/**/*Gujarati*Regular*.ttf",
        "/usr/share/fonts/**/*Gujarati*.ttf",
    ]:
        hits = glob.glob(pattern, recursive=True)
        if hits:
            return hits[0]
    raise RuntimeError("No Gujarati font found in /usr/share/fonts")

GUJARATI_FONT = _find_gujarati_font()
print(f"[+] Using font: {GUJARATI_FONT}", flush=True)


def search_pexels(query: str, api_key: str, count: int = 5):
    """Return list of photo URLs from Pexels (portrait orientation)."""
    r = requests.get(
        "https://api.pexels.com/v1/search",
        headers={"Authorization": api_key},
        params={"query": query, "per_page": count, "orientation": "portrait"},
        timeout=30,
    )
    r.raise_for_status()
    return [p["src"]["large2x"] for p in r.json().get("photos", [])]


def download_image(url: str, dest: Path):
    r = requests.get(url, timeout=60)
    r.raise_for_status()
    dest.write_bytes(r.content)
    Image.open(dest).convert("RGB").save(dest, "JPEG", quality=90)


def fit_to_canvas(src: Path, dst: Path, w: int, h: int):
    """Resize + center-crop to target size, preserving aspect."""
    img = Image.open(src).convert("RGB")
    sw, sh = img.size
    src_ratio, dst_ratio = sw / sh, w / h
    if src_ratio > dst_ratio:
        new_w = int(sh * dst_ratio)
        off = (sw - new_w) // 2
        img = img.crop((off, 0, off + new_w, sh))
    else:
        new_h = int(sw / dst_ratio)
        off = (sh - new_h) // 2
        img = img.crop((0, off, sw, off + new_h))
    img.resize((w, h), Image.LANCZOS).save(dst, "JPEG", quality=92)


def make_kenburns_clip(image_path: str, duration: float, w: int, h: int):
    """Static slide. Ken Burns zoom disabled — moviepy time-varying resize causes the
    last clip to be truncated when concatenated. Add it back via ImageSequenceClip later."""
    return ImageClip(image_path).set_duration(duration)


def split_text(text: str, n_chunks: int):
    """Split a script into n roughly-equal chunks, preferring sentence boundaries."""
    text = text.strip().replace("\n", " ")
    sentences, cur = [], ""
    for ch in text:
        cur += ch
        if ch in "।.!?":
            sentences.append(cur.strip())
            cur = ""
    if cur.strip():
        sentences.append(cur.strip())

    if len(sentences) >= n_chunks:
        per = math.ceil(len(sentences) / n_chunks)
        return [" ".join(sentences[i:i + per])
                for i in range(0, len(sentences), per)][:n_chunks]
    words = text.split()
    per = math.ceil(len(words) / n_chunks)
    return [" ".join(words[i:i + per])
            for i in range(0, len(words), per)][:n_chunks]


def main():
    script_text = os.environ["SCRIPT_TEXT"]
    audio_file = os.environ["AUDIO_FILE"]
    image_query = os.environ["IMAGE_QUERY"]
    title = os.environ.get("TITLE", "")
    pexels_key = os.environ["PEXELS_API_KEY"]
    output_path = os.environ.get("OUTPUT_PATH", "video.mp4")

    work = Path(tempfile.mkdtemp())
    print(f"[+] Working dir: {work}", flush=True)

    # 1) Audio
    audio = AudioFileClip(audio_file)
    duration = audio.duration
    print(f"[+] Audio duration: {duration:.1f}s", flush=True)

    # 2) Images
    print(f"[+] Searching Pexels: {image_query}", flush=True)
    urls = search_pexels(image_query, pexels_key, count=5)
    if not urls:
        urls = search_pexels("healthy food india", pexels_key, count=5)
    if not urls:
        raise RuntimeError("No images found from Pexels")

    image_paths = []
    for i, url in enumerate(urls):
        raw = work / f"raw_{i}.jpg"
        fit = work / f"fit_{i}.jpg"
        download_image(url, raw)
        fit_to_canvas(raw, fit, VIDEO_W, VIDEO_H)
        image_paths.append(str(fit))
    n = len(image_paths)
    slide_dur = duration / n
    print(f"[+] {n} slides, {slide_dur:.1f}s each", flush=True)

    # 3) Subtitle chunks
    chunks = split_text(script_text, n)

    # 4) Compose slides
    clips = []
    for i, (img, chunk) in enumerate(zip(image_paths, chunks)):
        bg = make_kenburns_clip(img, slide_dur, VIDEO_W, VIDEO_H)
        sub = text_to_imageclip(
            chunk,
            font_path=GUJARATI_FONT,
            fontsize=52,
            color="white",
            max_width=VIDEO_W - 120,
            duration=slide_dur,
            stroke_color="black",
            stroke_width=2,
        ).set_position(("center", VIDEO_H - 480))

        layers = [bg]

        if i == 0 and title:
            title_clip = text_to_imageclip(
                title,
                font_path=GUJARATI_FONT,
                fontsize=78,
                color="white",
                max_width=VIDEO_W - 100,
                duration=min(3, slide_dur),
                stroke_color="#1a4d2e",
                stroke_width=3,
            ).set_position(("center", 200))
            layers.append(title_clip)

        clips.append(CompositeVideoClip(layers, size=(VIDEO_W, VIDEO_H)))

    final = concatenate_videoclips(clips, method="chain")
    final = final.set_audio(audio).set_duration(audio.duration)

    # 5) Export
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    final.write_videofile(
        output_path,
        codec="libx264",
        audio_codec="aac",
        fps=30,
        preset="medium",
        threads=4,
    )
    print(f"[+] Done: {output_path}", flush=True)


if __name__ == "__main__":
    main()
