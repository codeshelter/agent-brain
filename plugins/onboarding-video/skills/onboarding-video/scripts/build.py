#!/usr/bin/env python3
# Copyright 2026 Achmad Fienan Rahardianto
# SPDX-License-Identifier: Apache-2.0
"""Build a narrated onboarding video from a storyboard.

Owner defaults added 2026-12-14 (each can be switched back in the storyboard):
  * no presenter badge unless the storyboard has a "presenter" object;
  * cards and screenshot slides are static (only the fade from and to white); "still_zoom": true brings back the
    slow push-in;
  * archify flow colours: the moving dot and the line it draws (direction) are FLOW_COLOR, the box it arrives
    at (the target of the step) is TARGET_COLOR, and a legend at the bottom of every diagram names both;
    "flow_colors": false keeps archify's single-colour dot.

Modified 2026-12-07: adds the "walk" clip type (walk.py: pointer,
highlight, zoom-in and zoom-out per narrated step, presenter badge), a presenter badge on cards,
English and Indonesian SRT files muxed as soft subtitle tracks, and --work for a scratch folder.
Original: onboarding-video skill by Achmad Fienan Rahardianto, Apache-2.0 (LICENSE).

Narration is Kokoro-82M, diagram clips come from `archify story video`, cards and
screenshot slides are HTML rendered by headless Chrome, and ffmpeg joins it all.
Run with the Python of the TTS venv that setup_tts.sh creates.

usage: build.py <storyboard.json> [--tts-dir DIR] [--archify-dir DIR] [--chrome PATH] [--keep-work]
"""
import argparse, glob, html, json, math, os, re, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import walk

FLOW_COLOR, TARGET_COLOR = "#f59e0b", "#059669"  # direction (amber) and target step (green), see themed_archify

FPS, SR, LEAD, TAIL = 30, 24000, 0.4, 0.6
SPF = SR // FPS  # audio samples per video frame, exact at 24 kHz / 30 fps
DEFAULT_PALETTE = {"ink": "#1f2937", "muted": "#4b5563", "accent": "#2563eb", "soft": "#93c5fd", "tint": "#dbeafe", "background": "#ffffff"}


def run(*cmd, **kw):
    subprocess.run(cmd, check=True, **kw)


def find_chrome(explicit):
    cands = [explicit, os.environ.get("ARCHIFY_CHROME")]
    cands += sorted(glob.glob(os.path.expanduser("~/.cache/ms-playwright/chromium-*/chrome-linux*/chrome")), reverse=True)
    cands += [shutil.which(n) for n in ("google-chrome", "chromium", "chromium-browser", "chrome")]
    cands += ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
    for c in cands:
        if c and os.path.exists(c):
            return c
    sys.exit("No Chrome or Chromium found. Pass --chrome or set ARCHIFY_CHROME.")


def rgba(hex_, a):
    h = hex_.lstrip("#")
    return f"rgba({int(h[0:2], 16)}, {int(h[2:4], 16)}, {int(h[4:6], 16)}, {a})"


