---
name: onboarding-video
description: Build a narrated onboarding, product-tour or "what's new" release video (1080p MP4) for any application, from its docs, changelog and screenshots. Combines a title screen, section cards, animated archify diagrams with camera focus, real UI screenshots as a walkthrough, a closing screen, and Kokoro-82M text-to-speech narration, all in a brand palette. Use this whenever the user asks for an onboarding video, feature walkthrough video, product intro, release or version highlights video, demo reel, or a narrated explainer of an app, even if they only say "make a video introducing X" or "video of what's new in 2.0". Requires the companion archify skill for diagram clips.
---

# Onboarding video

Produces one MP4 from a `storyboard.json`: narration first, then every visual is cut to the length of its narration. `scripts/build.py` does the deterministic work; your job is the research, the storyboard, the screenshots and the review.

## House defaults (apply to every project unless the user says otherwise)

These are the owner's standing rules. They override the generic choices further down.

- **Walkthrough, not stills.** Show screens with `walk` clips (`scripts/walk.py`), never `shot` clips. Each narrated step names a `target` box. The pointer moves to it and the box is highlighted (`hover`), or gets a click ripple (`click`) or a kept soft fill (`select`). The camera zooms in on it, then zooms back out before the screen changes and at the end of the clip.
- **No presenter badge by default (changed 2026-12-14).** The owner had the badge removed, so a storyboard without a `presenter` object shows none. Add `"presenter": {"name": "<Name>", "role": "<Product> support specialist"}` only when asked: the badge then sits bottom-left on cards and walks with a speaking indicator, and the narration speaks in the first person.
- **Voice.** Default for a technical audience: calm male voice at normal speed, `"voice": "bm_george", "lang": "en-gb", "speed": 1.0`. When the owner asks for a cheerful, easy video for end users, use `"voice": "af_heart", "lang": "en-us", "speed": 1.08` and short, friendly sentences. Kokoro runs locally on the CPU, so nothing goes online.
- **Still pages do not move (2026-12-14).** Cards and screenshot slides are static, with only the fade from and to white; the old slow push-in is off. `"still_zoom": true` brings it back. Walk clips still zoom to their target, because that is the point of a walk.
- **Diagram flow uses two colours (2026-12-14).** In every archify story step the moving dot and the line it draws are orange (direction of travel), and the box it arrives at is outlined green (the target of the current step), with a legend at the bottom of the frame. `"flow_colors": false` keeps archify's single colour. The colours are `FLOW_COLOR` and `TARGET_COLOR` in `scripts/build.py`. `patch_story_colors()` edits a private copy of archify's story code and stops with an error if archify changed, instead of rendering the old look.
- **Show real generated documents when the video is about them.** Compose pages of the real output (PDF to image) into the 3840x2160 screens a walk moves over, and find each highlight box from text printed on the page (PyMuPDF `search_for`), not from pixel guesses, so a renamed heading fails loudly. Blur personal names in the page before it is placed. Check every number you narrate against the pages.
- **Subtitles.** English and Indonesian. Give every clip and every walk step a `say_id` (Indonesian). The build writes `<output>.en.srt` and `<output>.id.srt` and muxes both as soft tracks. For more languages (French, for example) list them in `extra_subtitles` with a `say_fr`-style field on every clip and step; see `references/storyboard.md`. Say in the handoff that a native speaker has not reviewed the Indonesian.
- **Real data never readable.** Capture from the live app only with credentials passed in environment variables, never printed or stored. Blur in the page before the screenshot: inject CSS `filter: blur()` on ticket keys, titles, people, descriptions, comments and the signed-in user's name (`BLUR_WORDS`). No raw capture may contain readable data. See `references/capture-example.py`. Look at every capture.
- **Scope rules from the owner.** Blur and leave out menu items for features the owner says are not public. Blur controls that are being removed, and narrate the behaviour that replaces them. Say in the handoff which release the narration describes.
- **No real hostnames, IPs or passwords** in committed scripts, storyboards or frames. Read the app URL from `PORTAL_URL` or an equivalent.
- **Work durably.** Keep the storyboard, diagram, captures, scripts and output in the project under `docs/onboarding/video/`, and put only heavy scratch work in `--work <tmp dir>`. Commit as you go.
- **Size.** Aim for 4 to 6 minutes and under 20 MB (`crf` 26 to 28).
- **Journey pages.** When asked for a "journey", build archify workflow pages (one overview plus drill-down pages) under `docs/onboarding/journey/`. They must follow the same scope rules as the video.

Build command with these defaults:

```bash
<tts>/venv/bin/python <skill>/scripts/build.py <folder>/storyboard.json --work /tmp/<slug>-work --chrome <chromium>
```

`<tts>` defaults to `~/.claude/cache/onboarding-video/tts` (env `ONBOARDING_TTS_DIR`). The archify skill defaults to `~/.claude/skills/archify`. When no ffmpeg is on PATH, the build uses the one imageio-ffmpeg ships. Run archify with `ARCHIFY_UPDATE_CHECK_DISABLED=1`.

A formal video has this shape, and users expect it without asking:

1. Title card
2. Section card, then per feature: a diagram step (the concept) followed by screenshots (what it looks like in the app)
3. A second section for what is new in the release, same pattern, kept separate from the existing features
4. A "get started" screenshot and a closing card

## 1. Research before writing anything

