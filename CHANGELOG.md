# Changelog

## 1.0.0 (2026-12-14)
- First public release. Built from a battle-tested internal explainer-video pipeline, made brand-neutral:
  every colour, font, logo, voice rule and call to action now comes from a brand kit.
- New: `brand-kit` skill (local files, then connected tools and the website, then a short interview), `brand.py`
  (kits, bundling, WCAG contrast validation, preview card, Google Fonts fetch), `brand_scan.py` (website brand signals),
  `doctor.sh` (health check).
- New: `buddy`, an original procedural character for humorous videos (brand kits can supply their own).
- Review notes promoted to rules now land in the brand kit's `house-rules.md`, so they travel with the brand.
- Anonymous, opt-out telemetry (PRIVACY.md) from one script, no hooks: skill starts and four pipeline milestones,
  allowlisted on the machine and again at a Cloudflare Worker (`telemetry/worker/`), with adoption reports
  (`telemetry/report.sh`). Sends nothing until the endpoint is configured. Pattern adapted from google-analytics-skills (MIT).
- Installs and downloads no code: the doctor and docs point to each tool's official install page (directory rule for
  non-Verified publishers).
- Music beds and sound effects are synthesised on first use into `~/.cache/video-creation-skills/` instead of shipping audio.
- MP4 exports are tagged as AI-narrated in their metadata.
- Fixed: the diagram template's header showed "Publication name / Video title" placeholders; an orphaned label pill in
  the concept template failed its own ORPHAN-CHIP lint; the brand kit's music mood now wins over the seeded pick.
