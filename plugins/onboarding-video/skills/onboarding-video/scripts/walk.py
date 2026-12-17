"""Walkthrough clips for build.py: a screenshot tour with a pointer, highlight, zoom-in and zoom-out.

The onboarding-video skill shows each screenshot as a still with a slow push-in. The owner asked that
every narrated step shows what is selected: the pointer moves to it, it is highlighted (hover) or
clicked/selected (ripple), the camera zooms in on it, and zooms back out before the screen changes.
An optional presenter badge sits bottom-left with a speaking indicator.

Screens are 3840x2160 captures; targets are boxes in 1920x1080 page coordinates (see references/capture-example.py).
"""
import html
import math
import os
import subprocess

from PIL import Image, ImageDraw

FPS = 30
FULL = (960.0, 540.0, 1.0)
CURSOR = [(0, 0), (0, 30), (8, 23), (14, 36), (19, 34), (13, 21), (23, 21)]
HL = (217, 119, 6)  # highlight, the palette accent

AVATAR = """<svg xmlns='http://www.w3.org/2000/svg' width='92' height='92' viewBox='0 0 92 92'><defs><clipPath id='c'><circle cx='46' cy='46' r='44'/></clipPath></defs><circle cx='46' cy='46' r='44' fill='#3b4cb8'/><g clip-path='url(#c)'><path d='M12 96c0-22 15-32 34-32s34 10 34 32z' fill='#1d2a5c'/><path d='M38 62h16v10l-8 7-8-7z' fill='#e9b78f'/><path d='M40 70l6 6 6-6 3 4-9 14-9-14z' fill='#fff'/><circle cx='46' cy='42' r='18' fill='#f1c7a1'/><path d='M27 40c0-14 9-21 19-21s19 7 19 20c-4-7-10-10-19-10s-15 4-19 11z' fill='#2b2b33'/><circle cx='39' cy='44' r='1.8' fill='#2b2b33'/><circle cx='53' cy='44' r='1.8' fill='#2b2b33'/><path d='M40 51q6 5 12 0' stroke='#9a5b3c' stroke-width='2' fill='none' stroke-linecap='round'/><path d='M26 44a20 20 0 0 1 40 0' stroke='#f59e0b' stroke-width='3.5' fill='none'/><rect x='22' y='41' width='7' height='13' rx='3.5' fill='#f59e0b'/><rect x='63' y='41' width='7' height='13' rx='3.5' fill='#f59e0b'/><path d='M66 54q0 9-13 9' stroke='#f59e0b' stroke-width='2.5' fill='none'/><circle cx='52' cy='63' r='2.5' fill='#f59e0b'/></g><circle cx='46' cy='46' r='44' fill='none' stroke='#fff' stroke-width='3'/></svg>"""


def make_plate(chrome, work, presenter):
    """Render the presenter badge once, as a transparent PNG (trimmed)."""
    path = f"{work}/plate"
    name, role = html.escape(presenter.get("name", "Presenter")), html.escape(presenter.get("role", ""))
    open(path + ".html", "w").write(
        "<!DOCTYPE html><meta charset=utf-8><body style='margin:0;background:transparent;font-family:DejaVu Sans,Arial,sans-serif'>"
        "<div style='display:inline-flex;align-items:center;gap:14px;margin:6px;padding:8px 86px 8px 8px;border-radius:60px;"
        f"background:rgba(17,24,56,.92);box-shadow:0 4px 14px rgba(0,0,0,.35)'>{AVATAR}<div><div style='color:#fff;font-size:26px;font-weight:700'>{name}</div>"
        f"<div style='color:#c7cffb;font-size:17px;margin-top:2px'>{role}</div></div></div></body>")
    subprocess.run([chrome, "--headless", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--window-size=520,130",
                    "--default-background-color=00000000", f"--screenshot={path}.png", f"file://{path}.html"],
                   check=True, stderr=subprocess.DEVNULL)
    im = Image.open(path + ".png").convert("RGBA")
    im = im.crop(im.getbbox())
    im.save(path + ".png")
    return path + ".png"


