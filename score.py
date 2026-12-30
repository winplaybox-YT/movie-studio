"""Hindi casting, phrase timing, and an original procedural score."""
import json
from pathlib import Path

import numpy as np
from kokoro_onnx import Kokoro
from scipy import signal
from scipy.io import wavfile

RATE = 24000
CAST = [("hf_alpha", .94), ("hm_psi", 1.02), ("hf_beta", .88), ("hm_omega", .88)]


def record(work, models):
    plan = json.loads((work / "plan.json").read_text())
    actor = Kokoro(str(models / "kokoro.onnx"), str(models / "voices.bin"))
    cursor = .9
    dialogue = []
    for scene in plan["scenes"]:
        scene["start"] = cursor - .45
        profile = (plan.get("voice_profiles") or {}).get(scene.get("speaker"), {})
        voice_index = int(profile.get("voice_index", scene["voice"]))
        voice, speed = CAST[voice_index]
        speed = float(profile.get("speed", speed))
        scene["timing"] = []
        for line in scene["lines"]:
            speech, rate = actor.create(line.replace("।", "."), voice=voice, speed=speed, lang="hi")
            assert rate == RATE
            pitch = float(profile.get("pitch", 1.0))
            if abs(pitch - 1.0) > .005:
                speech = signal.resample_poly(speech, 100, max(1, round(pitch * 100)))
            level = np.sqrt(np.mean(speech ** 2))
            speech = np.tanh(speech * (.158 / max(.01, level)))
            duration = len(speech) / RATE
            dialogue.append((cursor, speech))
            scene["timing"].append([cursor, cursor + duration, line])
            cursor += duration + (.29 if line.endswith(("।", "!", "?")) else .045)
        cursor += .68 if scene["lines"] else 4.3
    plan["scenes"][0]["start"] = 0
    plan["duration"] = cursor + .65
    (work / "timeline.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2))
    mix(work, plan, dialogue)


def mix(work, plan, dialogue):
    rng = np.random.default_rng(17)
    length = plan["duration"]
    bus = np.zeros((int(RATE * length), 2), dtype=np.float32)

    def put(start, data, pan=0):
        i = int(start * RATE)
        dest = bus[i:i + len(data)]
        dest += data[:len(dest), None] * np.array([1 - pan, 1 + pan])

    def time(seconds):
        return np.arange(int(RATE * seconds)) / RATE

    def note(start, freq, amp, decay, pan=0, bell=False):
        t = time(decay * 5)
        phase = 2 * np.pi * freq * t + .12 * np.sin(28 * t)
        wave = np.sin(phase) + .28 * np.sin(phase * (2.71 if bell else 2.003)) + .12 * np.sin(phase * 3.01)
        put(start, amp * wave * (1 - np.exp(-t * (150 if bell else 18))) * np.exp(-t / decay), pan)

    # A plucked drone with a recurring pentatonic melody and answering strings.
    scale = [146.83, 174.61, 196., 220., 261.63, 293.66, 349.23, 392., 440.]
    motif = [5, 4, 3, 2, 0, 2, 3, 4, 5, 7, 6, 5, 4, 3, 2, 3]
    for i, at in enumerate(np.arange(0, length, .75)):
        if i % 4 == 0:
            note(at, 73.415, .048, 2.7, -.12)
            note(at, 110., .025, 2.4, .24)
        if i % 8 in (0, 3, 4, 6):
            freq = scale[motif[(i // 2) % len(motif)]]
            note(at, freq, .026, 1.25, .34)
            note(at + .22, freq * 2, .012, .72, -.53, True)
        if .1 < at / length < .81 and i % 4 != 2:
            t = time(.65)
            put(at, .078 * np.sin(2 * np.pi * (58 * t + 3 * (1 - np.exp(-38 * t)))) * np.exp(-7 * t))
    for i, scene in enumerate(plan["scenes"]):
        at = scene["start"]
        fx = scene["fx"]
        if fx in ("glow", "dawn", "snow") or i == 0:
            note(at, 587.33 if fx != "snow" else 440, .056, 1.75, -.22, True)
        if fx in ("sea", "storm", "poison", "dawn", "snow"):
            t = time(6)
            cutoff = {"storm": 125, "snow": 820, "poison": 370}.get(fx, 1900)
            noise = signal.sosfilt(signal.butter(3, cutoff, fs=RATE, output="sos"), rng.normal(size=len(t)))
            strength = .052 if fx == "storm" else .014
            swash = strength * noise / noise.std() * np.sin(np.pi * t / 6) ** 2
            put(at, swash, .3)
            put(at + .23, swash * .6, -.45)
    for at, speech in dialogue:
        put(at, speech)
        for delay, pan in [(.081, .5), (.134, -.5), (.215, .25)]:
            put(at + delay, speech * .065, pan)
    bus[-RATE * 2:] *= np.linspace(1, 0, RATE * 2)[:, None]
    wavfile.write(work / "mix.wav", RATE, np.int16(32000 * np.tanh(bus * 1.34)))


if __name__ == "__main__":
    import sys
    record(Path(sys.argv[1]), Path(sys.argv[2]))
