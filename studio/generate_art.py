#!/usr/bin/env python3
"""Generate original, consistent 2D cartoon scene art using Pillow only.

This is an offline fallback, not an AI image model. It creates one illustrated
PNG scene per story scene and selects recurring characters from story keywords.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageOps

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



def detect_characters(idea):
    text = str(idea).lower()
    found = []
    patterns = [
        ("robot", ("robot",)),
        ("cat", ("kitten", "cat", "kitty")),
        ("dog", ("puppy", "dog")),
        ("bunny", ("bunny", "rabbit")),
        ("dragon", ("dragon", "dinosaur", "dino")),
        ("owl", ("owl", "bird")),
    ]
    for kind, words in patterns:
        if any(re.search(r"\b" + re.escape(word) + r"\b", text) for word in words):
            found.append(kind)
    if not found:
        return ["star", "owl"]
    if len(found) == 1:
        found.append("owl" if found[0] != "owl" else "star")
    return found[:2]


def draw_robot(draw, x, y, scale=1.0):
    s = scale
    draw.rounded_rectangle((x-58*s,y-115*s,x+58*s,y-12*s), radius=int(18*s),
                           fill=(91,183,205), outline=(215,247,255), width=max(2,int(5*s)))
    draw.rectangle((x-5*s,y-155*s,x+5*s,y-115*s), fill=(215,247,255))
    draw.ellipse((x-13*s,y-172*s,x+13*s,y-146*s), fill=(255,205,78))
    draw.rounded_rectangle((x-72*s,y-5*s,x+72*s,y+105*s), radius=int(22*s),
                           fill=(69,133,166), outline=(215,247,255), width=max(2,int(5*s)))
    for ex in (x-27*s,x+27*s):
        draw.ellipse((ex-9*s,y-82*s,ex+9*s,y-64*s), fill=(35,48,75))
    draw.arc((x-24*s,y-60*s,x+24*s,y-32*s), 10, 170, fill=(35,48,75), width=max(2,int(4*s)))
    draw.line((x-65*s,y+20*s,x-105*s,y+70*s), fill=(91,183,205), width=max(7,int(14*s)))
    draw.line((x+65*s,y+20*s,x+105*s,y+70*s), fill=(91,183,205), width=max(7,int(14*s)))
    draw.line((x-35*s,y+102*s,x-48*s,y+155*s), fill=(215,247,255), width=max(7,int(15*s)))
    draw.line((x+35*s,y+102*s,x+48*s,y+155*s), fill=(215,247,255), width=max(7,int(15*s)))


def draw_cat(draw, x, y, scale=1.0):
    s = scale
    draw.ellipse((x-58*s,y+15*s,x+58*s,y+145*s), fill=(238,164,108), outline=(255,226,190), width=max(2,int(4*s)))
    draw.polygon([(x-58*s,y-48*s),(x-48*s,y-125*s),(x-4*s,y-75*s)], fill=(238,164,108))
    draw.polygon([(x+58*s,y-48*s),(x+48*s,y-125*s),(x+4*s,y-75*s)], fill=(238,164,108))
    draw.ellipse((x-66*s,y-95*s,x+66*s,y+35*s), fill=(247,192,139), outline=(255,226,190), width=max(2,int(4*s)))
    for ex in (x-25*s,x+25*s):
        draw.ellipse((ex-7*s,y-45*s,ex+7*s,y-22*s), fill=(45,55,76))
    draw.polygon([(x,y-15*s),(x-9*s,y-4*s),(x+9*s,y-4*s)], fill=(196,104,112))
    draw.arc((x-22*s,y-8*s,x+22*s,y+22*s), 10, 170, fill=(90,62,60), width=max(2,int(3*s)))
    draw.arc((x+35*s,y+35*s,x+120*s,y+130*s), 190, 330, fill=(238,164,108), width=max(7,int(12*s)))
    for side in (-1,1):
        draw.line((x+side*35*s,y-5*s,x+side*78*s,y-18*s), fill=(255,230,205), width=max(2,int(3*s)))


def draw_dog(draw, x, y, scale=1.0):
    s = scale
    draw.ellipse((x-62*s,y+15*s,x+62*s,y+145*s), fill=(190,139,92), outline=(245,215,175), width=max(2,int(4*s)))
    draw.ellipse((x-67*s,y-90*s,x+67*s,y+42*s), fill=(211,164,111), outline=(245,215,175), width=max(2,int(4*s)))
    draw.ellipse((x-90*s,y-78*s,x-42*s,y+20*s), fill=(130,87,69))
    draw.ellipse((x+42*s,y-78*s,x+90*s,y+20*s), fill=(130,87,69))
    for ex in (x-25*s,x+25*s):
        draw.ellipse((ex-7*s,y-43*s,ex+7*s,y-20*s), fill=(45,55,76))
    draw.ellipse((x-14*s,y-5*s,x+14*s,y+14*s), fill=(45,45,55))
    draw.arc((x-20*s,y+3*s,x+20*s,y+35*s), 10, 170, fill=(100,60,55), width=max(2,int(3*s)))


def draw_bunny(draw, x, y, scale=1.0):
    s = scale
    draw.ellipse((x-58*s,y+15*s,x+58*s,y+145*s), fill=(226,222,210), outline=(255,255,245), width=max(2,int(4*s)))
    draw.ellipse((x-64*s,y-85*s,x+64*s,y+42*s), fill=(239,236,224), outline=(255,255,245), width=max(2,int(4*s)))
    draw.ellipse((x-48*s,y-180*s,x-8*s,y-55*s), fill=(239,236,224), outline=(255,255,245), width=max(2,int(4*s)))
    draw.ellipse((x+8*s,y-180*s,x+48*s,y-55*s), fill=(239,236,224), outline=(255,255,245), width=max(2,int(4*s)))
    draw.ellipse((x-34*s,y-43*s,x-20*s,y-20*s), fill=(45,55,76))
    draw.ellipse((x+20*s,y-43*s,x+34*s,y-20*s), fill=(45,55,76))
    draw.ellipse((x-9*s,y-5*s,x+9*s,y+9*s), fill=(220,150,160))


def draw_dragon(draw, x, y, scale=1.0):
    s = scale
    draw.ellipse((x-64*s,y-10*s,x+64*s,y+125*s), fill=(87,177,143), outline=(205,245,205), width=max(2,int(4*s)))
    draw.ellipse((x-67*s,y-92*s,x+67*s,y+40*s), fill=(104,197,157), outline=(205,245,205), width=max(2,int(4*s)))
    draw.polygon([(x-45*s,y-55*s),(x-65*s,y-120*s),(x-8*s,y-82*s)], fill=(87,177,143))
    draw.polygon([(x+45*s,y-55*s),(x+65*s,y-120*s),(x+8*s,y-82*s)], fill=(87,177,143))
    draw.polygon([(x-50*s,y+15*s),(x-145*s,y-70*s),(x-112*s,y+55*s)], fill=(74,151,130))
    draw.polygon([(x+50*s,y+15*s),(x+145*s,y-70*s),(x+112*s,y+55*s)], fill=(74,151,130))
    for ex in (x-25*s,x+25*s):
        draw.ellipse((ex-7*s,y-45*s,ex+7*s,y-22*s), fill=(45,55,76))
    draw.polygon([(x,y-5*s),(x-10*s,y+8*s),(x+10*s,y+8*s)], fill=(240,177,85))


def draw_character(draw, kind, x, y, scale=1.0):
    if kind == "robot":
        draw_robot(draw, x, y, scale)
    elif kind == "cat":
        draw_cat(draw, x, y, scale)
    elif kind == "dog":
        draw_dog(draw, x, y, scale)
    elif kind == "bunny":
        draw_bunny(draw, x, y, scale)
    elif kind == "dragon":
        draw_dragon(draw, x, y, scale)
    elif kind == "owl":
        draw_owl(draw, x, y)
    else:
        draw_star(draw, x, y-35, scale)


def make_scene(index, title, idea=''):
    palette = SKY[index % len(SKY)]
    phase = index % 5
    variation = index // 5
    im = Image.new("RGBA", SIZE, palette + (255,))
    d = ImageDraw.Draw(im, "RGBA")
    # Gentle layered night hills and tiny stars.
    for n in range(45):
        x = (n * 113 + 37 + index * 31) % SIZE[0]
        y = (n * 197 + 61 + index * 47) % 760
        rr = 2 + (n % 4)
        d.ellipse((x-rr,y-rr,x+rr,y+rr), fill=(255,244,190,180))
    moon_x = 440 + (index * 53) % 180
    d.ellipse((moon_x,130,moon_x+120,250), fill=(246,235,201,220))
    d.ellipse((moon_x+35,105,moon_x+145,225), fill=palette + (255,))
    d.ellipse((-160 + variation * 19,900,430 + variation * 23,1390), fill=(39,66,103,255))
    d.ellipse((260 - variation * 17,950,900 - variation * 11,1430), fill=(32,56,91,255))
    draw_cloud(d, 130 + (index * 37) % 180, 870 - (index % 3) * 35, .9)
    draw_cloud(d, 590 - (index * 29) % 160, 980 - (index % 4) * 28, .8, (171,194,230))

    characters = detect_characters(idea)
    positions = [(260, 620), (465, 650)]
    if phase == 1:
        positions = [(215, 635), (510, 660)]
    elif phase == 3:
        positions = [(250, 620), (475, 625)]
    elif phase == 4:
        positions = [(265, 625), (455, 625)]
    draw_character(d, characters[0], positions[0][0], positions[0][1], 0.82)
    draw_character(d, characters[1], positions[1][0], positions[1][1], 0.78)
    # Add small scene-specific details while keeping the characters recognizable.
    if phase == 1:
        for k in range(3):
            d.arc((120+k*25,350+k*60,600,650+k*70), 190, 330,
                  fill=(155,207,245,180), width=5)
    elif phase == 3:
        for k in range(5):
            x = 90 + k*130
            d.ellipse((x,360+(k%2)*70,x+13,373+(k%2)*70),
                      fill=(255,227,132,230))
    elif phase == 4:
        for x, y, s in [(210,500,.7),(360,430,1.0),(500,520,.65),(290,650,.55)]:
            draw_star(d, x + (variation * 13), y - (variation * 9), s)
    elif phase == 2:
        # A different atmospheric scene accent for the middle beat.
        for k in range(4):
            x = 110 + k * 150 + (variation * 17)
            d.arc((x, 430, x + 120, 650), 205, 335, fill=(190, 215, 255, 150), width=4)

    return im.convert("RGB")



def landscape_canvas(portrait: Image.Image) -> Image.Image:
    """Place the full portrait scene on a soft widescreen background without cropping it."""
    width, height = 1280, 720
    background = ImageOps.fit(portrait, (width, height), method=Image.Resampling.LANCZOS)
    background = background.filter(ImageFilter.GaussianBlur(radius=24))
    shade = Image.new("RGBA", (width, height), (8, 13, 35, 135))
    background = Image.alpha_composite(background.convert("RGBA"), shade)
    foreground = portrait.resize((405, height), Image.Resampling.LANCZOS).convert("RGBA")
    # A subtle frame separates the complete portrait artwork from the backdrop.
    frame = Image.new("RGBA", (foreground.width + 8, foreground.height + 8), (255, 255, 255, 210))
    frame.alpha_composite(foreground, (4, 4))
    background.alpha_composite(frame, ((width - frame.width) // 2, (height - frame.height) // 2))
    return background.convert("RGB")


def main():
    config = json.loads((ROOT / "story.json").read_text(encoding="utf-8"))
    resolution = config.get("resolution", [1080, 1920])
    is_landscape = len(resolution) == 2 and resolution[0] > resolution[1]
    out_dir = ROOT / "assets" / "scenes"
    out_dir.mkdir(parents=True, exist_ok=True)
    for i, scene in enumerate(config.get("scenes", [])):
        target = ROOT / scene.get("image", f"assets/scenes/scene{i+1}.png")
        target.parent.mkdir(parents=True, exist_ok=True)
        artwork = make_scene(i, config.get("title", "LUNAVIKO"), config.get("idea", ""))
        if is_landscape:
            artwork = landscape_canvas(artwork)
        artwork.save(target, quality=95)
        print(f"Created: {target.relative_to(ROOT)}")
    print("Offline illustrated scenes are ready. These are procedural drawings, not AI-generated images.")


if __name__ == "__main__":
    main()
