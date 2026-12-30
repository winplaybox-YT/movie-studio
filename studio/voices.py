"""Stable character-to-Kokoro voice profiles."""
from __future__ import annotations

VOICE_NAMES = ("hf_alpha", "hf_beta", "hm_omega", "hm_psi")


def profiles(cast: list[dict[str, str]]) -> dict[str, dict[str, float | int]]:
    speaker_ids = [person["id"] for person in cast]
    if not speaker_ids:
        raise ValueError("A narrator cast is required")
    narrator = next((speaker for speaker in speaker_ids if speaker.casefold() in {"narrator", "narrator_f"}),
        speaker_ids[0])
    result: dict[str, dict[str, float | int]] = {narrator: {"voice_index": 0, "speed": 0.94, "pitch": 1.0}}
    speed_options = (1.02, 0.88, 0.90)
    pitch_options = (0.97, 1.035, 1.06, 0.94, 1.045, 0.955)
    for index, speaker in enumerate(speaker_ids):
        if speaker == narrator:
            continue
        actor_index = index - 1
        result[speaker] = {"voice_index": 1 + actor_index % 3,
            "speed": speed_options[actor_index % len(speed_options)],
            "pitch": pitch_options[actor_index % len(pitch_options)]}
    return result
