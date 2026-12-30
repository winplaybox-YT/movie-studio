import asyncio
import json

import pytest

from studio.package import captions_from_timeline
from studio.story import validate_metadata, validate_script, write_script
from studio.voices import VOICE_NAMES, profiles


def _valid_script():
    cast = [{"id": "narrator", "name": "वाचक", "gender": "female", "age": "adult"},
        {"id": "hero", "name": "वीर", "gender": "male", "age": "adult"}]
    return {"title_hi": "धर्म की विजय", "cast": cast,
        "scenes": [{"speaker": "hero" if index % 3 == 0 else "narrator",
            "text": "उसने सत्य और धैर्य के साथ कठिन चुनौती का सामना किया।",
            "visual": "A young Indian hero in traditional blue and gold clothing stands near a quiet river at dawn",
            "fx": "dawn"} for index in range(16)]}


def test_story_json_validation_accepts_well_formed_scenes_and_rejects_bad_shape():
    valid = validate_script(_valid_script())
    assert len(valid["scenes"]) == 16
    with pytest.raises(ValueError):
        validate_script({**valid, "scenes": valid["scenes"][:10]})
    with pytest.raises(ValueError, match="spoken words"):
        validate_script(valid, minutes=3)


def test_metadata_json_validation_requires_long_description_and_keyword_lists():
    with pytest.raises(ValueError):
        validate_metadata({"title": "Story", "description": "short", "keywords": [], "tags": [], "hashtags": []})
    result = validate_metadata({"title": "Story", "description": "x" * 1200,
        "keywords": ["Hindi", "Samudra Manthan", "Halahal poison"],
        "tags": [f"story-{index}" for index in range(10)],
        "hashtags": ["#Katha", "#Hindi", "#Bhakti"]})
    assert result["title"] == "Story"


def test_write_script_passes_primary_keyword_and_retries_with_validation_errors():
    story = {"deity": "Shiv", "title_hi": "नीलकंठ", "title_en": "Neelkanth",
        "keyword": "Neelkanth Mahadev Katha", "source": "Shiva Purana",
        "brief": "Shiva protects creation from poison."}
    primary = story["keyword"]
    valid_script = _valid_script()
    for scene in valid_script["scenes"]:
        scene["text"] = "वाचक अपने कठिन समय में सत्य और धैर्य से सबको आशा और साहस का मार्ग दिखाकर जीवन में धर्म निभाने की प्रेरणा देता है।"
    description = (primary + "\n" +
        ("Samudra Manthan reveals Halahal poison, and Shiv devotion inspires courage. " * 30))
    metadata = {"title": "शिव ने विष क्यों पिया? | Neelkanth Mahadev Katha",
        "description": description,
        "keywords": ["Samudra Manthan", "Halahal poison", "Shiv devotion"],
        "tags": [f"Neelkanth story {index}" for index in range(10)],
        "hashtags": ["#Neelkanth", "#ShivKatha", "#EpicBharatSaga"]}
    bad_metadata = {**metadata, "title": "नीलकंठ महादेव की अद्भुत कथा"}
    responses = [{"title_hi": "अधूरी पटकथा"}, valid_script, valid_script, bad_metadata, metadata]
    prompts = []

    async def fake_ai(_system, prompt):
        prompts.append(prompt)
        return json.dumps(responses[len(prompts) - 1], ensure_ascii=False)

    screenplay, result = asyncio.run(write_script({
        "minutes": 2, "story": story, "primary_keyword": primary}, fake_ai))
    assert len(screenplay["scenes"]) == 16
    assert result["title"] == metadata["title"]
    assert primary in prompts[3]
    assert "curiosity-driven Hindi title" in prompts[3]
    assert "first line containing the primary keyword" in prompts[3]
    assert "naturally use at least three secondary keywords" in prompts[3]
    assert "Validation error:" in prompts[1]
    assert "Validation error:" in prompts[4]
    assert "40–100 characters with the primary keyword within the first 70" in prompts[4]


def test_character_voice_profile_is_stable_and_uses_only_four_hindi_voices():
    cast = [{"id": "narrator", "name": "वाचक", "gender": "female", "age": "adult"}]
    cast.extend({"id": f"actor-{index}", "name": f"पात्र {index}", "gender": "male", "age": "adult"} for index in range(6))
    voice_map = profiles(cast)
    assert voice_map["narrator"]["voice_index"] == 0
    assert voice_map == profiles(cast)
    assert all(0 <= profile["voice_index"] < len(VOICE_NAMES) for profile in voice_map.values())
    assert len({(profile["voice_index"], profile["speed"], profile["pitch"]) for profile in voice_map.values()}) >= 5


def test_srt_is_built_from_timeline(tmp_path):
    (tmp_path / "timeline.json").write_text(json.dumps({"scenes": [
        {"timing": [[0.25, 1.75, "नमस्कार\n  संसार।"], [2, 3.25, "कथा आरंभ।"]]}]}), encoding="utf-8")
    path = captions_from_timeline(tmp_path)
    assert path.read_text(encoding="utf-8") == (
        "1\n00:00:00,250 --> 00:00:01,750\nनमस्कार संसार।\n\n"
        "2\n00:00:02,000 --> 00:00:03,250\nकथा आरंभ।\n")


def test_multiline_screenplay_text_is_normalized_before_rendering():
    screenplay = _valid_script()
    screenplay["scenes"][0]["text"] = "उसने सत्य और धैर्य के साथ\nकठिन चुनौती का सामना किया।"
    result = validate_script(screenplay)
    assert result["scenes"][0]["text"] == "उसने सत्य और धैर्य के साथ कठिन चुनौती का सामना किया।"