def narrate(c, tts, LEAD, TAIL, SR):
    """Speak every step; returns (audio float32 array, frames). Sets t0/d on each step (seconds, clip-local)."""
    import numpy as np
    parts, pos = [np.zeros(int(LEAD * SR), np.float32)], LEAD
    steps = c["steps"]
    for i, s in enumerate(steps):
        wav = tts(s["say"])
        s["t0"], s["d"] = pos, len(wav) / SR
        last = i == len(steps) - 1
        change = last or steps[i + 1]["img"] != s["img"]
        gap = (TAIL + 0.5) if last else (0.95 if change else 0.45)
        s["change"] = change
        parts += [wav.astype(np.float32), np.zeros(int(gap * SR), np.float32)]
        pos += s["d"] + gap
    frames = math.ceil(pos * 10) * 3
    audio = np.zeros(frames * (SR // FPS), np.float32)
    a = np.concatenate(parts)
    audio[:len(a)] = a[:len(audio)]
    for i, s in enumerate(steps):
        s["slot"] = (steps[i + 1]["t0"] if i + 1 < len(steps) else frames / FPS) - s["t0"]
    return audio, frames


def _cam_for(b):
    if not b:
        return FULL
    z = min(1920 * 0.55 / max(b[2], 1), 1080 * 0.55 / max(b[3], 1))
    z = max(1.0, min(2.3, z))
    if z < 1.12:
        return FULL
    w, h = 1920 / z, 1080 / z
    cx = min(max(b[0] + b[2] / 2, w / 2), 1920 - w / 2)
    cy = min(max(b[1] + b[3] / 2, h / 2), 1080 - h / 2)
    return (cx, cy, z)


def _ease(a, b, u):
    u = max(0.0, min(1.0, u))
    u = u * u * (3 - 2 * u)
    return tuple(x + (y - x) * u for x, y in zip(a, b))


def render(c, images, targets, plate_path, frames, out, enc, ffmpeg="ffmpeg"):
    steps = c["steps"]
    cache = {}

    def img(n):
        if n not in cache:
            for ext in ("jpg", "png"):
                p = f"{images}/{n}.{ext}"
                if os.path.exists(p):
                    im = Image.open(p).convert("RGB")
                    cache[n] = im if im.size == (3840, 2160) else im.resize((3840, 2160), Image.LANCZOS)
                    break
        return cache[n]

    prev_cam, prev_pt = FULL, (1500.0, 900.0)
    for j, s in enumerate(steps):
        s["box"] = targets.get(s.get("target")) if s.get("target") else None
        assert s["box"] or not s.get("target"), f"no target box for {s.get('target')}"
        s["cam0"] = prev_cam if (j > 0 and steps[j - 1]["img"] == s["img"]) else FULL
        s["cam1"] = _cam_for(s["box"])
        b = s["box"]
        s["pt0"] = prev_pt
        s["pt1"] = (b[0] + min(b[2] * 0.62, b[2] - 6), b[1] + min(b[3] * 0.62, b[3] - 4)) if b else prev_pt
        prev_cam = FULL if s["change"] else s["cam1"]
        prev_pt = s["pt1"]

    plate = Image.open(plate_path).convert("RGBA") if plate_path else None  # no presenter badge when None
    total = frames / FPS

    def frame(tt):
        j = 0
        while j < len(steps) - 1 and tt >= steps[j + 1]["t0"]:
            j += 1
        s = steps[j]
        u = max(0.0, tt - s["t0"])
        cam = _ease(s["cam0"], s["cam1"], (u - 0.2) / 0.8)
        a_h = max(0.0, min(1.0, (u - 0.45) / 0.4)) if s["box"] else 0.0
        if s["change"]:  # zoom back out before the screen changes or the clip ends
            o = (u - (s["slot"] - 0.75)) / 0.6
            if o > 0:
                cam = _ease(s["cam1"], FULL, o)
                a_h *= max(0.0, 1 - o * 1.6)
        cx, cy, z = cam
        w, h = 1920 / z, 1080 / z
        x0 = min(max(cx - w / 2, 0.0), 1920 - w)  # an eased camera can drift past an edge
        y0 = min(max(cy - h / 2, 0.0), 1080 - h)
        fr = img(s["img"]).resize((1920, 1080), Image.BILINEAR, box=(x0 * 2, y0 * 2, (x0 + w) * 2, (y0 + h) * 2))
        if j > 0 and steps[j - 1]["img"] != s["img"] and u < 0.3:
            fr = Image.blend(img(steps[j - 1]["img"]).resize((1920, 1080), Image.BILINEAR), fr, u / 0.3)

        def tx(x, y):
            return ((x - x0) * z, (y - y0) * z)

        ov = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        if s["box"] and a_h > 0:
            b, p = s["box"], 7
            ax, ay = tx(b[0] - p, b[1] - p)
            bx, by = tx(b[0] + b[2] + p, b[1] + b[3] + p)
            d.rectangle((0, 0, 1920, 1080), fill=(8, 12, 34, int(70 * a_h)))
            d.rounded_rectangle((ax, ay, bx, by), radius=10 * z ** 0.5, fill=(0, 0, 0, 0))
            pulse = 0.75 + 0.25 * math.sin(tt * 5)
            d.rounded_rectangle((ax - 5, ay - 5, bx + 5, by + 5), radius=12 * z ** 0.5, outline=HL + (int(90 * a_h * pulse),), width=6)
            d.rounded_rectangle((ax, ay, bx, by), radius=10 * z ** 0.5, outline=HL + (int(255 * a_h),), width=4)
            if s.get("action") == "select":  # a selected item keeps a soft fill
                d.rounded_rectangle((ax, ay, bx, by), radius=10 * z ** 0.5, fill=HL + (int(28 * a_h),))
        pw = _ease(s["pt0"], s["pt1"], (u - 0.15) / 0.8)
        px, py = tx(*pw)
        r = (u - 1.0) / 0.45
        if s["box"] and s.get("action") in ("click", "select") and 0 < r < 1:  # click ripple
            d.ellipse((px - 10 - 26 * r, py - 10 - 26 * r, px + 10 + 26 * r, py + 10 + 26 * r), outline=HL + (int(230 * (1 - r)),), width=4)
        sc = 1.25
        pts = [(px + a * sc, py + b_ * sc) for a, b_ in CURSOR]
        d.polygon([(x + 2, y + 3) for x, y in pts], fill=(0, 0, 0, 90))
        d.polygon(pts, fill=(255, 255, 255, 255), outline=(20, 20, 30, 255))
        fr = Image.alpha_composite(fr.convert("RGBA"), ov)
        if plate:
            X, Y = 24, 1080 - plate.height - 34
            fr.alpha_composite(plate, (X, Y))
            speaking = 0 <= tt - s["t0"] <= s["d"]
            d2 = ImageDraw.Draw(fr)
            for q in range(5):
                hh = 6 + (22 * abs(math.sin(tt * 9 + q * 1.7)) if speaking else 0)
                xx, yy = X + plate.width - 74 + q * 10, Y + plate.height / 2
                d2.rounded_rectangle((xx, yy - hh / 2, xx + 5, yy + hh / 2), radius=2, fill=(245, 158, 11, 255))
        fr = fr.convert("RGB")
        f = min(1.0, tt / 0.3, (total - tt) / 0.3)  # fade from and to white, like the skill's stills
        if f < 1:
            fr = Image.blend(Image.new("RGB", (1920, 1080), "white"), fr, max(0.0, f))
        return fr

    pr = subprocess.Popen([ffmpeg, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1920x1080", "-r", str(FPS), "-i", "-",
                           "-vf", "scale=out_range=tv:out_color_matrix=bt709,format=yuv420p", "-frames:v", str(frames), *enc, out],
                          stdin=subprocess.PIPE)
    for f in range(frames):
        pr.stdin.write(frame(f / FPS).tobytes())
    pr.stdin.close()
    assert pr.wait() == 0, f"ffmpeg failed for {out}"


# ---- subtitles: exact step timings for walks, sentence split by length for cards and diagrams
import re


def _sentences(t):
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+", t.strip()) if x.strip()]


def _ts(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def cues(clips, key, spelling, LEAD, TAIL, FPS_=FPS):
    out, at = [], 0.0
    for c in clips:
        if c["type"] == "walk":
            spans = [(at + s["t0"], s["d"], s.get(key) or s["say"]) for s in c["steps"]]
        else:
            spans = [(at + LEAD, c["frames"] / FPS_ - LEAD - TAIL, c.get(key) or c["say"])]
        for t0, dur, text in spans:
            if key == "say":
                for a, b in spelling.items():
                    text = text.replace(a, b)
            ss = _sentences(text)
            n = sum(len(x) for x in ss) or 1
            t = t0
            for x in ss:
                d = dur * len(x) / n
                out.append((t, t + d - 0.05, x))
                t += d
        at += c["frames"] / FPS_
    return out


def write_srt(path, cs):
    open(path, "w").write("\n".join(f"{i + 1}\n{_ts(a)} --> {_ts(b)}\n{t}\n" for i, (a, b, t) in enumerate(cs)))
