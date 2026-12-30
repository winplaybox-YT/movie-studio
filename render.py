"""Paint the frame at each instant of the recorded timeline and pipe to H.264."""
import json
import math
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT, FPS = 1280, 720, 24
SIZE = WIDTH, HEIGHT
cv2.setNumThreads(2)
Y, X = np.mgrid[0:1:91j, 0:1:161j].astype(np.float32)


def lettering(text, font_path, title=False):
    text = " ".join(str(text).split())
    canvas = Image.new("RGBA", (WIDTH, 230))
    draw = ImageDraw.Draw(canvas)
    for size in range(110 if title else 44, 15, -2):
        font = ImageFont.truetype(str(font_path), size)
        try:
            font.set_variation_by_axes([650, 100])
        except OSError:
            pass
        if draw.textlength(text, font=font) < WIDTH - 96:
            break
    draw.text((WIDTH / 2, 115), text, font=font, anchor="mm", stroke_width=2,
              stroke_fill="#080c19", fill="#ffdc92" if title else "#fff8e7")
    if title:
        draw.line((470, 201, 810, 201), fill="#ffc977", width=2)
    bounds = canvas.getbbox()
    rgba = np.asarray(canvas.crop(bounds))
    return cv2.cvtColor(rgba[:, :, :3], cv2.COLOR_RGB2BGR), rgba[:, :, 3:4].astype(np.float32) / 255


def overlay(frame, label, centre, opacity=1):
    rgb, alpha = label
    h, w = rgb.shape[:2]
    y, x = centre - h // 2, (WIDTH - w) // 2
    rect = frame[y:y+h, x:x+w]
    rect[:] = rect + alpha * opacity * (rgb.astype(np.float32) - rect)


def camera(plate, scene, index, t, progress):
    fx = scene["fx"]
    step = progress * progress * (3 - 2 * progress)
    zoom = 1.04 + .14 * (step if index % 2 == 0 else 1 - step)
    x = .5 + (X - .5) / zoom + .026 * (step - .5) * (-1 if index % 3 else 1)
    y = .5 + (Y - .5) / zoom - .015 * (step - .5)
    if fx in ("sea", "dawn"):
        weight = np.clip((y - .4) * 3, 0, 1)
        y += weight * (.005 * np.sin(x * 19 + t * 2) + .002 * np.cos(y * 93 + t * 3))
        x += weight * .003 * np.sin(84 * y - t * 1.8)
    elif fx in ("storm", "poison"):
        mask = cv2.resize(plate, (161, 91)).astype(np.float32)
        violet = cv2.GaussianBlur(np.clip((mask[:, :, 0] - mask[:, :, 1] - 30) / 90, 0, 1), (13, 13), 3)
        y += violet * .016 * np.sin(11 * x + y * 13 + 1.55 * t)
        x += violet * .012 * np.cos(14 * y - t)
    # A small, independently timed offset on the foreground gives depth to a push-in.
    x += .007 * np.sin(t * .65) * Y ** 3
    coords = np.dstack((x * plate.shape[1], y * plate.shape[0]))
    maps = cv2.resize(coords, SIZE, interpolation=cv2.INTER_LINEAR)
    return cv2.remap(plate, maps, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def atmosphere(frame, fx, particles, t, progress):
    light = np.zeros((180, 320, 3), np.uint8)
    if fx == "glow":
        radius = int(20 + 13 * progress + 4 * math.sin(3 * t))
        cv2.circle(light, (214, 103), radius, (86, 47, 5), -1)
        light = cv2.GaussianBlur(light, (0, 0), 16)
    if fx == "storm":
        flash = math.exp(-((t - .66) / .08) ** 2) + .4 * math.exp(-((t - .91) / .1) ** 2)
        cv2.addWeighted(frame, 1 + .25 * flash, frame, 0, 33 * flash, dst=frame)
    if fx == "quiet":
        return
    snow = fx == "snow"
    for px, py, speed in particles:
        x = int((px + 12 * math.sin(py + t * .72) + t * 6) % 320)
        y = int((py + t * speed * (1 if snow else -1)) % 180)
        a = .52 + .45 * math.sin(t * 2.4 + py)
        color = (225, 210, 188) if snow else (53, 165, 255)
        cv2.circle(light, (x, y), int(speed > 17), tuple(int(k * a) for k in color), -1)
    cv2.add(frame, cv2.resize(light, SIZE), dst=frame)


def frames(work, models, plan):
    scenes = plan["scenes"]
    gradient = np.clip((Y - .69) * 2.5, 0, .75)
    vignette = 1 - .39 * ((X - .5) ** 2 + (Y - .5) ** 2)
    shade = cv2.resize(((1 - gradient) * vignette * 255).astype(np.uint8), SIZE)
    shade = cv2.cvtColor(shade, cv2.COLOR_GRAY2BGR)
    previous = None
    for i, scene in enumerate(scenes):
        start = scene["start"]
        end = scenes[i+1]["start"] if i+1 < len(scenes) else plan["duration"]
        plate = cv2.imread(str(work / "art" / f'{scene["art"]}.jpg'))
        if plate is None:
            raise ValueError("Missing scene artwork")
        captions = [(a, b, lettering(line, models / "sans.ttf")) for a, b, line in scene["timing"]]
        title_card = not captions
        if title_card:
            title = lettering(plan["title"], models / "title.ttf", True)
        opening_title = lettering(plan.get("title_hi", plan["title"]), models / "title.ttf", True) if i == 0 else None
        end_card = lettering("Epic Bharat Saga · सदस्यता लें", models / "title.ttf", True) if i == len(scenes) - 1 else None
        particles = np.random.default_rng(i).uniform((0, 0, 4), (320, 180, 19), (68, 3)).tolist()
        for n in range(round(start * FPS), round(end * FPS)):
            now = n / FPS
            t = max(0, now - start)
            progress = min(1, t / (end - start))
            frame = camera(plate, scene, i, t, progress)
            atmosphere(frame, scene["fx"], particles, t, progress)
            cv2.multiply(frame, shade, dst=frame, scale=1/255)
            if title_card:
                cv2.convertScaleAbs(frame, dst=frame, alpha=.57)
                overlay(frame, title, 355, min(1, t))
            if opening_title is not None and t < 1.8:
                overlay(frame, opening_title, 145, min(1, t / .3))
            if t < .38:
                if previous is None:
                    frame = cv2.convertScaleAbs(frame, alpha=t/.38)
                else:
                    cv2.addWeighted(previous, 1-t/.38, frame, t/.38, 0, dst=frame)
            if i == len(scenes)-1 and end - now < 1.25:
                frame = cv2.convertScaleAbs(frame, alpha=(end-now)/1.25)
            if end_card is not None and end - now < 2.5:
                overlay(frame, end_card, 640, min(1, (2.5 - (end - now)) / .35))
            for a, b, caption in captions:
                if a <= now < b:
                    overlay(frame, caption, 634)
            yield frame
        previous = frame


def render(work, models):
    plan = json.loads((work / "timeline.json").read_text())
    cmd = ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
           "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS), "-i", "pipe:0", "-i", str(work / "mix.wav"),
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(work / "movie.mp4")]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for frame in frames(work, models, plan):
            proc.stdin.write(frame)
    if proc.returncode:
        raise RuntimeError("Video encoding failed")


if __name__ == "__main__":
    render(Path(sys.argv[1]), Path(sys.argv[2]))
