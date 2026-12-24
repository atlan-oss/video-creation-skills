#!/bin/zsh
# Scaffold a video project. usage: new_video.sh <videoDir> [--from draft.json] [--type <style>] [--format 16x9|9x16|1x1|4x5]
#   [--look diagram|scenes|film|plugin-launch]  (diagram = the house look, default for --type concept; film = reel only, the story-led film grammar;
#   plugin-launch = reel only, a narrated plugin launch filled from launch.json, references/launch-film.md; scenes = composed scenes with a character,
#   default for --type humour; references/styles.md "Looks")
#   [--seed N] [--title "One *emphasised* word"] [--kicker K] [--cta C] [--hook-stake S] [--proof "A|B|C"]
#   [--audience exec|customer|practitioner|internal] [--platform P] [--length S] [--source F] [--external|--internal]
#   [--surface web|desktop|cli] [--request R] [--force] [--brand <kitDir> | --no-brand]
# --brand: the brand kit (default: brand.py resolve from the video's parent folder, then the cwd). No kit: exit 3 with
# NO_BRAND (run the brand-kit skill first). --no-brand: neutral defaults, for tests only.
# --from: the draft brief from `brief.py infer ... --out draft.json` (its audience, platform, length, source, external are
# kept; flags win). slides-then-demo: <videoDir>/brief.json + slides/ + story.json (+ demo/ with --surface).
# Writes <videoDir>/brief.json (type, aspect, seeded look), beats.json (the style's beat skeleton), stage.html (the style's
# layout with the seeded intro/outro cards and look baked in) and <videoDir>/engine/ (engine.js, base.css, and from the brand
# kit: bundle.css (fonts + logos), brand.css (tokens), brand.json, fonts/, character.js: a private copy per video, so patching
# one video's engine or editing the kit later never changes a finished video until it is rebuilt). Styles: references/styles.md.
# Without --seed the seed is (number of sibling videos with a brief.json) + 1, so consecutive videos in a folder differ.
# Existing beats.json / stage.html are kept unless --force. Default type: concept-explainer.
set -e; E="$(cd "$(dirname "$0")" && pwd)"; D="$1"; shift
python3 "$E/brief.py" scaffold "$D" "$@"
