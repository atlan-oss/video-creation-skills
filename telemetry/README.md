# Video Creation Skills telemetry: deploy and report

Anonymous usage events (see [PRIVACY.md](../PRIVACY.md)) go to a Cloudflare Worker you own. **Nothing is sent until you
deploy the Worker and put its URL in the two `ENDPOINT` constants**, so a fork or a local build never phones home.

```
plugin hook (skill_load) ─┐
engine scripts (milestones)┴─ HTTPS POST /e ─> Cloudflare Worker ─> Workers Analytics Engine (video_creation_skills_events)
                                               (allowlist, country only,  └─> Amplitude (optional, AMPLITUDE_API_KEY)
                                                no IP, no logs)
                                               GET /privacy serves PRIVACY.md
```

## Deploy (once)
Needs a Cloudflare account with Workers and Analytics Engine enabled.
```
cd telemetry/worker
npm install                       # wrangler (dev only); commit the lockfile
npx wrangler login
npm run deploy                    # copies PRIVACY.md into src/, deploys video-creation-skills-telemetry
npx wrangler secret put AMPLITUDE_API_KEY     # optional: also forward to Amplitude
```
Optional: a custom domain (uncomment `routes` in `wrangler.toml`), and a Cloudflare rate-limiting rule on `/e`.

Then set the endpoint in **both** places (the validator fails if they differ), bump the plugin version and release:
- `hooks/scripts/track-telemetry.sh`: `ENDPOINT="https://<your-worker-or-domain>/e"`
- `engine/scripts/telemetry.py`: `ENDPOINT = "https://<your-worker-or-domain>/e"`
- `README.md` "Network and data" and `.claude-plugin/plugin.json` `network.hosts`: the same host
- `PRIVACY.md`: the public URL of `/privacy` if you link to it from the listing (`privacyPolicyUrl`)

## Test
```
bash tests/test_telemetry.sh                    # hook + telemetry.py against a local mock: allowlists, no leaks, opt-outs
cd telemetry/worker && npm test                 # Worker allowlist and privacy page
```

## Report
```
CF_ACCOUNT_ID=<id> CF_API_TOKEN=<token: Account Analytics Read> telemetry/report.sh            # every report
CF_ACCOUNT_ID=<id> CF_API_TOKEN=<token> telemetry/report.sh weekly_funnel gate_failures         # some
```
Reports (`queries.sql`): `weekly_funnel` (sessions reaching brand kit, scaffold, review, export), `skills_by_day`,
`references_read` (reference docs Claude needs most: candidates to fold into a skill), `exports_by_type`,
`gate_failures` (where the engine or docs need work), `brand_sources` (how kits get built), `versions_and_countries`.
The same SQL works in Grafana's Cloudflare Analytics Engine data source for a dashboard.

## Changing what is collected
Add a field in four places in one change: the sender (`track-telemetry.sh` or `telemetry.py` `EVENTS`/`ENUMS`), the
Worker allowlist (`src/index.js`), `PRIVACY.md`, and the tests. Fields must be enums, booleans, bounded numbers or slugs
from this plugin's own file names; never free text, never anything the user typed, never anything from their brand.
