# Brand assets

Video Creation Skills ships no brand assets of its own. Logos, colours, fonts, voice rules and an optional character script come
from the user's brand kit, resolved by `scripts/brand.py`.

- `brand.py bundle <kitDir> <videoDir>` writes `<videoDir>/engine/{bundle.css, brand.css, brand.json}`: the kit's fonts
  and logos as data URIs plus its colour tokens, so a video renders the same forever, offline.
- A kit that leaves something out gets the plugin's neutral defaults (plain colours, the bundled OFL fonts in
  `assets/fonts/`, no logo), so an unbranded render is obviously unbranded.
- The default character is `assets/characters/buddy/`; a kit can supply its own via `brand.json` `character.script`.

Do not put a company's logo or artwork in this folder: it ships with the plugin.
