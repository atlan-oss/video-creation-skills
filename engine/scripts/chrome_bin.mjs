// The one browser this plugin starts, shared by render.mjs, shot.mjs and cdp_lib.mjs: Google Chrome or Chromium itself.
// CHROME may point at another copy of it, never at a script or another program: the file name must be a Chrome or Chromium
// name, the file must be a compiled program (no "#!" wrapper), and `--version` must answer as Chrome or Chromium.
// VIDEO_CREATION_SKILLS_NO_SANDBOX=1 adds --no-sandbox, on Linux only: a container that runs as root cannot start Chrome
// without it. Leave it unset everywhere else.
import { execFileSync } from 'node:child_process'; import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const DEFAULT = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const NAME = /^(google chrome( for testing| beta| dev| canary)?|google-chrome(-stable|-beta|-unstable)?|chrome|chrome-headless-shell|chromium(-browser)?)(\.exe)?$/i;
const VERSION = /^(Google Chrome|Chromium|HeadlessChrome)\b.*\b\d+\.\d+/;
const MAGIC = ['7f454c46', 'cffaedfe', 'cefaedfe', 'cafebabe', 'cafebabf'];   // ELF, Mach-O (thin, universal)
export function chromeBin(given = process.env.CHROME || DEFAULT) {
  const no = why => { console.error(`CHROME must be a Google Chrome or Chromium program (${why}): ${given}`); process.exit(4); };
  let f; try { f = fs.realpathSync(given); } catch (e) { no('no such file'); }
  if (!NAME.test(path.basename(given)) || !NAME.test(path.basename(f))) no('the file name is not a Chrome or Chromium name');
  const b = Buffer.alloc(4); const fd = fs.openSync(f, 'r'); fs.readSync(fd, b, 0, 4, 0); fs.closeSync(fd);
  if (!MAGIC.includes(b.toString('hex')) && b.toString('latin1', 0, 2) !== 'MZ') no('it is a script, not a program; name the browser it starts');
  let v = ''; try { v = execFileSync(f, ['--version'], { encoding: 'utf8', timeout: 20000, stdio: ['ignore', 'pipe', 'ignore'] }).trim(); } catch (e) { no('it does not answer --version'); }
  if (!VERSION.test(v)) no('--version does not answer as Chrome or Chromium');
  return given;
}
export const SANDBOX_FLAGS = process.env.VIDEO_CREATION_SKILLS_NO_SANDBOX === '1' && process.platform === 'linux' ? ['--no-sandbox'] : [];
if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) console.log(chromeBin());   // doctor.sh