def themed_archify(src, dst, p, flow_colors=True):
    """Copy the archify skill and rewrite its classic light theme. archify ships fixed presets
    only, and the installed skill must stay untouched."""
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("node_modules", ".git"))
    if os.path.exists(f"{src}/node_modules"):
        os.symlink(os.path.abspath(f"{src}/node_modules"), f"{dst}/node_modules")
    block = f"""[data-theme="light"] {{
      color-scheme: light;
      --bg: {p['background']}; --grid: {p['tint']}; --canvas-dot: {p['tint']};
      --text: {p['ink']}; --text-muted: {p['muted']}; --text-dim: {p['soft']}; --text-faint: {p['muted']};
      --panel: {p['background']}; --panel-border: {p['tint']};
      --lane-fill: {rgba(p['tint'], 0.25)}; --lane-stroke: {p['soft']};
      --arrow: {p['muted']}; --arrow-emphasis: {p['accent']}; --arrow-security: {p['ink']}; --arrow-dashed: {p['muted']};
      --edge-label: var(--text-muted); --mask: {p['background']};
      --frontend-fill: {rgba(p['soft'], 0.22)}; --frontend-stroke: {p['muted']}; --reader-accent: {p['muted']};
      --backend-fill: {rgba(p['accent'], 0.16)}; --backend-stroke: {p['accent']};
      --database-fill: {rgba(p['tint'], 0.55)}; --database-stroke: {p['ink']};
      --cloud-fill: {rgba(p['soft'], 0.3)}; --cloud-stroke: {p['muted']};
      --security-fill: {rgba(p['tint'], 0.4)}; --security-stroke: {p['ink']};
      --messagebus-fill: {rgba(p['accent'], 0.24)}; --messagebus-stroke: {p['accent']};
      --external-fill: {rgba(p['tint'], 0.35)}; --external-stroke: {p['muted']};
      --toolbar-bg: rgba(255, 255, 255, 0.92); --toolbar-border: {p['tint']}; --toolbar-text: {p['ink']};
      --toolbar-hover: #ffffff; --toolbar-menu-bg: #ffffff;
    }}"""
    path = f"{dst}/assets/template.html"
    text, n = re.subn(r'\[data-theme="light"\] \{\n\s*color-scheme: light;.*?\n    \}', lambda m: block, open(path).read(), count=1, flags=re.S)
    if n != 1:
        sys.exit("Could not find archify's light theme block; its template changed. Read assets/template.html and update themed_archify().")
    open(path, "w").write(text)
    if flow_colors:
        patch_story_colors(f"{dst}/story/story-svg.mjs")


