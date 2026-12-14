-- Video Creation Skills adoption reporting on Workers Analytics Engine (dataset video_creation_skills_events). Run with telemetry/report.sh or paste
-- into the Cloudflare SQL API. Column map (telemetry/worker/src/index.js row()):
--   blob1 event | blob2 version | blob3 skill or type | blob4 aspect | blob5 surface or voice
--   blob6 platform or length bucket | blob7 sources or failed gates | blob8 country | blob9 session
--   double1 passed / has_logo (0/1, -1 absent) | double2 has_custom_fonts (0/1, -1 absent)
-- Analytics Engine samples at high volume: always weight with _sample_interval.

-- name: weekly_funnel  (sessions reaching each milestone, last 7 days)
SELECT blob1 AS event, COUNT(DISTINCT blob9) AS sessions, SUM(_sample_interval) AS events
FROM video_creation_skills_events WHERE timestamp > NOW() - INTERVAL '7' DAY
GROUP BY event ORDER BY sessions DESC;

-- name: skills_by_day  (skill activations per day, last 30 days)
SELECT toStartOfDay(timestamp) AS day, blob3 AS skill, SUM(_sample_interval) AS loads
FROM video_creation_skills_events WHERE blob1 = 'skill_start' AND timestamp > NOW() - INTERVAL '30' DAY
GROUP BY day, skill ORDER BY day, loads DESC;

-- name: exports_by_type  (finished videos by type and aspect, last 30 days)
SELECT blob3 AS type, blob4 AS aspect, SUM(_sample_interval) AS exports
FROM video_creation_skills_events WHERE blob1 = 'video_exported' AND timestamp > NOW() - INTERVAL '30' DAY
GROUP BY type, aspect ORDER BY exports DESC;

-- name: gate_failures  (review gates that fail most often: where the engine or the docs need work)
SELECT blob7 AS failed_gates, SUM(_sample_interval) AS reviews
FROM video_creation_skills_events WHERE blob1 = 'review_result' AND double1 = 0 AND timestamp > NOW() - INTERVAL '30' DAY
GROUP BY failed_gates ORDER BY reviews DESC LIMIT 20;

-- name: brand_sources  (how brand kits get built: local files, connectors, website, search, interview)
SELECT blob7 AS sources, SUM(_sample_interval) AS kits
FROM video_creation_skills_events WHERE blob1 = 'brand_kit_ready' AND timestamp > NOW() - INTERVAL '90' DAY
GROUP BY sources ORDER BY kits DESC;

-- name: versions_and_countries  (rollout of releases, and where the plugin is used)
SELECT blob2 AS version, blob8 AS country, COUNT(DISTINCT blob9) AS sessions
FROM video_creation_skills_events WHERE timestamp > NOW() - INTERVAL '30' DAY
GROUP BY version, country ORDER BY sessions DESC LIMIT 50;
