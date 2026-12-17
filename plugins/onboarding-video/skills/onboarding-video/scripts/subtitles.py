#!/usr/bin/env python3
# Copyright 2026 Achmad Fienan Rahardianto
# SPDX-License-Identifier: Apache-2.0
"""Write an SRT file for a built video from its storyboard and timeline.

usage: subtitles.py <storyboard.json> <video.timeline.json> [out.srt]

Each clip's narration is cut into cues at sentence ends, then at commas and conjunctions, and the clip's spoken time
(its length minus the lead-in and tail that build.py pads) is shared out by text length. That is an estimate: a cue can
drift by a fraction of a second from the spoken words.

The narration is spelled for the voice ("A-P-D-U"). The storyboard key `subtitle_spelling` maps those spellings to what the
viewer should read: {"A-P-D-U": "APDU", "P-C S-C": "PC/SC"}.
"""
import json
import re
import sys
import textwrap

LEAD, TAIL = 0.4, 0.6  # keep in step with build.py
MAX_CUE, MIN_PIECE, LINE = 84, 14, 44


def split(s):
    if len(s) <= MAX_CUE:
        return [s]
    mid = len(s) / 2
    cands = [m.end() for m in re.finditer(r"[,:] |(?<=\S) (?=and |then |or |with |so )", s)]
    k = min(cands, key=lambda i: abs(i - mid)) if cands else s.rfind(" ", 0, int(mid)) + 1
    return split(s[:k].strip()) + split(s[k:].strip())


def merge(parts):  # a piece this short would flash by, so it rides with the next one
    out = []
    for p in parts:
        if out and len(out[-1]) < MIN_PIECE:
            out[-1] += " " + p
        else:
            out.append(p)
    return out


def stamp(x):
    h, r = divmod(x, 3600)
    m, r = divmod(r, 60)
    return f"{int(h):02}:{int(m):02}:{int(r):02},{int(round((r - int(r)) * 1000)):03}"


def main():
    board, timeline = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
    out_path = sys.argv[3] if len(sys.argv) > 3 else re.sub(r"\.timeline\.json$", "", sys.argv[2]) + ".srt"
    spelling = board.get("subtitle_spelling", {})
    clips = board["clips"]
    assert len(clips) == len(timeline), "the timeline is from a different storyboard: rebuild the video first"
    cues = []
    for c, t in zip(clips, timeline):
        text = c["say"]
        for spoken, shown in spelling.items():
            text = text.replace(spoken, shown)
        parts = merge([p for sent in re.split(r"(?<=[.?!]) ", text) for p in split(sent)])
        at, dur, total = t["start"] + LEAD, t["seconds"] - LEAD - TAIL, sum(map(len, parts))
        for p in parts:
            d = dur * len(p) / total
            cues.append((at, at + d - 0.05, p))
            at += d
    open(out_path, "w").write("\n".join(
        f"{i}\n{stamp(a)} --> {stamp(b)}\n" + "\n".join(textwrap.wrap(p, LINE)) + "\n" for i, (a, b, p) in enumerate(cues, 1)))
    print(f"{out_path}: {len(cues)} cues")


if __name__ == "__main__":
    main()
