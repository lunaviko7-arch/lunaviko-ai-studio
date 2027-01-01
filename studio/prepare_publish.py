#!/usr/bin/env python3
"""Prepare a review-only YouTube metadata draft and thumbnail from story.json."""
from __future__ import annotations
import argparse
import json
import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent

def font(size: int, bold: bool = False):
    paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for path in paths:
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()

def safe_title(story: dict) -> str:
    idea = str(story.get("idea") or story.get("title") or "A LUNAVIKO Story")
    idea = re.sub(r"\s+", " ", idea).strip().rstrip(".!?")
    title = idea[:75].strip()
    return title if title else "A LUNAVIKO Story"

def build_metadata(story: dict) -> dict:
    title = safe_title(story)
    is_shorts = story.get("video_format", "shorts") == "shorts"
    format_hashtag = "#Shorts" if is_shorts else "#StoryVideo"
    format_label = "vertical short" if is_shorts else "landscape story video"
    captions = [str(s.get("caption", "")).strip() for s in story.get("scenes", [])]
    hashtags = ["#LUNAVIKO", "#IllustratedStories", "#CartoonStory", format_hashtag]
    description = (
        f"{title}\n\n"
        f"An original illustrated {format_label} from LUNAVIKO — Stories Beyond Imagination.\n"
        "A creative adventure about imagination, friendship and discovery.\n\n"
        "Subscribe for more original stories.\n\n"
        + " ".join(hashtags)
    )
    return {
        "title": title[:100],
        "description": description,
        "hashtags": hashtags,
        "tags": ["LUNAVIKO", "original illustrated story", "cartoon story video", "family friendly story"],
        "scene_captions": captions,
        "content_generation": {
            "mode": story.get("generation_mode", "procedural"),
            "story_model": story.get("story_model"),
            "image_model": story.get("image_model")
        },
        "trend_inspiration": story.get("trend_inspiration", []),
        "trend_sources": story.get("trend_sources", [])
        },
        "publishing_status": "DRAFT_ONLY — review manually; this script never uploads or publishes."
    }


def create_thumbnail(title: str, output: Path, artwork: Path | None = None) -> None:
    width, height = 1280, 720
    if artwork is not None and artwork.is_file():
        with Image.open(artwork) as source:
            image = ImageOps.fit(source.convert("RGB"), (width, height),
                                 method=Image.Resampling.LANCZOS)
        shade = Image.new("RGBA", image.size, (0, 0, 0, 95))
        image = Image.alpha_composite(image.convert("RGBA"), shade).convert("RGB")
    else:
        image = Image.new("RGB", (width, height))
        px = image.load()
        for y in range(height):
            t = y / (height - 1)
            row = (int(20 + 38*t), int(25 + 22*t), int(70 + 75*t))
            for x in range(width):
                px[x, y] = row
        draw = ImageDraw.Draw(image)
        for i in range(75):
            x = (i * 173 + 29) % width
            y = (i * 97 + 43) % height
            r = 2 + i % 4
            draw.ellipse((x-r,y-r,x+r,y+r), fill=(255,245,200))
    # Use a translucent title panel so the generated scene artwork remains visible.
    panel = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    panel_draw = ImageDraw.Draw(panel)
    panel_draw.rounded_rectangle((55, 65, width-55, height-65), radius=42,
                                 fill=(8, 12, 32, 145),
                                 outline=(255,255,255,220), width=4)
    image = Image.alpha_composite(image.convert("RGBA"), panel).convert("RGB")
    draw = ImageDraw.Draw(image)
    words = re.findall(r".{1,30}(?:\s|$)", title)
    lines = []
    current = ""
    for word in title.split():
        if len((current + " " + word).strip()) > 22 and current:
            lines.append(current)
            current = word
        else:
            current = (current + " " + word).strip()
    if current:
        lines.append(current)
    lines = lines[:3]
    f = font(72, True)
    line_h = 92
    start_y = (height - len(lines)*line_h)//2
    for i, line in enumerate(lines):
        draw.text((width//2, start_y+i*line_h), line, font=f, fill="white",
                  anchor="mm", stroke_width=3, stroke_fill=(0,0,0))
    draw.text((width//2, height-112), "LUNAVIKO • STORIES BEYOND IMAGINATION",
              font=font(25, True), fill=(255,220,130), anchor="mm")
    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(output, quality=92)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--story", default=str(ROOT/"story.json"))
    parser.add_argument("--out-dir", default=str(ROOT/"output"))
    args = parser.parse_args()
    story = json.loads(Path(args.story).read_text(encoding="utf-8"))
    package = build_metadata(story)
    title = package["title"]
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out/"youtube_metadata_draft.json").write_text(json.dumps(package,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    first_image = ROOT / str(story.get("scenes", [{}])[0].get("image", "")) if story.get("scenes") else None
    create_thumbnail(title, out/"thumbnail_draft.jpg", first_image)
    print(f"Metadata draft: {out/'youtube_metadata_draft.json'}")
    print(f"Thumbnail draft: {out/'thumbnail_draft.jpg'}")
    print("Nothing was uploaded or published.")

if __name__ == "__main__":
    main()
