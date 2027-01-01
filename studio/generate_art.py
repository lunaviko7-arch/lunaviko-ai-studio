#!/usr/bin/env python3
"""Generate original, consistent 2D cartoon scene art using Pillow only.

This is an offline fallback, not an AI image model. It creates five illustrated
PNG scenes with a recurring golden star and a recurring owl.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
SIZE = (720, 1280)
SKY = [(18, 29, 74), (25, 39, 91), (30, 47, 96), (25, 35, 83), (23, 31, 78)]


def star_points(cx, cy, outer, inner, count=5):
    pts = []
    for i in range(count * 2):
        angle = -math.pi / 2 + i * math.pi / count
        radius = outer if i % 2 == 0 else inner
        pts.append((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
    return pts


def draw_star(draw, cx, cy, scale=1.0):
    r = int(72 * scale)
    draw.ellipse((cx-r-18, cy-r-18, cx+r+18, cy+r+18), fill=(255, 205, 73, 45))
    draw.polygon(star_points(cx, cy, r, r * .48), fill=(255, 211, 83), outline=(255, 245, 180))
    eye_y = cy - 5 * scale
    for ex in (cx - 19*scale, cx + 19*scale):
        draw.ellipse((ex-5*scale, eye_y-7*scale, ex+5*scale, eye_y+7*scale), fill=(64, 55, 79))
    draw.arc((cx-18*scale, cy+2*scale, cx+18*scale, cy+28*scale), 10, 170, fill=(120, 70, 55), width=max(2, int(3*scale)))


def draw_cloud(draw, x, y, scale=1.0, color=(196, 214, 244)):
    parts = [(-42, 8, 38), (-10, -15, 48), (30, 0, 42), (60, 12, 30)]
    for dx, dy, r in parts:
        rr = r * scale
        xx, yy = x + dx*scale, y + dy*scale
        draw.ellipse((xx-rr, yy-rr, xx+rr, yy+rr), fill=color)
    draw.rounded_rectangle((x-65*scale, y, x+85*scale, y+42*scale), radius=int(20*scale), fill=color)


def draw_owl(draw, x, y):
    # Stable character design: round violet body, cream face, teal wings.
    draw.ellipse((x-86, y-90, x+86, y+115), fill=(105, 89, 153), outline=(207, 192, 238), width=5)
    draw.polygon([(x-68,y-65),(x-78,y-145),(x-20,y-95)], fill=(105,89,153))
    draw.polygon([(x+68,y-65),(x+78,y-145),(x+20,y-95)], fill=(105,89,153))
    draw.ellipse((x-63,y-58,x+63,y+65), fill=(247, 224, 185))
    for ex in (x-28, x+28):
        draw.ellipse((ex-19,y-25,ex+19,y+13), fill="white")
        draw.ellipse((ex-8,y-17,ex+8,y+9), fill=(42,49,76))
    draw.polygon([(x,y-2),(x-13,y+17),(x+13,y+17)], fill=(255,177,75))
    draw.ellipse((x-112,y-5,x-53,y+82), fill=(75,167,169))
    draw.ellipse((x+53,y-5,x+112,y+82), fill=(75,167,169))


def make_scene(index, title):
    im = Image.new("RGBA", SIZE, SKY[index] + (255,))
    d = ImageDraw.Draw(im, "RGBA")
    # Gentle layered night hills and tiny stars.
    for n in range(45):
        x = (n * 113 + 37) % SIZE[0]
        y = (n * 197 + 61) % 760
        rr = 2 + (n % 4)
        d.ellipse((x-rr,y-rr,x+rr,y+rr), fill=(255,244,190,180))
    d.ellipse((440,130,560,250), fill=(246,235,201,220))
    d.ellipse((475,105,585,225), fill=SKY[index] + (255,))
    d.ellipse((-160,900,430,1390), fill=(39,66,103,255))
    d.ellipse((260,950,900,1430), fill=(32,56,91,255))
    draw_cloud(d, 130, 870, .9)
    draw_cloud(d, 590, 980, .8, (171,194,230))

    if index == 0:
        draw_star(d, 360, 510, 1.25)
        draw_cloud(d, 350, 740, 1.1)
    elif index == 1:
        # Wind trails and drifting star.
        for k in range(3):
            d.arc((120+k*25,350+k*60,600,650+k*70), 190, 330, fill=(155,207,245,180), width=5)
        draw_star(d, 490, 480, 1.0)
        for tx in (110, 620):
            d.rectangle((tx-12,780,tx+12,1080), fill=(61,48,75))
            d.ellipse((tx-65,700,tx+65,870), fill=(42,91,82))
    elif index == 2:
        draw_owl(d, 365, 610)
        draw_star(d, 180, 560, .72)
        d.line((260,790,480,790), fill=(118,85,67), width=18)
    elif index == 3:
        draw_owl(d, 245, 610)
        draw_star(d, 485, 530, .85)
        for k in range(5):
            x = 90 + k*130
            d.ellipse((x,360+(k%2)*70,x+13,373+(k%2)*70), fill=(255,227,132,230))
    else:
        draw_cloud(d, 360, 800, 1.8, (214,225,246))
        for x,y,s in [(210,500,.7),(360,430,1.0),(500,520,.65),(290,650,.55),(440,680,.55)]:
            draw_star(d,x,y,s)
        draw_star(d, 360, 560, 1.15)

    return im.convert("RGB")


def main():
    config = json.loads((ROOT / "story.json").read_text(encoding="utf-8"))
    out_dir = ROOT / "assets" / "scenes"
    out_dir.mkdir(parents=True, exist_ok=True)
    for i, scene in enumerate(config.get("scenes", [])):
        target = ROOT / scene.get("image", f"assets/scenes/scene{i+1}.png")
        target.parent.mkdir(parents=True, exist_ok=True)
        make_scene(i % 5, config.get("title", "LUNAVIKO")).save(target, quality=95)
        print(f"Created: {target.relative_to(ROOT)}")
    print("Offline illustrated scenes are ready. These are procedural drawings, not AI-generated images.")


if __name__ == "__main__":
    main()
