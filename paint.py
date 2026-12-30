"""Illustrate the screenplay on a standard CPU runner, one shot at a time."""
import json
import os
import sys
from pathlib import Path

import torch
from diffusers import LatentConsistencyModelPipeline


def paint(work, models):
    plan = json.loads((work / "plan.json").read_text())
    output = work / "art"
    output.mkdir(exist_ok=True)
    model = os.getenv("LCM_MODEL", str(models / "lcm"))
    pipeline = LatentConsistencyModelPipeline.from_pretrained(
        model, use_safetensors=True, local_files_only=Path(model).exists())
    pipeline.set_progress_bar_config(disable=True)
    pipeline.enable_attention_slicing()
    style = ("Devotional Indian painting, cinematic storybook, traditional iconography, "
             "rich gouache, soft lighting, widescreen")
    style_tokens = pipeline.tokenizer(style, add_special_tokens=False)["input_ids"]
    scene_limit = max(1, 77 - len(style_tokens) - 3)
    for scene in plan["scenes"]:
        if not scene["lines"]:
            continue
        visual_tokens = pipeline.tokenizer(scene["prompt"], add_special_tokens=False,
            truncation=True, max_length=scene_limit)["input_ids"]
        visual = pipeline.tokenizer.decode(visual_tokens, skip_special_tokens=True)
        encoded = pipeline.tokenizer(f"{visual}, {style}", truncation=True, max_length=77)
        prompt = pipeline.tokenizer.decode(encoded["input_ids"], skip_special_tokens=True)
        for attempt in range(3):
            seed = 3401 + attempt * 17 + scene["art"]
            result = pipeline(prompt, height=384, width=672, num_inference_steps=6,
                              guidance_scale=7.5, generator=torch.Generator().manual_seed(seed))
            if not result.nsfw_content_detected[0]:
                result.images[0].save(output / f'{scene["art"]}.jpg', quality=97)
                break
        else:
            raise ValueError("Artwork rejected")


if __name__ == "__main__":
    paint(Path(sys.argv[1]), Path(sys.argv[2]))
