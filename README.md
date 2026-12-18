"""Sldxy's neural-network profile: animated SVGs that train on public GitHub data.

Python 3.10+, standard library only.
  hero.svg      neural net + typing terminal   (static)
  about.svg     code window + focus tiles       (static)
  pipeline.svg  data -> features -> model -> app (static)
  footer.svg    model.fit(curiosity)             (static)
  curve.svg     26 weeks of activity as a training curve (live)
  stack.svg     languages as feature importance           (live)
  run-N.svg     recent repos as experiment cards          (live)
All motion sits inside prefers-reduced-motion, so the still frame is always complete.
"""
import json
import math
import os
import random
import re
import textwrap
from collections import Counter
from datetime import date, timedelta, datetime, timezone
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen

OWNER = 'Sldxy'
ROOT = Path(__file__).resolve().parents[1]
BG, PANEL, LINE = '#0b1020', '#0f1830', '#26324d'
CYAN, BLUE, VIOLET, PINK, LIME = '#22d3ee', '#60a5fa', '#a78bfa', '#f472b6', '#a3e635'
TXT, DIM = '#e6edf7', '#8da0c0'
LANG_COLORS = {
    'Python': '#4b8bbe', 'JavaScript': '#f1e05a', 'TypeScript': '#3b82c4', 'HTML': '#e34c26',
    'CSS': '#7b5bd6', 'Java': '#e08a2e', 'C': '#8a94a6', 'C++': '#e0557a', 'C#': '#5cae4e',
    'Jupyter Notebook': '#f37726', 'Shell': '#89e051', 'PHP': '#8892bf', 'Go': '#00add8',
    'Rust': '#dea584', 'Kotlin': '#a97bff', 'Dart': '#00b4ab', 'R': '#198ce7', 'SQL': '#e38c00',
    'Vue': '#41b883', 'SCSS': '#c6538c', 'Swift': '#f05138', 'MATLAB': '#e16737',
}
MONO = 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace'
SANS = 'Arial, Helvetica, sans-serif'
MOTION = '@media(prefers-reduced-motion:no-preference){%s}'


