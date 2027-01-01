#!/usr/bin/env python3
"""Generate a story JSON using a local Hugging Face instruction model.

Requires the optional AI dependencies and a Colab/local runtime with enough RAM.
The model is downloaded from Hugging Face; no paid inference API is used.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_MODEL = "Qwen/Qwen2.5-1.5B-Instruct"


def extract_json(text: str) -> dict:
    cleaned = text.strip()
    cleaned = re.sub(r"^\s*```(?:json)?\s*", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\s*```\s*$", "", cleaned)
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("The AI model did not return a JSON object. Try again.")
    data = json.loads(cleaned[start:end + 1])
    if not isinstance(data, dict):
        raise ValueError("The AI story response must be a JSON object.")
    return data


def build_prompt(idea: str, video_format: str, length: str, trend_topics: list[str] | None = None) -> str:
    count = 5 if length == "short" else 20
    composition = (
        "wide horizontal 16:9 composition with subjects framed for a landscape video"
        if video_format == "landscape"
        else "vertical 9:16 composition with subjects framed for a portrait Shorts video"
    )
    trend_block = ""
    if trend_topics:
        cleaned_topics = [str(topic).strip()[:120] for topic in trend_topics if str(topic).strip()][:10]
        if cleaned_topics:
            trend_block = ("\nCurrent public trend signals (broad inspiration only):\n- " + "\n- ".join(cleaned_topics) + "\n")
    return f"""Create an original, engaging, family-friendly animated story from this idea:
{idea}
{trend_block}
Return ONLY valid JSON, no markdown, with this exact shape:
{{
  "title": "short catchy title",
  "character_bible": ["Detailed stable visual description of each main character"],
  "scenes": [
    {{
      "caption": "short on-screen subtitle, maximum 14 words",
      "narration": "Natural spoken narration for this scene, 1-3 sentences",
      "visual_prompt": "Detailed image-generation prompt describing the action, setting, camera and lighting"
    }}
  ]
}}
Requirements:
- Exactly {count} scenes, in a clear beginning, problem, attempts, climax and satisfying ending.
- Keep names, appearance, clothing, colours and proportions of characters consistent in every scene.
- Every visual_prompt must repeat the relevant character appearance details from character_bible.
- Describe one clear visual moment per scene; no text, captions, logos or watermarks inside generated images.
- Keep the story coherent, original, age-appropriate and suitable for a general audience.
- The output video layout is {video_format}; compose every scene for a {composition}.
- Make dialogue and narration natural, specific and emotionally engaging.
- Do not include copyrighted characters, brands or imitate a known franchise.
- If trend signals are provided, use at most one broad theme that genuinely fits the user's idea; never copy a trend title, script, creator, character, or distinctive style. The user's idea always has priority.
"""


def generate(idea: str, video_format: str = "shorts", length: str = "short",
             model_id: str = DEFAULT_MODEL, trend_topics: list[str] | None = None,
             trend_sources: list[str] | None = None) -> dict:
    if video_format not in ("shorts", "landscape"):
        raise ValueError("video_format must be shorts or landscape")
    if length not in ("short", "long"):
        raise ValueError("length must be short or long")
    if not idea.strip() or len(idea) > 240:
        raise ValueError("Please enter a story idea between 1 and 240 characters.")

    try:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
    except ImportError as exc:
        raise RuntimeError(
            "AI story dependencies are missing. Install studio/requirements-ai.txt first."
        ) from exc

    print(f"[LUNAVIKO] Downloading/loading story tokenizer: {model_id}", flush=True)
    tokenizer = AutoTokenizer.from_pretrained(model_id)
    print("[LUNAVIKO] Tokenizer ready. Loading story model weights (first download may take several minutes)...", flush=True)
    dtype = torch.float16 if torch.cuda.is_available() else torch.float32
    model = AutoModelForCausalLM.from_pretrained(
        model_id, torch_dtype=dtype, low_cpu_mem_usage=True
    )
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"[LUNAVIKO] Story model weights loaded. Moving model to {device}...", flush=True)
    model.to(device)
    model.eval()
    print("[LUNAVIKO] Story model ready. Preparing story generation...", flush=True)
    messages = [
        {"role": "system", "content": "You are a skilled original children's story writer. Follow the requested JSON schema exactly."},
        {"role": "user", "content": build_prompt(idea, video_format, length, trend_topics)}
    ]
    prompt_text = tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True
    )
    inputs = tokenizer(prompt_text, return_tensors="pt").to(device)
    token_limit = 1600 if length == "short" else 5000
    print("[LUNAVIKO] Generating the story now; this step can take a few minutes...", flush=True)
    with torch.inference_mode():
        output = model.generate(
            **inputs, max_new_tokens=token_limit, do_sample=True,
            temperature=0.75, top_p=0.9,
            pad_token_id=tokenizer.eos_token_id
        )
    print("[LUNAVIKO] Story text generated. Checking the story structure...", flush=True)
    generated = tokenizer.decode(
        output[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True
    )
    data = extract_json(generated)

    scenes_raw = data.get("scenes")
    count = 5 if length == "short" else 20
    if not isinstance(scenes_raw, list) or len(scenes_raw) < count:
        raise ValueError(f"AI returned fewer than {count} scenes. Rerun story generation.")
    scenes_raw = scenes_raw[:count]
    bible = data.get("character_bible", [])
    if isinstance(bible, str):
        bible = [bible]
    if not isinstance(bible, list):
        bible = []
    bible_text = "; ".join(str(item).strip() for item in bible if str(item).strip())
    scenes = []
    for index, item in enumerate(scenes_raw, 1):
        if not isinstance(item, dict):
            raise ValueError(f"AI scene {index} is not a JSON object.")
        caption = str(item.get("caption", "")).strip()
        narration = str(item.get("narration") or caption).strip()
        visual = str(item.get("visual_prompt", "")).strip()
        if not caption or not visual:
            raise ValueError(f"AI scene {index} is missing caption or visual_prompt.")
        # Add the shared character guide to every image prompt for better continuity.
        if bible_text and bible_text.lower() not in visual.lower():
            visual = f"Character consistency guide: {bible_text}. Scene: {visual}"
        scenes.append({
            "image": f"assets/scenes/scene{index}.png",
            "caption": caption,
            "narration": narration,
            "visual_prompt": visual
        })

    result = {
        "title": str(data.get("title") or "A LUNAVIKO AI Story").strip(),
        "idea": idea.strip(),
        "story_length": length,
        "video_format": video_format,
        "generation_mode": "ai",
        "story_model": model_id,
        "trend_inspiration": trend_topics or [],
        "trend_sources": trend_sources or [],
        "character_bible": bible,
        "fps": 24,
        "scene_duration_seconds": 4 if length == "short" else 6,
        "resolution": [1080, 1920] if video_format == "shorts" else [1920, 1080],
        "scenes": scenes
    }
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Write a LUNAVIKO story with a local AI model.")
    parser.add_argument("--idea", required=True)
    parser.add_argument("--format", choices=("shorts", "landscape"), default="shorts")
    parser.add_argument("--length", choices=("short", "long"), default="short")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--output", default=str(ROOT / "story.json"))
    parser.add_argument("--trend-brief", default=None, help="Optional JSON brief from discover_trends.py")
    args = parser.parse_args()
    trend_topics, trend_sources = [], []
    if args.trend_brief:
        brief_path = Path(args.trend_brief)
        if brief_path.is_file():
            brief = json.loads(brief_path.read_text(encoding="utf-8"))
            trend_topics = [item.get("title", "") for item in brief.get("signals", []) if item.get("title")]
            trend_sources = brief.get("sources", [])
        else:
            print(f"Trend brief not found; continuing with the original idea only: {brief_path}")
    story = generate(args.idea, args.format, args.length, args.model, trend_topics, trend_sources)
    target = Path(args.output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(story, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"AI story saved: {target} ({len(story['scenes'])} scenes)")


if __name__ == "__main__":
    main()