def patch_story_colors(path):
    """Give the story trace two colours so an audience can follow it: FLOW_COLOR for the direction of travel (a
    thicker dot plus the line it draws from source to destination) and TARGET_COLOR for the box it arrives at,
    held until the next hop. archify draws the dot in the same colour as everything else, so each edit below
    must match exactly once; a changed archify makes this fail loudly instead of rendering the old look."""
    s = open(path).read()

    def one(old, new):
        nonlocal s
        if s.count(old) != 1:
            sys.exit(f"archify story-svg.mjs changed; update patch_story_colors() (needs exactly one of: {old[:70]!r}, found {s.count(old)})")
        s = s.replace(old, new)

    one("function buildTraceTokenLayers(plan, parts, timeline, staticCss, duration, palette) {\n  const tokenMarkupByView = new Map();",
        "function buildTraceTokenLayers(plan, parts, timeline, staticCss, duration, palette) {\n  const tokenMarkupByView = new Map();\n"
        f"  const FLOW = '{FLOW_COLOR}', TARGET = '{TARGET_COLOR}';")
    one("    const hopCircles = [];\n    for (let i = 0; i < trace.edges.length; i += 1) {",
        "    const hopCircles = [];\n    const hopRings = [];\n    const hopFlows = [];\n    for (let i = 0; i < trace.edges.length; i += 1) {")
    one("""      hopCircles.push(`<circle id="${tokenId}" data-story-token="" cx="0" cy="0" r="5" fill="${palette.accent}" stroke="${palette.bg}" stroke-width="2" style="opacity:0"/>`);""",
        """      hopCircles.push(`<circle id="${tokenId}" data-story-token="" cx="0" cy="0" r="9" fill="${FLOW}" stroke="${palette.bg}" stroke-width="3" style="opacity:0"/>`);
      // direction: the line grows from source to destination while the dot travels, then stays until the next hop
      const flowId = `story-flow-${ti}-${i}`;
      // keep the line and the target lit until the narrated step ends, so the audience can still see them
      const stepEnd = (plan.steps.find((st) => st.at <= hopStart + 0.001 && hopStart < st.tEnd) || { tEnd: duration }).tEnd;
      const holdEnd = Math.max(hopMoveEnd + 0.3, stepEnd - 0.2);
      const ringEnd = nextStart !== null ? Math.max(nextStart, hopMoveEnd) : holdEnd;
      const gone = Math.min(duration, holdEnd + 0.4);
      const ringGone = Math.min(duration, ringEnd + 0.4);
      hopFlows.push(`<path id="${flowId}" d="${escapeXml(route.d)}" pathLength="1" fill="none" stroke="${FLOW}" stroke-width="5" stroke-linecap="round" style="opacity:0;stroke-dasharray:1;stroke-dashoffset:1"/>`);
      timeline.add(`#${flowId}`, 'opacity', [{ t: 0, styleText: 'opacity:0' }, { t: hopStart, styleText: 'opacity:1' }, { t: holdEnd, styleText: 'opacity:1' }, { t: gone, styleText: 'opacity:0' }, { t: duration, styleText: 'opacity:0' }]);
      timeline.add(`#${flowId}`, 'dash', [{ t: 0, styleText: 'stroke-dasharray:1;stroke-dashoffset:1' }, { t: hopStart, styleText: 'stroke-dasharray:1;stroke-dashoffset:1' }, { t: hopMoveEnd, styleText: 'stroke-dasharray:1;stroke-dashoffset:0' }, { t: duration, styleText: 'stroke-dasharray:1;stroke-dashoffset:0' }]);
      // target: the destination box lights up when the dot arrives
      const toNode = part.nodes.find((n) => n.id === route.to);
      if (toNode && Number.isFinite(toNode.x)) {
        const ringId = `story-target-${ti}-${i}`;
        hopRings.push(`<rect id="${ringId}" x="${toNode.x - 7}" y="${toNode.y - 7}" width="${toNode.width + 14}" height="${toNode.height + 14}" rx="14" fill="${TARGET}" fill-opacity="0.16" stroke="${TARGET}" stroke-width="5" style="opacity:0"/>`);
        timeline.add(`#${ringId}`, 'opacity', [{ t: 0, styleText: 'opacity:0' }, { t: Math.max(0, hopMoveEnd - 0.35), styleText: 'opacity:0' }, { t: hopMoveEnd, styleText: 'opacity:1' }, { t: ringEnd, styleText: 'opacity:1' }, { t: ringGone, styleText: 'opacity:0' }, { t: duration, styleText: 'opacity:0' }]);
      }""")
    one("    tokenMarkupByView.set(trace.view, (tokenMarkupByView.get(trace.view) || '') + hopCircles.join(''));",
        "    tokenMarkupByView.set(trace.view, (tokenMarkupByView.get(trace.view) || '') + hopRings.join('') + hopFlows.join('') + hopCircles.join(''));")
    # legend in the strip under the diagram viewport (canvas 960x560, viewport ends at y=544)
    legend = ('<g data-story-layer="legend">'
              f'<circle cx="34" cy="552" r="5" fill="{FLOW_COLOR}"/><text x="45" y="555.5" font-size="10" font-weight="600" fill="{FLOW_COLOR}">Orange dot and line: direction of the data</text>'
              f'<rect x="330" y="546" width="16" height="12" rx="3" fill="{TARGET_COLOR}" fill-opacity="0.2" stroke="{TARGET_COLOR}" stroke-width="2"/>'
              f'<text x="353" y="555.5" font-size="10" font-weight="600" fill="{TARGET_COLOR}">Green box: where the data arrives (current step)</text></g>')
    one("    + `${metadata}</svg>\\n`;", "    + `" + legend + "${metadata}</svg>\\n`;")
    open(path, "w").write(s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("storyboard")
    ap.add_argument("--tts-dir", default=os.environ.get("ONBOARDING_TTS_DIR", os.path.expanduser("~/.claude/cache/onboarding-video/tts")))
    ap.add_argument("--archify-dir", default=os.path.expanduser("~/.claude/skills/archify"))
    ap.add_argument("--chrome")
    ap.add_argument("--keep-work", action="store_true")
    ap.add_argument("--work", help="scratch folder (default <storyboard dir>/work)")
    args = ap.parse_args()

    base = os.path.dirname(os.path.abspath(args.storyboard))
    board = json.load(open(args.storyboard))
    clips = board["clips"]
    pal = {**DEFAULT_PALETTE, **board.get("palette", {})}
    images = os.path.join(base, board.get("images", "."))
    views = board.get("views", {})
    out_path = os.path.join(base, board.get("output", "onboarding.mp4"))
    W = os.path.abspath(args.work) if args.work else os.path.join(base, "work")
    targets = json.load(open(os.path.join(base, board["targets"]))) if board.get("targets") else {}
    chrome = find_chrome(args.chrome)
    if not shutil.which("ffmpeg"):  # fall back to the ffmpeg binary that imageio-ffmpeg ships
        import imageio_ffmpeg
        os.makedirs(f"{W}/bin", exist_ok=True)
        if not os.path.exists(f"{W}/bin/ffmpeg"):
            os.symlink(imageio_ffmpeg.get_ffmpeg_exe(), f"{W}/bin/ffmpeg")
        os.environ["PATH"] = f"{W}/bin:" + os.environ["PATH"]

    # fail before the slow work
    for n, c in enumerate(clips):
        if c["type"] == "walk":
            c["say"] = " ".join(s["say"] for s in c["steps"])
            for s in c["steps"]:
                assert any(os.path.exists(f"{images}/{s['img']}.{e}") for e in ("jpg", "png")), f"missing screenshot {s['img']}"
                assert s["target"] in targets, f"clip {n}: no target {s['target']}"
        assert c.get("say"), f"clip {n} has no narration"
        assert c["type"] in ("card", "diagram", "shot", "walk"), f"clip {n}: unknown type {c['type']}"
        for i in c.get("imgs", []):
            assert os.path.exists(f"{images}/{i['img']}"), f"missing screenshot {i['img']}"
        if c["type"] == "diagram":
            assert c["view"] in views, f"clip {n}: view {c['view']} is not declared in views"
    for v in views.values():
        assert os.path.exists(os.path.join(base, v["input"])), f"missing diagram {v['input']}"
    os.makedirs(W, exist_ok=True)

    # 1. narration: one padded track per clip, snapped to a 0.1 s grid because archify
    #    compares step times as decimals and rejects 1/30 s remainders
    import numpy as np, soundfile as sf
    from kokoro_onnx import Kokoro
    kokoro = Kokoro(f"{args.tts_dir}/kokoro-v1.0.onnx", f"{args.tts_dir}/voices-v1.0.bin")
    def tts(text):
        wav, sr = kokoro.create(text, voice=board.get("voice", "af_heart"), speed=board.get("speed", 1.0), lang=board.get("lang", "en-us"))
        assert sr == SR
        return wav
    for c in clips:
        if c["type"] == "walk":
            c["audio"], c["frames"] = walk.narrate(c, tts, LEAD, TAIL, SR)
            continue
        wav, sr = kokoro.create(c["say"], voice=board.get("voice", "af_heart"), speed=board.get("speed", 1.0), lang=board.get("lang", "en-us"))
        assert sr == SR
        c["frames"] = math.ceil((LEAD + len(wav) / SR + TAIL) * 10) * 3
        c["audio"] = np.zeros(c["frames"] * SPF, np.float32)
        c["audio"][int(LEAD * SR):int(LEAD * SR) + len(wav)] = wav

    # 2. one archify story per view, its steps timed to the narration
    if views:
        archify = f"{W}/archify"
        themed_archify(args.archify_dir, archify, pal, board.get("flow_colors", True))
    for vid, view in views.items():
        steps, at = [], 0
        for c in clips:
            if c.get("view") != vid or c["type"] != "diagram":
                continue
            step = {k: c[k] for k in ("title", "body", "badge", "focus", "trace") if k in c}
            step.update(view=vid, at=round(at / FPS, 1), duration=round(c["frames"] / FPS, 1))
            c["start"] = at
            at += c["frames"]
            steps.append(step)
        if not steps:
            continue
        assert len(steps) <= 16 and at / FPS <= 180, f"view {vid}: archify allows 16 steps and 180 s per story; split it into two views"
        shutil.copy(os.path.join(base, view["input"]), f"{W}/{vid}.diagram.json")
        spec = {"schema_version": 1, "title": board.get("title", "Onboarding"), "theme": "light", "preset": "classic", "loop": False,
                "duration": round(at / FPS, 1), "views": [{"id": vid, "type": view["type"], "input": f"{vid}.diagram.json"}], "steps": steps}
        json.dump(spec, open(f"{W}/{vid}.json", "w"), indent=1)
        r = subprocess.run(["node", f"{archify}/bin/archify.mjs", "story", "video", f"{W}/{vid}.json", f"{W}/{vid}.mp4", "--fps", str(FPS), "--json"],
                           env={**os.environ, "ARCHIFY_CHROME": chrome}, capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"archify rejected view {vid}:\n{r.stdout[-2000:]}{r.stderr[-1000:]}")

    # 3. slides: HTML rendered to PNG by headless Chrome
    css = f"""
*{{box-sizing:border-box;margin:0}} body{{width:1920px;height:1080px;background:{pal['background']};color:{pal['ink']};font-family:'DejaVu Sans','Segoe UI',Helvetica,Arial,sans-serif;overflow:hidden}}
.band{{position:absolute;left:0;top:0;width:100%;height:14px;display:flex}}.band i{{flex:1}}
.shot{{padding:44px 72px 0}}.label{{font-size:22px;font-weight:700;color:{pal['accent']};letter-spacing:.02em}}
.shot h1{{font-size:44px;margin-top:6px}}.frame{{margin:26px auto 0;width:1280px;height:800px;border:2px solid {pal['tint']};border-radius:12px;overflow:hidden;box-shadow:0 20px 60px {rgba(pal['ink'], 0.18)}}}
.frame img{{width:100%;height:100%;object-fit:contain;display:block}}.cap{{text-align:center;font-size:26px;color:{pal['muted']};margin-top:22px}}
.card{{height:100%;display:flex;flex-direction:column;justify-content:center;padding:0 160px}}
.card .label{{font-size:30px}}.card h1{{font-size:120px;line-height:1.05;margin-top:10px}}.card h2{{font-size:52px;color:{pal['muted']};font-weight:400;margin-top:12px}}
.card .rule{{width:200px;height:8px;background:{pal['accent']};border-radius:4px;margin:44px 0 36px}}.card p{{font-size:36px;color:{pal['muted']};line-height:1.6}}
.card.section h1,.card.closing h1{{font-size:96px}}.card.closing p:before{{content:'';display:inline-block;width:14px;height:14px;border-radius:50%;background:{pal['soft']};margin-right:22px;vertical-align:middle}}
.corner{{position:absolute;right:0;bottom:0;width:520px;height:520px;background:radial-gradient(circle at 100% 100%,{pal['tint']} 0,{pal['tint']} 38%,{rgba(pal['tint'], 0.45)} 38%,{rgba(pal['tint'], 0.45)} 62%,transparent 62%)}}
"""
    # card decoration: the quarter circle in the corner (default), or one wide, tall chevron on the right,
    # in the palette's optional "card" colour (default accent), which the card's heading takes too
    if board.get("decoration", "corner") == "chevrons":
        col = pal.get("card", pal["accent"])
        decor = (f'<style>.card h1{{color:{col}}}</style>'
                 '<svg style="position:absolute;right:0;top:0;z-index:-1" width="600" height="1080" viewBox="0 0 600 1080">'
                 f'<polygon points="0,0 400,0 600,540 400,1080 0,1080 200,540" fill="{col}"/></svg>')
    else:
        decor = '<div class="corner"></div>'
    # The presenter badge is opt-in: a storyboard without "presenter" has none.
    plate = walk.make_plate(chrome, W, board["presenter"]) if board.get("presenter") else None
    if plate:
        decor += f'<img src="file://{plate}" style="position:absolute;left:24px;bottom:34px">'
    band = '<div class="band">' + "".join(f'<i style="background:{pal[k]}"></i>' for k in ("ink", "muted", "accent", "soft", "tint")) + "</div>"
    e = html.escape

    def slide(name, body):
        path = f"{W}/{name}"
        open(path + ".html", "w").write(f"<!DOCTYPE html><meta charset=utf-8><style>{css}</style>{band}{body}")
        run(chrome, "--headless", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--window-size=1920,1080",
            f"--screenshot={path}.png", f"file://{path}.html", stderr=subprocess.DEVNULL)
        return path + ".png"

    # Every clip is encoded TV-range bt709. Mixed ranges survive a concat and turn white backgrounds grey.
    enc = ["-c:v", "libx264", "-crf", "18", "-color_range", "tv", "-colorspace", "bt709", "-r", str(FPS)]

    def still(png, frames, out):  # a static page with a fade from and to the background; no camera movement
        if board.get("still_zoom"):  # opt-in: slow push-in, as the original skill did
            scale = (f"scale=3840:2160:out_range=tv:out_color_matrix=bt709,format=yuv420p,"
                     f"zoompan=z='1+0.035*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1920x1080:fps={FPS},")
            rate = ["-frames:v", str(frames)]
        else:
            scale = "scale=1920:1080:out_range=tv:out_color_matrix=bt709,format=yuv420p,"
            rate = ["-r", str(FPS), "-frames:v", str(frames)]
        run("ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", png, "-vf",
            f"{scale}fade=t=in:st=0:d=0.3:c=white,fade=t=out:st={frames / FPS - 0.3}:d=0.3:c=white,format=yuv420p",
            *rate, *enc, out)

    # 4. one video file per clip, each exactly as long as its narration track
    parts = []
    for n, c in enumerate(clips):
        out = f"{W}/clip{n:02d}.mp4"
        if c["type"] == "diagram":
            run("ffmpeg", "-v", "error", "-y", "-i", f"{W}/{c['view']}.mp4", "-vf",
                f"trim=start_frame={c['start']}:end_frame={c['start'] + c['frames']},setpts=PTS-STARTPTS,scale=out_range=tv:out_color_matrix=bt709,format=yuv420p",
                "-frames:v", str(c["frames"]), *enc, out)
            parts.append(out)
        elif c["type"] == "card":
            kind = c.get("kind", "section")
            label = f'<div class="label">{e(c["label"])}</div>' if "label" in c else ""
            sub = f'<h2>{e(c["sub"])}</h2>' if "sub" in c else ""
            body = (f'{decor}<div class="card {kind}">{label}<h1>{e(c["heading"])}</h1>{sub}<div class="rule"></div>'
                    + "".join(f"<p>{e(l)}</p>" for l in c.get("lines", [])) + "</div>")
            still(slide(f"clip{n:02d}", body), c["frames"], out)
            parts.append(out)
        elif c["type"] == "walk":
            walk.render(c, images, targets, plate, c["frames"], out, enc)
            parts.append(out)
        else:  # shot: its screenshots share the narration evenly
            k = len(c["imgs"])
            each = [c["frames"] // k + (1 if i < c["frames"] % k else 0) for i in range(k)]
            for i, (img, frames) in enumerate(zip(c["imgs"], each)):
                label = f'<div class="label">{e(c["label"])}</div>' if "label" in c else ""
                body = (f'<div class="shot">{label}<h1>{e(c["title"])}</h1><div class="frame"><img src="file://{os.path.abspath(images)}/{img["img"]}"></div>'
                        f'<div class="cap">{e(img.get("caption", ""))}</div></div>')
                o = f"{W}/clip{n:02d}_{i}.mp4"
                still(slide(f"clip{n:02d}_{i}", body), frames, o)
                parts.append(o)

    # chapters: a clip with "chapter" starts one. Players list them as bookmarks; the same list is written beside the video
    marks, at = [], 0
    for c in clips:
        if "chapter" in c:
            marks.append((at / FPS, c["chapter"]))
        at += c["frames"]
    esc = lambda s: re.sub(r"([=;#\\])", r"\\\1", s)
    ends = [m[0] for m in marks[1:]] + [at / FPS]
    open(f"{W}/chapters.txt", "w").write(";FFMETADATA1\n" + "".join(
        f"[CHAPTER]\nTIMEBASE=1/1000\nSTART={int(s * 1000)}\nEND={int(e * 1000)}\ntitle={esc(name)}\n" for (s, name), e in zip(marks, ends)))
    open(os.path.splitext(out_path)[0] + ".chapters.txt", "w").write("".join(f"{int(s) // 60}:{int(s) % 60:02d} {name}\n" for s, name in marks))

    # 5. join, compress and add the narration
    open(f"{W}/list.txt", "w").write("".join(f"file '{p}'\n" for p in parts))
    sf.write(f"{W}/narration.wav", np.concatenate([c["audio"] for c in clips]), SR)
    run("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{W}/list.txt", "-i", f"{W}/narration.wav", "-i", f"{W}/chapters.txt", "-map_chapters", "2",
        "-c:v", "libx264", "-crf", str(board.get("crf", 24)), "-preset", "slow", "-pix_fmt", "yuv420p", "-color_range", "tv", "-colorspace", "bt709",
        "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out_path)

    # subtitles: English (real spellings) plus the languages in "extra_subtitles" (default: Indonesian), written
    # beside the video and muxed as soft tracks. Each extra language is {"say": <clip field>, "suffix": "fr",
    # "lang": "fra"} (lang is the ISO 639-2 code the player shows); a clip without that field falls back to English.
    stem = os.path.splitext(out_path)[0]
    extra = board.get("extra_subtitles") or [{"say": "say_id", "suffix": "id", "lang": "ind"}]
    tracks = [(stem + ".en.srt", "eng")]
    walk.write_srt(tracks[0][0], walk.cues(clips, "say", board.get("subtitle_spelling", {}), LEAD, TAIL))
    for e in extra:
        path = f"{stem}.{e['suffix']}.srt"
        walk.write_srt(path, walk.cues(clips, e["say"], {}, LEAD, TAIL))
        tracks.append((path, e["lang"]))
    tmp = f"{W}/with-subs.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", out_path]
    for path, _ in tracks:
        cmd += ["-i", path]
    cmd += ["-map", "0:v", "-map", "0:a"]
    for i in range(len(tracks)):
        cmd += ["-map", str(i + 1)]
    cmd += ["-map_chapters", "0", "-c:v", "copy", "-c:a", "copy", "-c:s", "mov_text"]
    for i, (_, lang) in enumerate(tracks):
        cmd += [f"-metadata:s:s:{i}", f"language={lang}"]
    run(*cmd, "-movflags", "+faststart", tmp, stdin=subprocess.DEVNULL)
    shutil.move(tmp, out_path)

    timeline, at = [], 0
    for n, c in enumerate(clips):
        timeline.append({"clip": n, "type": c["type"], "start": round(at / FPS, 1), "seconds": round(c["frames"] / FPS, 1), "title": c.get("title", c.get("heading"))})
        at += c["frames"]
    json.dump(timeline, open(os.path.splitext(out_path)[0] + ".timeline.json", "w"), indent=1)
    if not args.keep_work:
        shutil.rmtree(W)
    print(json.dumps({"output": out_path, "seconds": round(at / FPS, 1), "clips": len(clips), "megabytes": round(os.path.getsize(out_path) / 1e6, 1)}))


if __name__ == "__main__":
    main()
