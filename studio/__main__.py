"""Creator workflow and offline local-render command line interface."""
from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path
from typing import Any

from studio.creator import CreatorClient
from studio.package import captions_from_timeline, make_thumbnail
from studio.story import write_script
from studio.voices import profiles


def _legacy_plan(script: dict[str, Any], metadata: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    cast = script["cast"]
    voice_profiles = profiles(cast)
    scenes = []
    for index, scene in enumerate(script["scenes"]):
        profile = voice_profiles[scene["speaker"]]
        scenes.append({"speaker": scene["speaker"], "voice": profile["voice_index"], "lines": [scene["text"]],
            "prompt": scene["visual"], "visual": scene["visual"], "fx": scene["fx"], "art": index})
    legacy = {"title": script["title_hi"], "title_hi": script["title_hi"], "cast": cast,
        "voice_profiles": voice_profiles, "scenes": scenes, "metadata": metadata}
    serialized = {"title_hi": script["title_hi"], "cast": cast, "scenes": script["scenes"]}
    return legacy, serialized


async def run_request(client: CreatorClient, request_id: str) -> Path:
    from studio.models import download_lcm, ensure_models
    from studio.paint import paint
    from studio.render import render
    from studio.score import record

    payload = await client.request(request_id)
    request = payload["request"]
    work = Path(os.getenv("MOVIE_WORK_DIR", "work")) / request_id
    work.mkdir(parents=True, exist_ok=True)
    try:
        await client.progress(request_id, "plan", 5, "Writing and checking the Hindi screenplay")
        script, metadata = await write_script(request, lambda system, prompt: client.ai(request_id, system, prompt))
        legacy, public_script = _legacy_plan(script, metadata)
        (work / "plan.json").write_text(json.dumps(legacy, ensure_ascii=False, indent=2), encoding="utf-8")
        (work / "script.json").write_text(json.dumps(public_script, ensure_ascii=False, indent=2), encoding="utf-8")
        models = ensure_models()
        await client.progress(request_id, "art", 12, f"Painting {len(script['scenes'])} scenes on CPU")
        os.environ["LCM_MODEL"] = download_lcm()
        paint(work, models)
        await client.progress(request_id, "audio", 20, "Recording Hindi narration and character dialogue")
        record(work, models)
        timeline = json.loads((work / "timeline.json").read_text(encoding="utf-8"))
        await client.progress(request_id, "render", 35, "Rendering cinematic scene transitions")
        render(work, models)
        video = work / "movie.mp4"
        await client.progress(request_id, "thumbnail", 80, "Preparing a high-contrast Hindi thumbnail")
        captions = captions_from_timeline(work)
        thumbnail = make_thumbnail(work, models)
        seconds = int(timeline.get("duration", 0))
        titles = ["कथा का आरंभ", "मुख्य प्रसंग", "भावनात्मक चरम और संदेश"]
        chapters = [{"start": int(seconds * fraction), "title": title} for fraction, title in zip((0, 0.34, 0.68), titles)]
        metadata.update({"seconds": seconds, "scenes": len(script["scenes"]), "chapters": chapters})
        (work / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
        await client.progress(request_id, "package", 88, "Packaging thumbnail, chapters, script and captions")
        await client.progress(request_id, "upload", 90, "Sending rendered movie to Creator in 8 MB chunks")
        await client.result(request_id, video, thumbnail, captions, work / "script.json", metadata)
        return work
    except Exception as exc:
        try:
            await client.fail(request_id, f"{type(exc).__name__}: {exc}")
        except Exception:
            pass
        raise


async def creator_command(action: str, request_id: str | None) -> None:
    client = CreatorClient()
    try:
        await client.authenticate()
        if action == "claim":
            claimed = await client.claim()
            if claimed is None:
                print("No queued movie request.")
                return
            request_id = claimed["id"]
        if not request_id:
            raise ValueError("A request UUID is required")
        output = await run_request(client, request_id)
        print(f"Completed movie render: {output}")
    finally:
        await client.close()


def main() -> None:
    parser = argparse.ArgumentParser(prog="studio")
    commands = parser.add_subparsers(dest="command", required=True)
    creator = commands.add_parser("creator")
    creator_commands = creator.add_subparsers(dest="action", required=True)
    run_parser = creator_commands.add_parser("run")
    run_parser.add_argument("request_id")
    creator_commands.add_parser("claim")
    local = commands.add_parser("local")
    local.add_argument("--plan", type=Path, required=True)
    local.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "creator":
        asyncio.run(creator_command(args.action, getattr(args, "request_id", None)))
    else:
        from studio.local import render_local
        print(render_local(args.plan, args.out))


if __name__ == "__main__":
    main()
