#!/usr/bin/env python3
"""Read the brand's own website for brand signals: colours (ranked by use, CSS custom properties named like
brand/primary/accent), font families (and Google Fonts families), logo candidates, page copy for tone. Evidence for the
brand-kit skill, never the final answer: show the user what was found and let them correct it.

Scope: only the website recorded in the brand kit (brand.json "website"). The URL's host must match it; extra pages stay on
that host; the only other requests are the stylesheets and logo images that site's pages link. Private, local and
link-local network addresses are refused.

usage: brand_scan.py <kitDir> [--logos <dir>] [--json <out.json>] [--pages /about,/brand,/press]
  --logos  download logo candidates (svg/png, <= 2 MB each) into <dir> for a look before choosing
  --pages  extra paths on the same site to read for copy and CSS (default: /about)
Standard library only. Reads only the URL the user gave and the stylesheets/images it links; no cookies, no forms.
"""
import collections, html, ipaddress, json, os, re, socket, sys, urllib.parse, urllib.request

UA = {'User-Agent': 'Mozilla/5.0 (Macintosh) video-creation-skills-brand-scan/1.0', 'Accept': 'text/html,text/css,*/*'}
HEX = re.compile(r'#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b')
RGB = re.compile(r'rgba?\(\s*(\d{1,3})[\s,]+(\d{1,3})[\s,]+(\d{1,3})')
VAR = re.compile(r'(--[\w-]*(?:brand|primary|secondary|accent|highlight|main|theme|cta|link)[\w-]*)\s*:\s*([^;}{]+)', re.I)
FONT = re.compile(r'font-family\s*:\s*([^;}{]+)', re.I)
GFONT = re.compile(r'fonts\.googleapis\.com/css2?\?([^"\'\s>]+)')
GENERIC = {'sans-serif', 'serif', 'monospace', 'system-ui', 'inherit', 'initial', 'unset', '-apple-system', 'blinkmacsystemfont',
           'segoe ui', 'roboto', 'helvetica neue', 'helvetica', 'arial', 'ui-sans-serif', 'ui-monospace', 'ui-serif', 'apple color emoji',
           'segoe ui emoji', 'segoe ui symbol', 'noto color emoji', 'menlo', 'monaco', 'consolas', 'courier new', 'var', 'emoji'}

def public(url):
    """http(s) to a host that resolves only to public addresses (no localhost, LAN, link-local or metadata endpoints)."""
    u = urllib.parse.urlsplit(url)
    if u.scheme not in ('http', 'https') or not u.hostname: return False
    try: addrs = {ai[4][0] for ai in socket.getaddrinfo(u.hostname, None)}
    except OSError: return False
    return all(ipaddress.ip_address(a.split('%')[0]).is_global for a in addrs)

def get(url, limit=3_000_000):
    if not public(url): raise ValueError('refused: not a public web address')
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        data = r.read(limit); ct = r.headers.get('Content-Type', '')
    return data, ct

def norm_hex(h):
    h = h.lower()
    return '#' + ''.join(c * 2 for c in h[1:]) if len(h) == 4 else h

def is_neutral(h):
    r, g, b = (int(h[i:i + 2], 16) for i in (1, 3, 5))
    return max(r, g, b) - min(r, g, b) < 18          # greys, near-white, near-black

