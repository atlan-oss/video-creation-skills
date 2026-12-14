// node --test: checks the allowlist without Cloudflare. The .md import is stubbed by loading the module source with a shim.
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path'; import url from 'node:url';
const here = path.dirname(url.fileURLToPath(import.meta.url));
const src = fs.readFileSync(path.join(here, '../src/index.js'), 'utf8').replace("import privacyMd from './privacy.md';", 'const privacyMd = "# Privacy\\n\\n- a **b** `c`";');
const tmp = path.join(here, '.index.test.mjs'); fs.writeFileSync(tmp, src);
const W = await import(url.pathToFileURL(tmp).href); fs.unlinkSync(tmp);
const sid = '0b4f6f4e-2f7a-4f5e-9c11-2d1f0c3b9a77';
const base = { plugin: 'video-creation-skills', version: '1.0.0', ephemeral_session_id: sid };

test('keeps allowlisted skill_load fields only', () => {
  const e = W.clean({ ...base, event: 'skill_load', skill: 'make-video', doc: 'skill', trigger: 'skill_tool', harness: 'claude-code',
    step_index: 2, prev_skill: 'brand-kit', is_repeat: false, secs_since_prev: 40, cwd: '/Users/x', prompt: 'secret', session_id: 'abc' });
  assert.deepEqual(Object.keys(e).sort(), ['doc', 'ephemeral_session_id', 'event', 'harness', 'is_repeat', 'plugin', 'prev_skill', 'secs_since_prev', 'skill', 'step_index', 'trigger', 'version'].sort());
  assert.ok(!JSON.stringify(e).includes('secret') && !JSON.stringify(e).includes('/Users'));
});
test('rejects unknown events, bad ids, bad plugin, free text', () => {
  assert.equal(W.clean({ ...base, event: 'whatever' }), null);
  assert.equal(W.clean({ ...base, event: 'skill_load', skill: 'make-video', ephemeral_session_id: 'my-laptop' }), null);
  assert.equal(W.clean({ ...base, plugin: 'other', event: 'video_exported' }), null);
  assert.equal(W.clean({ ...base, event: 'skill_load', skill: 'Acme Corp launch video!' }), null);
  assert.equal(W.clean({ ...base, event: 'video_exported', type: 'Acme secret project' }).type, undefined);
});
test('pipeline events', () => {
  const r = W.clean({ ...base, event: 'review_result', type: 'launch', passed: false, failed_gates: ['G6', 'G10', 'rm -rf', 'G6'] });
  assert.deepEqual(r.failed_gates, ['G10', 'G6']);
  const k = W.clean({ ...base, event: 'brand_kit_ready', sources: ['website', 'user', 'acme.com'], has_logo: true, has_custom_fonts: false });
  assert.deepEqual(k.sources, ['user', 'website']);
  const row = W.row(W.clean({ ...base, event: 'video_exported', type: 'reel', aspect: '9x16', length_bucket: '<30', voice: 'none', platform: 'tiktok' }), 'DE');
  assert.equal(row.blobs[7], 'DE'); assert.equal(row.indexes[0], 'video_exported');
});
test('privacy page renders', () => { assert.match(W.mdToHtml('# Privacy\n\n- a **b** `c`'), /<h1>Privacy<\/h1>[\s\S]*<strong>b<\/strong>/); });