- **Pin the version.** Read the changelog and the version file (`package.json`, `wails.json`, `pyproject.toml`, tags). If the version the user named does not match the current release, or matches a sibling app in a monorepo, say which one you are using and why. A wrong version wastes the whole render.
- **Take claims from the docs and changelog only.** Every narrated sentence should be traceable to a line you read. Do not embellish.
- **Inventory screenshots.** List the docs image folder and map one or more images to every feature in the storyboard. Note which features have none.
- **Collect the brand palette** if the user gave one; otherwise use the default.

## 2. Screenshots

Every feature gets a screenshot. If one is missing, capture it, add it to the user docs where that feature is described, and then use it. Read `references/screenshots.md` before running an app to capture; it covers demo data, matching the existing viewport, and the cleanup that running dev tooling requires.

Features with no screen of their own (retry logic, data that survives a sync) stay diagram-only. Say so in the handoff instead of inventing a picture.

## 3. Diagrams

Author one archify diagram JSON per section (usually `architecture`), following the archify skill's own authoring references. Two things matter for video that do not matter for a static diagram:

- **Lay it out wide, about three rows.** The frame is 16:9. A tall auto-layout leaves most of the frame empty and the labels unreadable; give components explicit `pos` in a wide grid instead.
- **Give every connection an `id`.** Steps trace edges by id.

Keep it to roughly 8 to 10 nodes. The diagram is a map the camera moves around, not the full architecture.

## 4. Write the storyboard

Copy `assets/storyboard.example.json` and read `references/storyboard.md` for every field. The rules that matter most:

- **Give every diagram clip a `focus`.** The camera only moves when a step names nodes, so a clip without `focus` holds the previous framing and the video feels static. Use all nodes for an overview step, two to four for a feature, and add a `trace` over the edges being described.
- **One view per section.** archify caps a story at 16 steps and 180 seconds, and morphing shared nodes between views hides them for the rest of the story. Separate views are cut together cleanly instead.
- **Write narration for the ear.** Spell acronyms as letters ("X T M", "U R L"), write versions as words ("one point twelve"), keep sentences short, and put commas where you want a breath. One or two sentences per clip.
- **Respell what the voice gets wrong.** Check by ear, or by the phonemes `kokoro_onnx.tokenizer.Tokenizer().phonemize(text, 'en-us')` gives. Separate letters with hyphens for a run ("A-P-D-U", "P-D-F"), and spell a word as it sounds ("e-seam" for eSIM). Add `subtitle_spelling` so subtitles still show the real names.
- **Open with an agenda.** After the title, a section card that lists the segments, and `chapter` on the first clip of each segment (see `references/storyboard.md`).
- **Pair them.** A diagram clip says the idea in one sentence; the shot clip after it says what the viewer is looking at. Up to three screenshots can share one narration; more than that flashes by.
- Aim for three to five minutes in total.

## 5. Build

```bash
bash <skill>/scripts/setup_tts.sh                      # once; installs Kokoro-82M into ~/.claude/cache/onboarding-video/tts
~/.claude/cache/onboarding-video/tts/venv/bin/python <skill>/scripts/build.py <folder>/storyboard.json
```

Put the storyboard, the diagram JSONs and the output in one folder (`.archify/story-<slug>-<timestamp>/` in the working directory fits archify's convention). The build takes several minutes, so run it in the background. A long storyboard (40+ clips with walks) took about 50 minutes on a laptop CPU: start it with `python -u ... > build.log 2>&1` so the log is not held back, and do not wait for it with `pgrep -f build.py` inside a loop whose own command line contains that name (it never ends). It needs `ffmpeg`, `node`, Chrome or Chromium (pass `--chrome` or set `ARCHIFY_CHROME` if it is not found), and the archify skill (`--archify-dir` if it is not at `~/.claude/skills/archify`).

The script themes a private copy of archify with the palette. Never edit the installed archify skill.

If archify rejects a view, the script prints its diagnostic. The usual causes are an unknown node or edge id in `focus` or `trace`, or a story over the limits.

## 6. Review before handing over

A build that exits 0 can still look wrong. Run:

```bash
bash <skill>/scripts/contact_sheet.sh <video.mp4> <video.timeline.json> <scratch-dir>
```

Read the sheets it writes and check (for a walk clip, also take one frame at the middle of each narrated step with `ffmpeg -ss <t> -frames:v 1` and look at it: the box must sit on what the sentence names):

- the diagram fills the frame and its labels are legible
- every node is present in every diagram frame
- each screenshot is the right one and its caption matches
- the printed background colour matches the palette background on every clip (a grey value means a colour-range problem; a diagram node under the sample point is a false alarm)

Fix the storyboard or diagram and rebuild. Then report honestly: which frames you looked at, and that you have not listened to the narration, since you cannot.

The build also writes `<video>.chapters.txt` and puts the same chapters in the MP4. For subtitles run `python3 <skill>/scripts/subtitles.py <storyboard.json> <video.timeline.json>`, which writes an `.srt` beside the timeline; cue times are an estimate, so say you did not play it with the subtitles on.

## 7. Deliver

Give the MP4 path. If the user wants it remotely and an artifact publishing tool is available, publish a one-page `index.html` with a `<video>` tag next to the MP4; keep the file under 32 MB (raise `crf` in the storyboard to shrink it).

In the handoff, list any docs you changed, features left without a screenshot, anything you installed to run the app, and that nothing is committed unless asked.
