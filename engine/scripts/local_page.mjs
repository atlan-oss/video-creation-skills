// The renderer's limit, shared by render.mjs and shot.mjs: it opens one existing local .html file and nothing else, and the
// page it opens cannot reach the network (no http, https, ws, wss or ftp request leaves it; no name resolves).
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath, pathToFileURL } from 'node:url';
export const OFFLINE_FLAGS = ['--no-proxy-server', '--host-resolver-rules=MAP * ~NOTFOUND', '--disable-background-networking', '--webrtc-ip-handling-policy=disable_non_proxied_udp', '--force-webrtc-ip-handling-policy=disable_non_proxied_udp'];
const BLOCKED = ['http://*', 'https://*', 'ws://*', 'wss://*', 'ftp://*'];
export function localPage(page, tool) {   // a path or a file:// address -> the file:// URL, or exit 4
  const no = why => { console.error(`${tool} opens local .html files only (${why}): ${page || '(no page given)'}`); process.exit(4); };
  let f = page || ''; let query = '';
  if (/^file:/i.test(f)) { try { const u = new URL(f); query = u.search; f = fileURLToPath(u); } catch (e) { no('not a local file address'); } }
  else if (/^[a-z][a-z0-9+.-]*:\/\//i.test(f)) no('web addresses are refused');
  f = path.resolve(f);
  if (!/\.html$/i.test(f)) no('not an .html file');
  if (!fs.existsSync(f) || !fs.statSync(f).isFile()) no('no such file');
  return pathToFileURL(f).href + query;
}
export async function blockNetwork(send) { await send('Network.enable'); await send('Network.setBlockedURLs', { urls: BLOCKED }); }
