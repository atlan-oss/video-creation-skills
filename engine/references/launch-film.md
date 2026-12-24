# Plugin-launch film (`--look plugin-launch`)

A narrated 60-100 s launch film for an assistant plugin: a colleague's message lands, the hero adds the plugin, asks it,
keeps the answer and replies. One window carries the story; every word, name, scene and cue is data in `launch.json`.
16:9 only. No scene code: `launch_stage.py` writes `stage.html`, so never edit that file by hand.

## Build
```
zsh "$SK/new_video.sh" <dir> --type reel --look plugin-launch --subject "<the one example>" --title "..."
python3 "$SK/voice.py" <dir>            # the voice and timeline.json, after beats.json is rewritten
python3 "$SK/launch_stage.py" <dir>     # stage.html from launch.json + timeline.json (--check: only check the shot file)
zsh "$SK/build_video.sh" <dir> stills   # all of the above, lint and a sheet of stills; then: video
```
The scaffold is a working sample (invented plugin, people and numbers): rewrite `beats.json` and `launch.json` from the
plugin's own README. Show only prompts, answers and features the plugin really has; keep "(sample data)" on tables.
Pictures (plugin icon, wordmark) sit in the video folder and are named by file name.

## Changing it
- **Text, names, people**: edit `launch.json`, run `launch_stage.py`. It prints `warn` for a text too long for its box.
- **Scenes**: reorder, repeat or delete entries of `scenes`, and the beats in `beats.json` with them. The scenes must cover
  every beat once, in order. The cursor, the headline and what the window shows carry over from the scene before.
- **Narration**: edit `beats.json` and re-voice. Cues follow the words; a cue whose word is gone is reported by name.
- **Look**: colours come from the brand kit (`--primary`, `--secondary`, fonts). Shapes: `engine/scripts/launch-kit.css`;
  ground and shades: `launch-kit.js`. An empty `<dir>/engine/.pin` keeps a video on its own copies.

## Shot file
**`plugin`**: `name`, `by`, `icon` (required); `blurb` (one line), `summary` (after "By ..." in lists), `repository`,
`install` (`marketplace` | `search`), `skills` (up to 3 of `name`, `description`).
**`assistant`** (all optional): `name`, `greeting`, `placeholder`, `reply_placeholder`, `mark` (`spark`, `burst`, an icon name or an
image file), `colour` (of the mark), `tile` (its dock colour), `labels` (replaces interface words; the list is `LABELS` in the script).
**`workspace`** (where things are saved): `name`, `mark` (a letter or an image), `trail` (breadcrumb after the name).
**`cast`**: `hero` and `colleague` (required: `name`, optional `initials`), `company`, `date`, `clock`, `menu_clock`, `menu`, `recents`,
`plugins` (up to 2 already added: `name`, `sub`, `icon`).
**`scenes`**: each has `type`, `beats` (ids from beats.json), optional `n` + `title` (the numbered headline; two neighbours
with the same one keep it still) and `cues`. Keys starting with `_` are notes.

| Type | Content (**required**) | Cues |
|---|---|---|
| `desk` | **`messages`** (1-3) | `message_1..3`, `cursor`, `cursor_moves`, `cursor_on_app`, `open` |
| `install` | `mode` (else `plugin.install`), `query`, `other_results` (up to 2: `name`, `sub`, `icon`) | `customize`, `plugins`, `skill_1..3`; marketplace: `add`, `marketplace`, `confirm`, `install`; search: `search`, `results`, `open`, `install` |
| `connect` | **`rows`** (up to 4: `name`, `sub`, `icon`; `connect: true` on the one or two connected on screen, `connected: true` for one already on), `sub` | `customize`, `connectors`, `connect_1`, `connect_2` |
| `ask` | **`prompt`**, `link` | `new_chat`, `type`, `send` |
| `work` | **`steps`** (2-4), **`table`** (`columns`, `note`, `rows` 1-5: `name`, `result`, `style` pass / fix / plain, `evidence`), `prompt` + `link` (else the last ask's), `dots` (squares that fill on the last step), `page`, `side_card` (`title`, `rows` of two texts), `skill`, `spotlights`, `push`, `pointer` | `step_2..4`, `answer` (steps give way to the table), `row_1..5` (the word that names the row), `push`, `title_out` |
| `fix` | **`prompt`**, **`before`**, **`after`** (two lines at most), `card_title`, `card_text` | `type`, `send`, `before`, `after` |
| `keep` | **`prompt`**, **`report`** (`title`, `note`, `columns`, `rows` 1-4: `name`, `result`, `style`, `detail`), `skill`, `aside`, `save_prompt`, `saved_note` | `type`, `send`, `report`, `save_type`, `save`, `open` |
| `page` | `page_title`, `page_sub`, `facts` (up to 4: `label`, `value`, `icon` dot / hero / plugin), `table` (else the last report) | `focus` |
| `reply` | **`text`**, `messages` (else the desk's), `attachment` (`title`, `sub`); no headline | `type`, `send` |
| `end` | `wordmark` (an image or a text; else `plugin.by`), `line`, `address`, `footnote` | none |

- `page` in `work`: `title`, `address`, `blocks` (a list of `{"heading"}`, `{"text"}` or `{"lines": [94, 88]}`, grey lines by width).
- `spotlights`: `[{"rows": [3, 4], "at": "turn_0@two", "lit": true}]`: those rows stay bright, the others dim; `lit` also
  colours them. `push: true` moves the window closer on the last one (or a scale such as `1.1`).
- `pointer`: `[["check_2@opens", 1400, 700]]`: rests for the cursor in frame pixels, instead of beside the lit row.
- `"straight quotes"` inside evidence or detail are drawn as a bold quotation. Icon names are listed in `ICONS` in the script.
- Order: `ask` before `work`; `fix` straight after `work` stays in the same table view; `keep` before `page`; `page` then `reply` shrinks
  the page back into the laptop.

## Cues
A cue is an anchor in the narration, with an optional offset in seconds: `"add_1@marketplace+0.8"` (a word in line 1 of beat `add`, lines
count from 0; the start of the word is enough; `@page#2` = the second time it is said), `"msg_0"` (the line starts),
`"check_0$-0.15"` (the line ends), `"turn"` / `"turn$"` (a beat starts / ends).

Leave cues out for the first build: each has a default place in its scene. Then set the ones that should land on a word. Times
never run backwards: a cue too close to the one before moves later. A `warn` that a cue lands after its beats end means
the beat needs more `gap` in beats.json. A mistake in the file stops the build with the scene and the field.