def scan(url, pages=('/about',), logos_dir=None):
    base = url if re.match(r'https?://', url) else 'https://' + url
    origin = '{0.scheme}://{0.netloc}'.format(urllib.parse.urlparse(base))
    colors, fonts, gfonts, vars_ = collections.Counter(), collections.Counter(), set(), collections.OrderedDict()
    logos, copy, meta, seen_css, errors = [], [], {}, set(), []

    def eat_css(css):
        for h in HEX.findall(css): colors[norm_hex(h)] += 1
        for r, g, b in RGB.findall(css):
            if max(int(r), int(g), int(b)) <= 255: colors['#%02x%02x%02x' % (int(r), int(g), int(b))] += 1
        for name, val in VAR.findall(css):
            v = val.strip()
            if (HEX.search(v) or RGB.search(v)) and name not in vars_: vars_[name] = v[:60]
        for fam in FONT.findall(css):
            for f in fam.split(','):
                f = f.strip().strip('"\'').strip()
                if f and f.lower() not in GENERIC and not f.lower().startswith('var('): fonts[f] += 1
        for q in GFONT.findall(css): gfonts.update(_gf(q))

    def _gf(q):
        out = set()
        for part in urllib.parse.parse_qs(html.unescape(q)).get('family', []):
            for fam in part.split('|'): out.add(fam.split(':')[0].replace('+', ' '))
        return out

    for i, path in enumerate([''] + [p for p in pages if p]):
        page = base if i == 0 else urllib.parse.urljoin(origin, path)
        try: raw, ct = get(page)
        except Exception as e: errors.append(f'{page}: {e}'); continue
        doc = raw.decode('utf-8', 'replace')
        if i == 0:
            for k, pat in (('title', r'<title[^>]*>(.*?)</title>'), ('description', r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)'),
                           ('og_title', r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)'),
                           ('og_image', r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)'),
                           ('theme_color', r'<meta[^>]+name=["\']theme-color["\'][^>]+content=["\']([^"\']+)'),
                           ('site_name', r'<meta[^>]+property=["\']og:site_name["\'][^>]+content=["\']([^"\']+)')):
                m = re.search(pat, doc, re.I | re.S)
                if m: meta[k] = html.unescape(re.sub(r'\s+', ' ', m.group(1)).strip())[:300]
        for q in GFONT.findall(doc): gfonts.update(_gf(q))
        for css in re.findall(r'<style[^>]*>(.*?)</style>', doc, re.I | re.S): eat_css(css)
        for st in re.findall(r'style=["\']([^"\']+)["\']', doc): eat_css(st)
        for href in re.findall(r'<link[^>]+rel=["\'][^"\']*stylesheet[^"\']*["\'][^>]*href=["\']([^"\']+)', doc, re.I) + \
                    re.findall(r'<link[^>]+href=["\']([^"\']+)["\'][^>]*rel=["\'][^"\']*stylesheet', doc, re.I):
            u = urllib.parse.urljoin(page, html.unescape(href))
            if u in seen_css or len(seen_css) >= 12: continue
            seen_css.add(u)
            if 'fonts.googleapis.com' in u: gfonts.update(_gf(u.split('?', 1)[-1])); continue
            try: eat_css(get(u)[0].decode('utf-8', 'replace'))
            except Exception as e: errors.append(f'{u}: {e}')
        # logos: <img> / <svg> / icons whose tag mentions logo or brand
        for tag in re.findall(r'<img[^>]+>', doc, re.I):
            if re.search(r'logo|brand|wordmark', tag, re.I):
                m = re.search(r'src=["\']([^"\']+)', tag)
                if m: logos.append(('img', urllib.parse.urljoin(page, html.unescape(m.group(1)))))
        for svg in re.findall(r'<svg[^>]*?(?:logo|brand|wordmark)[^>]*>.*?</svg>', doc, re.I | re.S)[:3]:
            logos.append(('inline-svg', svg[:20000]))
        for rel, href in re.findall(r'<link[^>]+rel=["\']([^"\']*icon[^"\']*)["\'][^>]*href=["\']([^"\']+)', doc, re.I):
            logos.append((rel.strip(), urllib.parse.urljoin(page, html.unescape(href))))
        # copy for tone: headings and the first paragraphs, tags stripped
        body = re.sub(r'<(script|style|noscript|svg)[^>]*>.*?</\1>', ' ', doc, flags=re.I | re.S)
        for lvl, txt in re.findall(r'<(h1|h2|h3|p|li|button|a)[^>]*>(.*?)</\1>', body, re.I | re.S):
            t = html.unescape(re.sub(r'<[^>]+>', ' ', txt)); t = re.sub(r'\s+', ' ', t).strip()
            if 3 <= len(t.split()) <= 60 and t not in copy: copy.append(f'{lvl.lower()}: {t}')
            if len(copy) >= 60: break

    if meta.get('theme_color', '').startswith('#'): colors[norm_hex(meta['theme_color'])] += 50
    # the site's own logo first: inline SVG in the header, then files named after the domain, then icons; customer logos last
    host = urllib.parse.urlparse(base).netloc.split(':')[0].removeprefix('www.').split('.')[0].lower()
    def score(item):
        kind, src = item; s = src.lower()
        return (0 if kind == 'inline-svg' else 1 if host in s.rsplit('/', 1)[-1] else 2 if 'icon' in kind else 3)
    seen = set(); logos = [x for x in sorted(logos, key=score) if not (x[1] in seen or seen.add(x[1]))]
    copy = list(dict.fromkeys(copy))
    chroma = [(h, n) for h, n in colors.most_common() if not is_neutral(h)][:14]
    neutrals = [(h, n) for h, n in colors.most_common() if is_neutral(h)][:8]
    saved = []
    if logos_dir:
        os.makedirs(logos_dir, exist_ok=True)
        for i, (kind, src) in enumerate(logos[:10]):
            try:
                if kind == 'inline-svg':
                    p = os.path.join(logos_dir, f'logo-{i}.svg'); open(p, 'w').write(src)
                else:
                    data, ct = get(src, 2_000_000)
                    ext = os.path.splitext(urllib.parse.urlparse(src).path)[1].lower() or ('.svg' if 'svg' in ct else '.png')
                    if ext not in ('.svg', '.png', '.jpg', '.jpeg', '.webp', '.ico'): ext = '.png'
                    p = os.path.join(logos_dir, f'logo-{i}{ext}'); open(p, 'wb').write(data)
                saved.append(p)
            except Exception as e: errors.append(f'logo {src[:80]}: {e}')
    return {'url': base, 'meta': meta, 'colors_ranked': chroma, 'neutrals': neutrals, 'brand_vars': dict(list(vars_.items())[:20]),
            'fonts_ranked': fonts.most_common(10), 'google_fonts': sorted(gfonts),
            'logo_candidates': [(k, s if k != 'inline-svg' else '(inline svg)') for k, s in logos[:12]], 'logos_saved': saved,
            'copy_sample': copy[:40], 'errors': errors[:10]}

if __name__ == '__main__':
    a = sys.argv[1:]
    if not a or a[0] in ('-h', '--help'): print(__doc__); sys.exit(0)
    def opt(n, d=None): return a[a.index(n) + 1] if n in a and a.index(n) + 1 < len(a) else d
    kj = os.path.join(a[0], 'brand.json')
    if not os.path.isfile(kj): sys.exit(f'brand_scan: {a[0]} is not a brand kit (no brand.json); run brand.py init <kit> --website <url> first')
    site = (json.load(open(kj)).get('website') or '').strip()
    if not site: sys.exit('brand_scan: the kit has no "website"; set the brand\'s own website in brand.json first (brand.py init --website)')
    site = site if re.match(r'https?://', site) else 'https://' + site
    if not public(site): sys.exit('brand_scan: the website must be a public web address')
    host = urllib.parse.urlsplit(site).hostname.removeprefix('www.')
    pages = [p for p in (opt('--pages') or '/about').split(',') if p.startswith('/')]   # paths on the same site only
    res = scan(site, pages, opt('--logos'))
    res['scope'] = host
    out = json.dumps(res, indent=1)
    if opt('--json'): open(opt('--json'), 'w').write(out); print('wrote', opt('--json'))
    print(out[:12000])
