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
    for scene in plan["scenes"]:
        if not scene["lines"]:
            continue
        prompt = ("Devotional Indian painting, cinematic mythological storybook illustration, rich detailed gouache, "
                  "respectful traditional Indian iconography, authentic period textiles and jewelry, soft rim light; "
                  "depict only deities named in the scene with their traditional forms, including Shiva's blue skin, "
                  "crescent moon, Ganga in jata, trishul and rudraksha when Shiva is present; "
                  + scene["prompt"] + ", dramatic atmosphere, sharp focus, widescreen")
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