# ------------------------------------------------------------------ GitHub data
def request(endpoint, body=None):
    token = os.environ.get('GH_TOKEN')
    headers = {'Accept': 'application/vnd.github+json', 'User-Agent': OWNER + '-neural'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if body:
        if not token:
            raise RuntimeError('A token is needed for GraphQL.')
        headers['Content-Type'] = 'application/json'
    req = Request('https://api.github.com/' + endpoint,
                  data=json.dumps(body).encode() if body else None, headers=headers)
    with urlopen(req, timeout=25) as response:
        return json.load(response)


def calendar():
    query = """query($login:String!){user(login:$login){contributionsCollection{
        contributionCalendar{weeks{contributionDays{date contributionCount}}}
    }}}"""
    r = request('graphql', {'query': query, 'variables': {'login': OWNER}})
    if r.get('errors'):
        raise RuntimeError('GitHub did not return the contribution calendar.')
    weeks = r['data']['user']['contributionsCollection']['contributionCalendar']['weeks']
    counts = {date.fromisoformat(d['date']): d['contributionCount']
              for week in weeks for d in week['contributionDays']}
    start = datetime.now(timezone.utc).date() - timedelta(days=181)
    return [(start + timedelta(weeks=i),
             sum(counts.get(start + timedelta(weeks=i, days=j), 0) for j in range(7)))
            for i in range(26)]


def repositories():
    found, page = [], 1
    while page <= 3:
        items = request(f'users/{OWNER}/repos?type=owner&sort=pushed&direction=desc&per_page=100&page={page}')
        for repo in items:
            name = repo['name']
            if (repo['private'] or repo['fork'] or repo['archived'] or repo['disabled']
                    or name.lower() in (OWNER.lower(), '.github') or not repo['pushed_at']
                    or not re.fullmatch(r'[A-Za-z0-9_.-]+', name) or name in {'.', '..'}):
                continue
            found.append({'name': name, 'lang': repo['language'] or '', 'day': repo['pushed_at'][:10],
                          'desc': repo.get('description') or '', 'stars': repo.get('stargazers_count') or 0})
        if len(items) < 100:
            break
        page += 1
    return sorted(found, key=lambda r: r['day'], reverse=True)


# ------------------------------------------------------------------ helpers
def clean(value, limit):
    keep = ''.join(c for c in value if ord(c) < 0x250 or c in '–—‘’“”…·•')
    keep = ' '.join(keep.split())
    return keep if len(keep) <= limit else keep[:limit - 1].rstrip() + '…'


def svg(w, h, title, defs='', css=''):
    grid = (f'<pattern id="dots" width="28" height="28" patternUnits="userSpaceOnUse">'
            f'<circle cx="2" cy="2" r="1.1" fill="#1d2a4a"/></pattern>'
            f'<linearGradient id="neon" x2="1"><stop stop-color="{CYAN}"/><stop offset=".5" stop-color="{VIOLET}"/>'
            f'<stop offset="1" stop-color="{PINK}"/></linearGradient>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<title>{escape(title)}</title><defs>{grid}{defs}<style>{css}</style></defs>')


def panel(w, h, glow=True):
    s = [f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="20" fill="{BG}" stroke="{LINE}"/>',
         f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="20" fill="url(#dots)"/>']
    if glow:
        s.append(f'<rect x="1" y="{h - 4}" width="{w - 2}" height="3" rx="1.5" fill="url(#neon)"/>')
    return ''.join(s)


def text(x, y, content, size=22, fill=TXT, weight=400, align='start', mono=False, extra=''):
    return (f'<text x="{x}" y="{y}" fill="{fill}" font-family="{MONO if mono else SANS}" font-size="{size}" '
            f'font-weight="{weight}" text-anchor="{align}" {extra}>{escape(str(content))}</text>')


def smooth(pts, lo, hi):
    """Catmull-Rom spline through pts as cubic Beziers, kept inside [lo, hi]."""
    d = f'M{pts[0][0]:.1f} {pts[0][1]:.1f}'
    for i in range(len(pts) - 1):
        p0, p1, p2 = pts[max(i - 1, 0)], pts[i], pts[i + 1]
        p3 = pts[min(i + 2, len(pts) - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, min(hi, max(lo, p1[1] + (p2[1] - p0[1]) / 6)))
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, min(hi, max(lo, p2[1] - (p3[1] - p1[1]) / 6)))
        d += f'C{c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}'
    return d


# ------------------------------------------------------------------ hero
def hero():
    W, H = 1200, 440
    rng = random.Random(7)
    sizes, xs = [4, 6, 7, 6, 3], [690, 800, 910, 1020, 1130]
    cols = [CYAN, BLUE, VIOLET, '#c084fc', PINK]
    layers = []
    for n, x in zip(sizes, xs):
        gap = min(54, 330 / n)
        layers.append([(x, 222 + (i - (n - 1) / 2) * gap) for i in range(n)])
    edges = [(a, b) for l1, l2 in zip(layers, layers[1:]) for a in l1 for b in l2]
    live = set(rng.sample(range(len(edges)), 36))
    css = ('.sig{stroke-opacity:.7}' + MOTION % (
        '.sig{stroke-dasharray:10 70;animation:flow 2.6s linear infinite}@keyframes flow{to{stroke-dashoffset:-80}}'
        '.n{animation:pulse 2.8s ease-in-out infinite}@keyframes pulse{50%{opacity:.4}}'
        '.type{animation:type var(--d) steps(var(--s)) var(--w) both}'
        '@keyframes type{from{clip-path:inset(0 100% 0 0)}to{clip-path:inset(0 0 0 0)}}'
        '.curw{animation:show .01s linear 5.6s both}@keyframes show{from{opacity:0}to{opacity:1}}'
        '.cur{animation:blink 1s steps(2) infinite}@keyframes blink{50%{opacity:0}}'))
    defs = (f'<radialGradient id="g1" cx=".75" cy=".5" r=".5"><stop stop-color="{VIOLET}" stop-opacity=".30"/>'
            f'<stop offset="1" stop-color="{VIOLET}" stop-opacity="0"/></radialGradient>'
            f'<radialGradient id="g2" cx=".1" cy="1" r=".5"><stop stop-color="{CYAN}" stop-opacity=".18"/>'
            f'<stop offset="1" stop-color="{CYAN}" stop-opacity="0"/></radialGradient>')
    s = [svg(W, H, 'Sldxy · Data Science & CS Engineering Student · Full-Stack Developer · AI Enthusiast', defs, css),
         panel(W, H), f'<rect width="{W}" height="{H}" rx="20" fill="url(#g1)"/><rect width="{W}" height="{H}" rx="20" fill="url(#g2)"/>']
    for i, (a, b) in enumerate(edges):
        if i in live:
            col = cols[[l[0][0] for l in layers].index(a[0])]
            s.append(f'<line class="sig" x1="{a[0]}" y1="{a[1]:.1f}" x2="{b[0]}" y2="{b[1]:.1f}" stroke="{col}" stroke-width="1.8" '
                     f'style="animation-delay:-{rng.uniform(0, 2.6):.2f}s;animation-duration:{rng.uniform(2.2, 3.4):.2f}s"/>')
        else:
            s.append(f'<line x1="{a[0]}" y1="{a[1]:.1f}" x2="{b[0]}" y2="{b[1]:.1f}" stroke="#3a4a73" stroke-opacity=".38"/>')
    for li, layer in enumerate(layers):
        for x, y in layer:
            s.append(f'<g class="n" style="animation-delay:{li * .35 + rng.uniform(0, .5):.2f}s">'
                     f'<circle cx="{x}" cy="{y:.1f}" r="17" fill="{cols[li]}" opacity=".14"/>'
                     f'<circle cx="{x}" cy="{y:.1f}" r="8.5" fill="{BG}" stroke="{cols[li]}" stroke-width="2.5"/>'
                     f'<circle cx="{x}" cy="{y:.1f}" r="3.2" fill="{cols[li]}"/></g>')
    for x, label in zip(xs, ['input', 'hidden', 'hidden', 'hidden', 'output']):
        s.append(text(x, 408, label, 13, DIM, 400, 'middle', True))
    s.append(text(64, 112, '// hello, world', 20, DIM, 400, 'start', True))
    s.append(text(60, 226, 'Sldxy', 128, 'url(#neon)', 800, 'start', False, 'letter-spacing="-2"'))
    lines = ['Data Science & CS Engineering Student', 'Full-Stack Developer', 'AI Enthusiast']
    delays = [0.4, 2.2, 4.0]
    for i, (line, wait) in enumerate(zip(lines, delays)):
        y = 292 + i * 40
        n = len(line) + 2
        s.append(f'<g class="type" style="--d:1.6s;--s:{n};--w:{wait}s">'
                 f'{text(64, y, ">", 24, CYAN, 700, "start", True)}'
                 f'{text(94, y, line, 24, TXT, 400, "start", True)}</g>')
    cx = 94 + len(lines[-1]) * 14.4 + 6
    s.append(f'<g class="curw"><rect class="cur" x="{cx:.1f}" y="{292 + 80 - 20}" width="12" height="25" fill="{CYAN}"/></g>')
    return ''.join(s) + '</svg>'


# ------------------------------------------------------------------ about
def about():
    W, H = 1200, 336
    rows = [
        [('class ', PINK), ('Sldxy', CYAN), (':', TXT)],
        [('    role   = ', TXT), ('"Data Science & CS Engineering Student"', LIME)],
        [('    builds = ', TXT), ('["Full-Stack apps", "AI models"]', LIME)],
        [('    loves  = ', TXT), ('["clean data", "rainy trails"]', LIME)],
        [('    status = ', TXT), ('"always training"', LIME)],
        [('', TXT)],
        [('me ', TXT), ('= ', PINK), ('Sldxy', CYAN), ('()', TXT)],
        [('me', TXT), ('.run()', TXT), ('   # ▶ keep shipping', DIM)],
    ]
    s = [svg(W, H, 'About: a Python class describing Sldxy and three focus areas'),
         f'<rect x="1" y="1" width="718" height="{H - 2}" rx="18" fill="#0a1226" stroke="{LINE}"/>',
         f'<path d="M1 54H719" stroke="{LINE}"/><circle cx="34" cy="28" r="7" fill="#ff5f57"/>'
         f'<circle cx="58" cy="28" r="7" fill="#febc2e"/><circle cx="82" cy="28" r="7" fill="#28c840"/>',
         text(360, 34, 'about.py', 16, DIM, 400, 'middle', True)]
    for i, row in enumerate(rows):
        y = 94 + i * 31
        s.append(text(40, y, i + 1, 17, '#3d4c72', 400, 'end', True))
        spans = ''.join(f'<tspan fill="{c}">{escape(t)}</tspan>' for t, c in row)
        s.append(f'<text x="62" y="{y}" font-family="{MONO}" font-size="19" xml:space="preserve">{spans}</text>')
    tiles = [('Data Science', 'wrangle · model · visualize', CYAN, 'bars'),
             ('Full-Stack', 'front end · back end · ship', VIOLET, 'window'),
             ('AI', 'learn · predict · iterate', PINK, 'neuron')]
    for i, (title, sub, col, icon) in enumerate(tiles):
        x, y = 744, 2 + i * 112
        s.append(f'<rect x="{x}" y="{y}" width="454" height="100" rx="16" fill="{PANEL}" stroke="{LINE}"/>'
                 f'<rect x="{x}" y="{y + 18}" width="4" height="64" rx="2" fill="{col}"/>')
        ix, iy = x + 34, y + 26
        if icon == 'bars':
            s.append(''.join(f'<rect x="{ix + k * 20}" y="{iy + 48 - h}" width="13" height="{h}" rx="3" fill="{col}" opacity="{.5 + k * .25}"/>'
                             for k, h in enumerate([20, 34, 48])))
        elif icon == 'window':
            s.append(f'<rect x="{ix}" y="{iy + 2}" width="58" height="46" rx="8" fill="none" stroke="{col}" stroke-width="3"/>'
                     f'<path d="M{ix} {iy + 16}H{ix + 58}" stroke="{col}" stroke-width="3"/>'
                     f'<circle cx="{ix + 10}" cy="{iy + 9}" r="2.4" fill="{col}"/><circle cx="{ix + 19}" cy="{iy + 9}" r="2.4" fill="{col}"/>')
        else:
            pts = [(ix + 6, iy + 10), (ix + 6, iy + 40), (ix + 30, iy + 25), (ix + 54, iy + 25)]
            s.append(''.join(f'<path d="M{pts[a][0]} {pts[a][1]}L{pts[b][0]} {pts[b][1]}" stroke="{col}" stroke-width="2.5" opacity=".7"/>'
                             for a, b in [(0, 2), (1, 2), (2, 3)]))
            s.append(''.join(f'<circle cx="{px}" cy="{py}" r="7" fill="{BG}" stroke="{col}" stroke-width="3"/>' for px, py in pts))
        s.append(text(x + 118, y + 44, title, 27, TXT, 700))
        s.append(text(x + 118, y + 72, sub, 16, DIM, 400, 'start', True))
    return ''.join(s) + '</svg>'


# ------------------------------------------------------------------ pipeline
def pipeline():
    W, H = 1200, 190
    stages = [('DATA', 'collect & clean', CYAN), ('FEATURES', 'engineer & explore', BLUE),
              ('MODEL', 'train & evaluate', VIOLET), ('APP', 'build & deploy', PINK)]
    css = MOTION % ('.flow{animation:flow 1.2s linear infinite}@keyframes flow{to{stroke-dashoffset:-20}}'
                    '.node{animation:glow 4s ease-in-out infinite}@keyframes glow{0%,100%{opacity:.75}50%{opacity:1}}')
    s = [svg(W, H, 'My route: data, features, model, app', css=css), panel(W, H, False)]
    w, gap, x0 = 226, 62, 52
    for i, (name, sub, col) in enumerate(stages):
        x = x0 + i * (w + gap)
        s.append(f'<g class="node" style="animation-delay:{i}s"><rect x="{x}" y="46" width="{w}" height="84" rx="18" fill="{PANEL}" stroke="{col}" stroke-width="2"/>'
                 f'<circle cx="{x + 30}" cy="88" r="9" fill="{col}"/><circle cx="{x + 30}" cy="88" r="15" fill="none" stroke="{col}" opacity=".35"/></g>')
        s.append(text(x + 56, 84, name, 24, TXT, 800, 'start', False, 'letter-spacing="1"'))
        s.append(text(x + 56, 110, sub, 15, DIM, 400, 'start', True))
        s.append(text(x + 14, 30, f'0{i + 1}', 15, col, 400, 'start', True))
        if i < 3:
            ax = x + w + 8
            s.append(f'<path class="flow" d="M{ax} 88H{ax + gap - 16}" stroke="{col}" stroke-width="3" stroke-dasharray="10 10" stroke-linecap="round"/>'
                     f'<path d="M{ax + gap - 22} 80l10 8 -10 8" fill="none" stroke="{stages[i + 1][2]}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>')
    s.append(text(W / 2, 166, 'every project follows this route', 15, DIM, 400, 'middle', True))
    return ''.join(s) + '</svg>'


# ------------------------------------------------------------------ training curve (live)
def curve(weeks):
    W, H = 1200, 440
    vals = [n for _, n in weeks]
    peak, total = max(vals), sum(vals)
    active = sum(1 for v in vals if v)
    left, right, top, base = 96, 1150, 150, 340
    step = (right - left) / (len(vals) - 1)
    pts = [(left + i * step, base - (base - top) * v / max(1, peak)) for i, v in enumerate(vals)]
    avg = [sum(vals[max(0, i - 2):i + 1]) / len(vals[max(0, i - 2):i + 1]) for i in range(len(vals))]
    apts = [(left + i * step, base - (base - top) * v / max(1, peak)) for i, v in enumerate(avg)]
    d, da = smooth(pts, top, base), smooth(apts, top, base)
    peak_i = max(i for i, v in enumerate(vals) if v == peak)
    css = MOTION % ('.draw{stroke-dasharray:1;animation:draw 2.8s ease-out both}@keyframes draw{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}'
                    '.fade{animation:fade 2.8s ease-out both}@keyframes fade{from{opacity:0}}'
                    '.ping{transform-box:fill-box;transform-origin:center;animation:ping 2s ease-out infinite}'
                    '@keyframes ping{from{transform:scale(.7);opacity:.9}to{transform:scale(2.8);opacity:0}}')
    defs = (f'<linearGradient id="area" x2="0" y2="1"><stop stop-color="{CYAN}" stop-opacity=".38"/>'
            f'<stop offset="1" stop-color="{VIOLET}" stop-opacity="0"/></linearGradient>'
            f'<linearGradient id="line" gradientUnits="userSpaceOnUse" x1="{left}" x2="{right}"><stop stop-color="{CYAN}"/>'
            f'<stop offset=".55" stop-color="{VIOLET}"/><stop offset="1" stop-color="{PINK}"/></linearGradient>'
            '<filter id="soft" x="-10%" y="-40%" width="120%" height="180%"><feGaussianBlur stdDeviation="6"/></filter>')
    s = [svg(W, H, f'Training curve: {total} contributions over 26 weeks, best week {peak}', defs, css), panel(W, H),
         text(44, 62, 'Training curve', 34, TXT, 700), text(44, 92, 'GitHub activity per week · last 26 epochs', 17, DIM, 400, 'start', True)]
    for i, (label, value, col) in enumerate([('total', f'{total:,}', CYAN), ('best week', peak, VIOLET), ('active', f'{active}/26', PINK)]):
        x = 700 + i * 152
        s.append(f'<rect x="{x}" y="34" width="140" height="64" rx="12" fill="{PANEL}" stroke="{LINE}"/>')
        s.append(text(x + 70, 58, label, 13, DIM, 400, 'middle', True))
        s.append(text(x + 70, 86, value, 26, col, 700, 'middle'))
    for k in range(4):
        y = base - (base - top) * k / 3
        s.append(f'<path d="M{left} {y:.1f}H{right}" stroke="#1f2b49" stroke-dasharray="3 7"/>')
        s.append(text(left - 14, y + 5, round(peak * k / 3), 14, DIM, 400, 'end', True))
    area = d + f'L{pts[-1][0]:.1f} {base}L{pts[0][0]:.1f} {base}Z'
    s.append(f'<path class="fade" d="{area}" fill="url(#area)"/>')
    s.append(f'<path d="{da}" fill="none" stroke="{VIOLET}" stroke-width="2" stroke-dasharray="6 6" opacity=".8"/>')
    s.append(f'<path class="draw" d="{d}" fill="none" stroke="url(#line)" stroke-width="10" opacity=".45" filter="url(#soft)" pathLength="1"/>')
    s.append(f'<path class="draw" d="{d}" fill="none" stroke="url(#line)" stroke-width="3.5" stroke-linecap="round" pathLength="1"/>')
    for i, (x, y) in enumerate(pts):
        if i % 5 == 0:
            s.append(text(f'{x:.1f}', base + 30, weeks[i][0].strftime('%d %b'), 14, DIM, 400, 'middle', True))
        if i not in (peak_i, len(pts) - 1):
            s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="{BG}" stroke="{CYAN}" stroke-width="2"/>')
    px, py = pts[peak_i]
    tag = f'best epoch · {peak}'
    tw = len(tag) * 9.4 + 24
    tx = min(max(px - tw / 2, 20), W - tw - 20)
    s.append(f'<path d="M{px:.1f} {py - 10:.1f}V{py - 30:.1f}" stroke="{PINK}" stroke-width="2"/>')
    s.append(f'<rect x="{tx:.1f}" y="{py - 62:.1f}" width="{tw:.1f}" height="32" rx="16" fill="{PANEL}" stroke="{PINK}" stroke-width="1.5"/>')
    s.append(text(f'{tx + tw / 2:.1f}', py - 41, tag, 15, TXT, 700, 'middle', True))
    s.append(f'<circle class="ping" cx="{px:.1f}" cy="{py:.1f}" r="7" fill="none" stroke="{PINK}" stroke-width="2"/>'
             f'<circle cx="{px:.1f}" cy="{py:.1f}" r="7" fill="{PINK}" stroke="{BG}" stroke-width="3"/>')
    lx, ly = pts[-1]
    if peak_i != len(pts) - 1:
        s.append(f'<circle class="ping" cx="{lx:.1f}" cy="{ly:.1f}" r="6" fill="none" stroke="{LIME}" stroke-width="2"/>'
                 f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="6" fill="{LIME}" stroke="{BG}" stroke-width="3"/>')
        s.append(text(f'{lx:.1f}', ly - 18, 'now', 14, LIME, 700, 'middle', True))
    s.append(f'<path d="M{left} 404H{left + 28}" stroke="url(#line)" stroke-width="3.5" stroke-linecap="round"/>')
    s.append(text(left + 38, 409, 'activity', 14, DIM, 400, 'start', True))
    s.append(f'<path d="M{left + 130} 404H{left + 158}" stroke="{VIOLET}" stroke-width="2" stroke-dasharray="6 6"/>')
    s.append(text(left + 168, 409, '3-week trend', 14, DIM, 400, 'start', True))
    return ''.join(s) + '</svg>'


# ------------------------------------------------------------------ feature importance (live)
def stack(languages):
    languages = languages[:6]
    most = languages[0][1]
    total = sum(c for _, c in languages)
    W, H = 1200, 120 + 56 * len(languages)
    css = MOTION % '.bar{transform-box:fill-box;transform-origin:left;animation:grow 1.3s cubic-bezier(.2,.8,.2,1) both}@keyframes grow{from{transform:scaleX(0)}}'
    defs = ''.join(f'<linearGradient id="b{i}" x2="1"><stop stop-color="{LANG_COLORS.get(n, CYAN)}" stop-opacity=".55"/>'
                   f'<stop offset="1" stop-color="{LANG_COLORS.get(n, CYAN)}"/></linearGradient>' for i, (n, _) in enumerate(languages))
    s = [svg(W, H, 'Feature importance by language: ' + ', '.join(f'{n} ({c})' for n, c in languages), defs, css), panel(W, H),
         text(44, 62, 'Feature importance', 34, TXT, 700),
         text(44, 92, 'main language of each public repo', 17, DIM, 400, 'start', True)]
    for i, (name, count) in enumerate(languages):
        y = 128 + i * 56
        w = max(34, 700 * count / most)
        col = LANG_COLORS.get(name, CYAN)
        s.append(f'<circle cx="62" cy="{y + 12}" r="6" fill="{col}"/>')
        s.append(text(80, y + 19, clean(name, 16), 21, TXT, 700))
        s.append(f'<rect x="290" y="{y + 2}" width="700" height="20" rx="10" fill="#17223d"/>')
        s.append(f'<rect class="bar" x="290" y="{y + 2}" width="{w:.1f}" height="20" rx="10" fill="url(#b{i})" style="animation-delay:{i * .12:.2f}s"/>')
        s.append(text(1016, y + 19, f'{100 * count / total:.0f}%', 20, TXT, 700, 'start', True))
        s.append(text(1156, y + 19, f'{count} repo{"s" if count != 1 else ""}', 14, DIM, 400, 'end', True))
    return ''.join(s) + '</svg>'


# ------------------------------------------------------------------ experiment cards (live)
def run_card(repo, index):
    W, H = 600, 170
    name = clean(repo['name'], 30)
    lines = textwrap.wrap(clean(repo['desc'], 120), 56)[:2] or ['Open the repository to explore it.']
    if len(textwrap.wrap(clean(repo['desc'], 120), 56)) > 2:
        lines[1] = lines[1][:54].rstrip() + '…'
    lang = clean(repo['lang'], 18)
    day = date.fromisoformat(repo['day']).strftime('%d %b %Y')
    col = LANG_COLORS.get(repo['lang'], CYAN)
    css = MOTION % '.live{animation:blink 1.6s ease-in-out infinite}@keyframes blink{50%{opacity:.3}}'
    s = [svg(W, H, repo['name'], css=css),
         f'<rect x="6.5" y="6.5" width="587" height="157" rx="18" fill="{PANEL}" stroke="{LINE}"/>',
         f'<rect x="6.5" y="6.5" width="587" height="157" rx="18" fill="url(#dots)"/>',
         f'<path d="M26 7H574" stroke="url(#neon)" stroke-width="3" stroke-linecap="round"/>',
         text(32, 44, f'exp_{index + 1:02d}', 15, CYAN, 700, 'start', True)]
    if index == 0:
        s.append(f'<circle class="live" cx="112" cy="39" r="4.5" fill="{LIME}"/>' + text(124, 44, 'latest', 14, LIME, 400, 'start', True))
    s.append(text(570, 44, day, 14, DIM, 400, 'end', True))
    s.append(text(32, 82, name, 26, TXT, 700))
    for i, line in enumerate(lines):
        s.append(text(32, 106 + i * 20, line, 15, DIM))
    cx = 32
    if lang:
        w = 34 + len(lang) * 8.6
        s.append(f'<rect x="{cx}" y="134" width="{w:.1f}" height="26" rx="13" fill="{col}" fill-opacity=".16" stroke="{col}" stroke-opacity=".7"/>'
                 f'<circle cx="{cx + 15}" cy="147" r="5" fill="{col}"/>' + text(f'{cx + 27}', 152, lang, 14, TXT, 400, 'start', True))
        cx += w + 12
    if repo['stars']:
        s.append(text(cx + 2, 152, f'★ {repo["stars"]}', 15, '#ffd166', 700, 'start', True))
    s.append(text(570, 152, 'open →', 15, CYAN, 700, 'end', True))
    return ''.join(s) + '</svg>'


# ------------------------------------------------------------------ footer
def footer():
    W, H = 1200, 200
    css = MOTION % ('.type{animation:type 2.2s steps(34) .3s both}@keyframes type{from{clip-path:inset(0 100% 0 0)}to{clip-path:inset(0 0 0 0)}}'
                    '.shine{animation:shine 2.4s linear infinite}@keyframes shine{from{transform:translateX(-200px)}to{transform:translateX(820px)}}'
                    '.cur{animation:blink 1s steps(2) infinite}@keyframes blink{50%{opacity:0}}')
    s = [svg(W, H, 'model.fit(curiosity, epochs=None): still training', css=css), panel(W, H),
         '<g class="type">' + text(600, 84, '>>> model.fit(curiosity, epochs=None)', 32, TXT, 400, 'middle', True) + '</g>',
         f'<rect class="cur" x="{600 + 34 * 9.6 + 8:.1f}" y="58" width="14" height="32" fill="{CYAN}"/>',
         f'<rect x="190" y="118" width="820" height="12" rx="6" fill="#17223d"/>',
         '<clipPath id="bar"><rect x="190" y="118" width="820" height="12" rx="6"/></clipPath>',
         f'<g clip-path="url(#bar)"><rect x="190" y="118" width="640" height="12" fill="url(#neon)"/>'
         f'<rect class="shine" x="190" y="118" width="120" height="12" fill="#ffffff" opacity=".28"/></g>',
         text(600, 164, 'Epoch ∞ · still training · see you in the next commit', 16, DIM, 400, 'middle', True)]
    return ''.join(s) + '</svg>'


# ------------------------------------------------------------------ README wiring
def update(root, weeks, repos):
    readme = root / 'README.md'
    current = readme.read_text(encoding='utf8')
    assets = root / 'assets'
    start, end = '<!-- neural:start -->', '<!-- neural:end -->'
    if current.count(start) != 1 or current.count(end) != 1:
        raise ValueError('Missing or duplicate README markers')
    for old in list(assets.glob('run-?.svg')) + [assets / 'stack.svg', assets / 'curve.svg']:
        old.unlink(missing_ok=True)
    lines = [start]
    if weeks is not None:
        vals = [n for _, n in weeks]
        (assets / 'curve.svg').write_text(curve(weeks), encoding='utf8')
        lines += ['<h3 align="center">Training curve</h3>',
                  f'<img src="assets/curve.svg" width="100%" alt="{sum(vals)} contributions over 26 weeks. Best week: {max(vals)}.">']
    langs = Counter(r['lang'] for r in (repos or []) if r['lang']).most_common(6)
    if langs:
        (assets / 'stack.svg').write_text(stack(langs), encoding='utf8')
        lines += ['<h3 align="center">Feature importance</h3>',
                  '<img src="assets/stack.svg" width="100%" alt="Main languages of my public repositories: '
                  + escape(', '.join(f'{n} ({c})' for n, c in langs), quote=True) + '.">']
    recent = (repos or [])[:4]
    if recent:
        lines.append('<h3 align="center">Experiments</h3>')
        cards = []
        for i, repo in enumerate(recent):
            (assets / f'run-{i}.svg').write_text(run_card(repo, i), encoding='utf8')
            alt = escape(' · '.join(filter(None, [repo['name'], repo['lang'], repo['day']])), quote=True)
            cards.append(f'<a href="https://github.com/{OWNER}/{repo["name"]}"><img width="49.5%" src="assets/run-{i}.svg" alt="{alt}"></a>')
        lines.append('<p align="center">' + ''.join(cards) + '</p>')
    lines.append(end)
    readme.write_text(current.split(start)[0] + '\n\n'.join(lines) + current.split(end)[1], encoding='utf8')


def draw_static(root):
    for name, fn in [('hero', hero), ('about', about), ('pipeline', pipeline), ('footer', footer)]:
        (root / 'assets' / f'{name}.svg').write_text(fn(), encoding='utf8')


if __name__ == '__main__':
    draw_static(ROOT)
    try:
        repos = repositories()
    except Exception as error:
        print('::warning::Repositories unavailable.', type(error).__name__)
        repos = []
    try:
        weeks = calendar()
    except Exception as error:
        print('::warning::Calendar unavailable, skipping the training curve.', type(error).__name__)
        weeks = None
    update(ROOT, weeks, repos)
