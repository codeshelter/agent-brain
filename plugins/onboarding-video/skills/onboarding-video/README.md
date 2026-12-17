# onboarding-video

A Claude Code skill that builds a narrated onboarding, product-tour or "what's new" video (1080p MP4) for an application, from its docs, changelog and screenshots.

One `storyboard.json` becomes the video: a title card, an agenda, animated [archify](https://github.com/tt-a1i/archify) diagram clips with camera focus, real screenshots as the walkthrough, a closing card, and [Kokoro-82M](https://github.com/thewh1teagle/kokoro-onnx) text-to-speech narration, all in a brand palette and all running on your machine. The build also writes MP4 chapters (and a chapters list), and a script writes SRT subtitles.

## Install

In Claude Code:

```
/plugin marketplace add codeshelter/agent-brain
/plugin install onboarding-video@agent-brain
```

Then set up the voice once, from this folder (Claude can do it for you):

```bash
bash scripts/setup_tts.sh   # once: Kokoro-82M into ~/.claude/cache/onboarding-video/tts
```

The scripts were written for Linux (`python3`, `venv/bin/python`); Windows has not been tested.

Setup is the only step that needs the network (it downloads the Kokoro model, about 340 MB, and its Python packages). To install without one, put `kokoro-v1.0.onnx` and `voices-v1.0.bin` in a folder, with the wheels of `kokoro-onnx` and `soundfile` and their dependencies, and run `KOKORO_SRC=<folder> bash scripts/setup_tts.sh`.

Once installed, building a video, chapters and subtitles use nothing online: no web fonts, no calls to a service. I checked a card, a diagram and a screenshot clip with the network cut off.

It needs `ffmpeg`, `node`, Chrome or Chromium, and the companion `archify` skill (for the diagram clips) at `~/.claude/skills/archify`.

## Use

Ask Claude for an onboarding video, a feature walkthrough or a release-highlights video; `SKILL.md` has the workflow. By hand:

```bash
~/.claude/cache/onboarding-video/tts/venv/bin/python scripts/build.py <folder>/storyboard.json
python3 scripts/subtitles.py <folder>/storyboard.json <folder>/<video>.timeline.json
```

`references/storyboard.md` lists every storyboard field, and `assets/` has an example storyboard and diagram. Card decoration (`corner` or `chevrons`), chapters and subtitle spelling are all storyboard keys.

## Changes in this copy

Packaged as a plugin on 2026-12-17: the walkthrough and capture examples now use a fictional "Example" app, the text-to-speech folder is documented as the code uses it (`~/.claude/cache/...`), and install steps use the plugin marketplace.

## Licence

Apache License 2.0, see `LICENSE`. Copyright 2026 Achmad Fienan Rahardianto. `NOTICE` lists the copyright holders and licences of everything the skill runs (archify, the Kokoro model, kokoro-onnx, espeak-ng, ffmpeg, Chromium and more); this repository includes none of it.
