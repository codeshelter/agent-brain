# storyboard.json

All paths are relative to the storyboard's folder.

## Top level

| Field | Default | Meaning |
|---|---|---|
| `title` | `Onboarding` | Story title passed to archify. |
| `output` | `onboarding.mp4` | Output file. A `<name>.timeline.json` is written beside it. |
| `images` | `.` | Folder holding the screenshots named by `shot` clips, usually the docs image folder. |
| `voice` | `af_heart` | Kokoro voice. `af_*` and `am_*` are US English female and male; `bf_*` and `bm_*` are British. |
| `lang` | `en-us` | Kokoro language code. Use `en-gb` with British voices. |
| `speed` | `1.0` | Speech speed. Trim the script before raising this; above 1.15 sounds rushed. |
| `extra_subtitles` | Indonesian | List of extra subtitle languages, each `{"say": "say_fr", "suffix": "fr", "lang": "fra"}`. Every clip and walk step then carries that field; the build writes `<output>.<suffix>.srt` and muxes it as a soft track after English. Replaces the default Indonesian track, so list `say_id` too if you want both. |
| `still_zoom` | `false` | `true` gives cards and screenshot slides the slow push-in. Off by default: still pages stay still. |
| `flow_colors` | `true` | Orange direction dot and line, green target box and a legend in every diagram step. `false` keeps archify's single colour. |
| `crf` | `24` | Final x264 quality. Higher is smaller. 24 gives about 6 MB per minute. |
| `palette` | neutral blue | Six colours, see below. |
| `subtitle_spelling` | none | Used only by `scripts/subtitles.py`: maps the spellings the narration needs for the voice to what subtitles should show, e.g. `{"A-P-D-U": "APDU", "e-seam": "eSIM"}`. |
| `decoration` | `corner` | What title, section and closing cards carry besides text: `corner` is a quarter circle at the bottom right, `chevrons` is one wide, tall chevron on the right, in the palette's optional `card` colour (default `accent`), which the card's heading takes too. The corner is in `tint`. |
| `views` | `{}` | Diagram views: `{"<id>": {"type": "architecture", "input": "features.json"}}`. `type` is any archify diagram type. |
| `clips` | required | The video, in order. |

## palette

Five brand colours from darkest to lightest, plus the background. Hex only.

| Key | Used for |
|---|---|
| `ink` | Headings, node text, strong strokes |
| `muted` | Body text, arrows, most node strokes |
| `accent` | Section labels, rules, emphasised arrows, the moving trace |
| `soft` | Dim text, lane strokes, bullets |
| `tint` | Fills, borders, the decorative corner |
| `background` | Page background, normally `#ffffff` |

If the user gives five colours, map them in order from darkest to lightest. `soft` and `tint` are too light for text; never put a caption in them.

## Clips

Every clip needs `type` and `say` (the narration). A clip lasts as long as its narration plus one second of padding.

### card

```json
{"type": "card", "kind": "title", "heading": "Example", "sub": "A shared notebook",
 "lines": ["Onboarding", "What the app does, and what is new in 2.0"], "say": "Welcome to ..."}
```

Any clip may carry `chapter`, a short name: that clip starts a chapter, which runs to the next one. They are written into the MP4 as chapters (a player lists them as bookmarks) and beside it as `<output>.chapters.txt`, one `m:ss Name` line each, ready to paste into a video description. Without any, there are no chapters.

`kind` is `title`, `section` or `closing`. `label` (small text above the heading, such as "Part 1"), `sub` and `lines` are optional. A closing card draws `lines` as bullets.

### diagram

```json
{"type": "diagram", "view": "features", "title": "Write locally, publish when ready",
 "body": "Drafts are saved on your machine until you publish.",
 "focus": ["editor", "drafts", "server"], "trace": {"edges": ["e-save", "e-publish"]},
 "badge": "New in 2.0", "say": "Every change is saved as a draft first."}
```

- `view`: an id from `views`.
- `title` (120 characters at most) and `body` (240 at most) are drawn above the diagram.
- `focus`: node ids the camera frames. Give it on every clip.
- `trace`: `edges` are connection ids animated in order; add `"action": "parallel"` to run them together.
- `badge`: optional chip beside the title, 24 characters at most.

All diagram clips of one view are rendered as one archify story, in storyboard order, then cut apart, so the limits are per view: 16 clips and 180 seconds. A clip's narration must run at least 1.5 seconds, because archify needs 2.5 seconds per step.

### shot

```json
{"type": "shot", "label": "Part 1 · Publish", "title": "Drafts",
 "imgs": [{"img": "drafts.png", "caption": "Every draft that is not published yet"}],
 "say": "The drafts list shows what you have not published."}
```

`imgs` share the narration time evenly, so order them to match the order the narration mentions them. Each image is fitted into a 1280 by 800 frame; 16:10 captures fill it exactly.

### walk (house default for screens)

```json
{"type": "walk", "chapter": "Find tickets", "steps": [
  {"img": "ext", "target": "ext.search", "action": "click",
   "say": "Use the search box to find a ticket by its key.", "say_id": "Gunakan kotak pencarian untuk menemukan tiket berdasarkan key-nya."}
]}
```

- `img` is a capture name in `images` (`.jpg` or `.png`, captured at 3840x2160 from a 1920x1080 viewport).
- `target` is a key in the top-level `targets` file: `{"ext.search": [x, y, w, h]}` in 1920x1080 page coordinates, taken from DOM bounding boxes when you capture.
- `action` is `hover` (highlight only), `click` (highlight and ripple) or `select` (highlight, ripple and a kept fill).
- Every step is spoken separately. Consecutive steps on the same `img` keep the camera zoomed between targets; a change of `img` zooms out first and cross-fades.

### Top-level additions

| Field | Meaning |
|---|---|
| `targets` | JSON file of highlight boxes for walk steps |
| `presenter` | `{"name", "role"}` for the presenter badge. Without it there is no badge |
| `say_id` | On cards, diagrams and walk steps: the Indonesian subtitle text |
