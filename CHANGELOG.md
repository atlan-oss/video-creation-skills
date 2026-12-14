# Changelog

## 1.0.2 (2026-12-14)
- Every demo is locked to the product declared for it (`scope.json`, written by `new_demo.sh`): web takes refuse to
  start or navigate outside its origins (enforced in the browser), terminal takes run only the declared CLI and never a
  shell or interpreter, and the desktop driver refuses system, terminal and password apps and any app but the declared one.
- `shot.mjs` renders local files only. The brand scan reads only the kit's own website and refuses private network addresses.
- Skill and reference wording describes these scoped capabilities instead of "any URL / any app / any command".

## 1.0.1 (2026-12-14)
- Removed all usage telemetry: the plugin collects no data (PRIVACY.md).
- Removed the Kokoro auto-installer and every install command; setup points to each tool's official install page.
- Removed the hook, AGENTS.md and the unread `network` manifest field; quoted all skill frontmatter.
- Author is the repository owner; Atlan stays disclosed in the README and on the optional Trident line.

## 1.0.0 (2026-12-14)
- First public release. Built from a battle-tested internal explainer-video pipeline, made brand-neutral:
  every colour, font, logo, voice rule and call to action now comes from a brand kit.
- New: `brand-kit` skill (local files, then connected tools and the website, then a short interview), `brand.py`
  (kits, bundling, WCAG contrast validation, preview card, Google Fonts fetch), `brand_scan.py` (website brand signals),
  `doctor.sh` (health check).
- New: `buddy`, an original procedural character for humorous videos (brand kits can supply their own).
- Review notes promoted to rules now land in the brand kit's `house-rules.md`, so they travel with the brand.
- No telemetry or usage reporting of any kind (PRIVACY.md).
- Installs and downloads no code: the doctor and docs point to each tool's official install page (directory rule for
  non-Verified publishers).
- Music beds and sound effects are synthesised on first use into `~/.cache/video-creation-skills/` instead of shipping audio.
- MP4 exports are tagged as AI-narrated in their metadata.
- Fixed: the diagram template's header showed "Publication name / Video title" placeholders; an orphaned label pill in
  the concept template failed its own ORPHAN-CHIP lint; the brand kit's music mood now wins over the seeded pick.
