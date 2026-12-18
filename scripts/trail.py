"""Draw Sldxy's rainy mountain trail: animated SVGs driven by public GitHub data.

Python 3.10+, standard library only.
  header.svg  - trail-sign chips with a marching path        (static, drawn every run)
  footer.svg  - pine forest, rain and a hiker walking home   (static, drawn every run)
  route.svg   - illustrated fallback ridge                   (static, drawn every run)
  ridge.svg   - 26 weeks of contributions as a mountain ridge (live)
  stack.svg   - languages across public repos as peaks        (live)
  stop-N.svg  - recent project waypoints                      (live)
Every animation is wrapped in prefers-reduced-motion, so the still frame is always complete.
"""
import json
import os
import random
import re
from collections import Counter
from datetime import date, timedelta, datetime, timezone
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen

OWNER = 'Sldxy'
ROOT = Path(__file__).resolve().parents[1]
GOLD, WHITE, DIM, NIGHT, EMBER = '#ffcb5c', '#f3f6ee', '#b2ccca', '#10242b', '#ff9d4d'
LANG_COLORS = {
    'Python': '#4b8bbe', 'JavaScript': '#f1e05a', 'TypeScript': '#3b82c4', 'HTML': '#e34c26',
    'CSS': '#7b5bd6', 'Java': '#e08a2e', 'C': '#8a94a6', 'C++': '#e0557a', 'C#': '#5cae4e',
    'Jupyter Notebook': '#f37726', 'Shell': '#89e051', 'PHP': '#8892bf', 'Go': '#00add8',
    'Rust': '#dea584', 'Kotlin': '#a97bff', 'Dart': '#00b4ab', 'R': '#198ce7', 'SQL': '#e38c00',
    'Vue': '#41b883', 'SCSS': '#c6538c', 'Swift': '#f05138', 'MATLAB': '#e16737',
}
FALLBACK_COLOR = '#6fb3a8'
RAIN_CSS = ''


# ---------------------------------------------------------------- GitHub data
def request(endpoint, body=None):
    token = os.environ.get('GH_TOKEN')
    headers = {'Accept': 'application/vnd.github+json', 'User-Agent': OWNER + '-trail'}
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
    today = datetime.now(timezone.utc).date()
    start = today - timedelta(days=181)  # include today in the latest seven-day window
    return [(start + timedelta(weeks=i),
             sum(counts.get(start + timedelta(weeks=i, days=j), 0) for j in range(7)))
            for i in range(26)]


def repositories():
    """Every eligible public repo, newest push first."""
    found, page = [], 1
    while page <= 3:
        items = request(f'users/{OWNER}/repos?type=owner&sort=pushed&direction=desc&per_page=100&page={page}')
        for repo in items:
            name = repo['name']
            if (repo['private'] or repo['fork'] or repo['archived'] or repo['disabled']
                    or name.lower() in (OWNER.lower(), '.github') or not repo['pushed_at']
                    or not re.fullmatch(r'[A-Za-z0-9_.-]+', name) or name in {'.', '..'}):
                continue
            found.append({'name': name, 'lang': repo['language'] or '',
                          'day': repo['pushed_at'][:10], 'desc': repo.get('description') or '',
                          'stars': repo.get('stargazers_count') or 0})
        if len(items) < 100:
            break
        page += 1
    return sorted(found, key=lambda r: r['day'], reverse=True)


# ---------------------------------------------------------------- drawing helpers
def clean(value, limit):
    """Keep characters every system font can draw, then trim to a width budget."""
    keep = ''.join(c for c in value if ord(c) < 0x250 or c in '–—‘’“”…·•')
    keep = ' '.join(keep.split())
    return keep if len(keep) <= limit else keep[:limit - 1].rstrip() + '…'


def svg(w, h, title, defs=''):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<title>{escape(title)}</title><defs>{defs}</defs>')


def text(x, y, content, size=24, fill=WHITE, weight=400, align='start', mono=False, extra=''):
    font = 'ui-monospace, Menlo, Consolas, monospace' if mono else 'Arial, Helvetica, sans-serif'
    return (f'<text x="{x}" y="{y}" fill="{fill}" font-family="{font}" font-size="{size}" '
            f'font-weight="{weight}" text-anchor="{align}" {extra}>{escape(str(content))}</text>')


def path(d, col, sw=2, extra=''):
    return f'<path d="{d}" stroke="{col}" stroke-width="{sw}" fill="none" {extra}/>'


def hill(anchors, scale, rng):
    """Jagged ridge that passes exactly through every anchor."""
    def line(a, b, s):
        x, y = a
        u, v = b
        if u - x < 4:
            return f'L{u:.1f} {v:.1f}'
        m = ((u + x) / 2, (y + v) / 2 + s * rng.uniform(-1, 1))
        return line(a, m, s * .63) + line(m, b, s * .63)
    return f'M{anchors[0][0]} {anchors[0][1]}' + ''.join(line(a, b, scale) for a, b in zip(anchors, anchors[1:]))


def rain(rng, name, tile, count, sw, opacity, seconds, length, height):
    """One tiling layer of rain. Returns (css, markup)."""
    dx = -tile * .25
    drops = ''.join(f'M{rng.randrange(-100, 1300)} {rng.randrange(tile - length)}l{-length * .25:.1f} {length}'
                    for _ in range(count))
    css = (f'.{name}{{animation:fall-{name} {seconds}s linear infinite}}'
           f'@keyframes fall-{name}{{to{{transform:translate({dx:.1f}px,{tile}px)}}}}')
    rows = ''.join(path(drops, '#dbe9ef', sw, f'transform="translate({dx * r:.1f} {tile * r})"')
                   for r in range(-2, height // tile + 3))
    return css, f'<g class="{name}" opacity="{opacity}">{rows}</g>'


def hiker(x, y, k=1.0, bob=True):
    """The yellow-jacket hiker from the banner. (x, y) is where the boots touch."""
    body = ('<path d="M-5 0V-13M5 0V-13" stroke="#31525a" stroke-width="4.5" stroke-linecap="round"/>'
            '<path d="M11 -22L17 2" stroke="#9aa9a6" stroke-width="2" stroke-linecap="round"/>'
            '<rect x="-15" y="-29" width="9" height="15" rx="3.5" fill="#1b3037"/>'
            f'<rect x="-9" y="-31" width="18" height="20" rx="7" fill="{GOLD}"/>'
            f'<circle cx="1" cy="-38" r="7" fill="{GOLD}"/>'
            '<circle cx="3.6" cy="-37.5" r="3.3" fill="#d9a77a"/>')
    inner = f'<g class="{"bob" if bob else ""}">{body}</g>'
    return f'<g transform="translate({x} {y}) scale({k})">{inner}</g>'


def pine(x, base, h, fill):
    w = h * .21
    y1, y2 = base - h * .55, base - h * .22
    return (f'<path d="M{x:.1f} {base - h:.1f}L{x + w * .55:.1f} {y1:.1f}H{x + w * .3:.1f}L{x + w * .8:.1f} {y2:.1f}'
            f'H{x + w * .45:.1f}L{x + w:.1f} {base}H{x - w:.1f}L{x - w * .45:.1f} {y2:.1f}H{x - w * .8:.1f}'
            f'L{x - w * .3:.1f} {y1:.1f}H{x - w * .55:.1f}Z" fill="{fill}"/>')


MOTION = '@media(prefers-reduced-motion:no-preference){%s}'


# ---------------------------------------------------------------- header & footer
def header():
    labels = ['Data Science & CS Engineering Student', 'Full-Stack Developer', 'AI Enthusiast']
    size, gap = 21, 46
    est = lambda s: 70 + len(s) * .6 * size
    total = sum(est(s) for s in labels) + gap * 2
    while total > 1150:
        size -= .5
        total = sum(est(s) for s in labels) + gap * 2
    x = (1200 - total) / 2
    css = MOTION % '.march{animation:march 1.1s linear infinite}@keyframes march{to{stroke-dashoffset:-9}}'
    s = [svg(1200, 130, 'Data Science & CS Engineering Student · Full-Stack Developer · AI Enthusiast',
             '<linearGradient id="band" x2="1"><stop stop-color="#0c1b21"/><stop offset=".5" stop-color="#17343a"/>'
             f'<stop offset="1" stop-color="#0c1b21"/></linearGradient><style>{css}</style>'),
         '<rect width="1200" height="130" fill="url(#band)"/>',
         path('M0 65H1200', GOLD, 2, 'stroke-dasharray="4 5" opacity=".45" class="march"')]
    for label in labels:
        w = est(label)
        s.append(f'<rect x="{x:.1f}" y="38" width="{w:.1f}" height="54" rx="27" fill="#0b181e" stroke="{GOLD}" '
                 f'stroke-opacity=".7" stroke-width="2"/>')
        s.append(f'<circle cx="{x + 28:.1f}" cy="65" r="6" fill="{GOLD}"/>')
        s.append(text(f'{x + 48:.1f}', 72, label, round(size, 1), WHITE, 700))
        x += w + gap
    return ''.join(s) + '</svg>'


def footer():
    rng = random.Random(11)
    H = 210
    r_css, r_svg = rain(rng, 'drizzle', 70, 30, 1.1, .2, 1.4, 11, H)
    css = MOTION % (r_css + '.walk{animation:walk 42s linear infinite}@keyframes walk{from{transform:translateX(-160px)}'
                    'to{transform:translateX(1180px)}}.bob{animation:bob 1.3s ease-in-out infinite alternate}'
                    '@keyframes bob{to{transform:translateY(-2.5px)}}')
    s = [svg(1200, H, 'See you on the trail.',
             '<linearGradient id="fsky" x2="0" y2="1"><stop stop-color="#10242b"/><stop offset="1" stop-color="#3b6460"/>'
             f'</linearGradient><radialGradient id="fglow" cx=".5" cy="1" r=".6"><stop stop-color="{EMBER}" stop-opacity=".35"/>'
             f'<stop offset="1" stop-color="{EMBER}" stop-opacity="0"/></radialGradient><style>{css}</style>'),
         f'<rect width="1200" height="{H}" fill="url(#fsky)"/><rect width="1200" height="{H}" fill="url(#fglow)"/>', r_svg]
    for row, (col, lo, hi, n) in enumerate([('#274b4d', 60, 110, 30), ('#14302f', 70, 130, 24), ('#081a1f', 55, 120, 20)]):
        for i in range(n):
            s.append(pine(i * 1200 / n + rng.uniform(-18, 18), H - 14 + row * 3, rng.uniform(lo, hi), col))
    s.append(f'<rect y="{H - 18}" width="1200" height="18" fill="#05131a"/>')
    s.append(path(f'M0 {H - 9}H1200', GOLD, 2, 'stroke-dasharray="3 7" opacity=".5"'))
    s.append(text(600, 62, 'See you on the trail.', 36, WHITE, 700, 'middle'))
    s.append(text(600, 90, 'keep climbing', 19, DIM, 400, 'middle', True, 'letter-spacing="4"'))
    s.append(f'<g class="walk"><g transform="translate(180 0)">{hiker(0, H - 12, 1.0)}</g></g>')
    return ''.join(s) + '</svg>'


# ---------------------------------------------------------------- hero ridge
def mountain(weeks=None):
    live = weeks is not None
    vals = [n for _, n in weeks] if live else []
    peak = max(vals, default=0)
    H = 400
    rng = random.Random(727)
    title = 'Weekly contributions' if live else 'From data to applications'
    far_css, far = rain(rng, 'far', 60, 44, 1.0, .15, 1.7, 10, H)
    near_css, near = rain(rng, 'near', 90, 24, 1.9, .26, .95, 21, H)
    css = MOTION % (far_css + near_css +
                    '.cloud{animation:drift 20s ease-in-out infinite alternate}'
                    '.mist{animation:drift2 26s ease-in-out infinite alternate}'
                    '@keyframes drift{to{transform:translateX(70px)}}@keyframes drift2{to{transform:translateX(-90px)}}'
                    '.bob{animation:bob 1.3s ease-in-out infinite alternate}@keyframes bob{to{transform:translateY(-2.5px)}}'
                    '.draw{stroke-dasharray:1;animation:draw 3s ease-out both}'
                    '@keyframes draw{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}'
                    '.rise{animation:rise 3s ease-out both}@keyframes rise{from{opacity:0}}'
                    '.ping{transform-box:fill-box;transform-origin:center;animation:ping 2.2s ease-out infinite}'
                    '@keyframes ping{from{transform:scale(.7);opacity:.9}to{transform:scale(3);opacity:0}}'
                    '.flash{animation:flash 12s infinite}'
                    '@keyframes flash{0%,91%,100%{opacity:0}92%{opacity:.08}93%{opacity:0}94.5%{opacity:.13}96.5%{opacity:0}}')
    defs = (f'<linearGradient id="sky" x2="0" y2="1"><stop stop-color="#0a1a21"/><stop offset=".55" stop-color="#2b4d4f"/>'
            f'<stop offset="1" stop-color="#8d9b86"/></linearGradient>'
            f'<radialGradient id="glow" cx=".72" cy=".62" r=".5"><stop stop-color="{EMBER}" stop-opacity=".6"/>'
            f'<stop offset=".5" stop-color="{EMBER}" stop-opacity=".16"/><stop offset="1" stop-color="{EMBER}" stop-opacity="0"/></radialGradient>'
            '<linearGradient id="stone" x2="0" y2="1"><stop stop-color="#2f5d56"/><stop offset=".55" stop-color="#12302f"/>'
            '<stop offset="1" stop-color="#06151b"/></linearGradient>'
            f'<linearGradient id="rim" x2="0" y2="1"><stop stop-color="{GOLD}" stop-opacity=".30"/>'
            f'<stop offset=".22" stop-color="{GOLD}" stop-opacity="0"/></linearGradient>'
            '<filter id="blur" x="-20%" y="-50%" width="140%" height="200%"><feGaussianBlur stdDeviation="22"/></filter>'
            '<filter id="soft" x="-20%" y="-50%" width="140%" height="200%"><feGaussianBlur stdDeviation="5"/></filter>'
            f'<style>{css}</style>')
    s = [svg(1200, H, title, defs), f'<rect width="1200" height="{H}" fill="url(#sky)"/>',
         f'<rect width="1200" height="{H}" fill="url(#glow)"/>']
    # storm clouds drifting overhead
    s.append('<g class="cloud" filter="url(#blur)" fill="#08141a" opacity=".75">'
             '<ellipse cx="160" cy="14" rx="260" ry="46"/><ellipse cx="560" cy="0" rx="300" ry="52"/>'
             '<ellipse cx="980" cy="12" rx="270" ry="48"/><ellipse cx="1240" cy="30" rx="200" ry="40"/></g>')
    s.append(f'<rect width="1200" height="{H}" fill="#cfe4ff" opacity="0" class="flash"/>')
    # three parallax ranges, farthest first, with the farthest rim-lit by the glow
    for i, col in enumerate(['#6f8f87', '#46696a', '#26494d']):
        pts = [(50 * j, rng.randint(125, 238) + i * 36) for j in range(25)]
        d = hill(pts, 13, rng)
        s.append(f'<path d="{d}V{H}H0Z" fill="{col}" opacity=".7"/>')
        if i == 0:
            s.append(path(d, EMBER, 1.4, 'opacity=".35"'))
        if i < 2:
            s.append(f'<g class="mist" filter="url(#blur)" fill="#e3eee9" opacity=".20">'
                     f'<ellipse cx="{300 + i * 500}" cy="{250 + i * 38}" rx="380" ry="20"/>'
                     f'<ellipse cx="{900 - i * 400}" cy="{268 + i * 34}" rx="320" ry="16"/></g>')
    s.append(far)
    # the foreground ridge
    if live:
        pts = [(50 + j * 44, round(300 - 150 * v / max(1, peak), 1)) for j, v in enumerate(vals)]
        d = hill(pts, 4, rng)
    else:
        pts = [(50, 298), (220, 216), (375, 281), (590, 164), (790, 279), (963, 219), (1150, 306)]
        d = hill(pts, 12, rng)
    area = f'M0 {H}V{pts[0][1]}L' + d[1:] + f'L1200 {pts[-1][1]}V{H}Z'
    s.append(f'<path class="rise" d="{area}" fill="url(#stone)"/><path class="rise" d="{area}" fill="url(#rim)"/>')
    s.append(near)
    s.append(path(d, GOLD, 11, 'opacity=".4" filter="url(#soft)" stroke-linejoin="round" pathLength="1" class="draw"'))
    s.append(path(d, GOLD, 3.5, 'stroke-linejoin="round" stroke-linecap="round" pathLength="1" class="draw"'))
    if live:
        active = sum(1 for v in vals if v)
        s.extend([text(44, 56, 'Contribution trail', 34, WHITE, 700),
                  text(44, 84, 'the last 26 weeks of GitHub activity', 18, DIM, 400, 'start', True),
                  text(1156, 55, f'{sum(vals):,} contributions', 26, GOLD, 700, 'end', True),
                  text(1156, 84, f'{active} active weeks of 26', 18, DIM, 400, 'end', True)])
        last = len(pts) - 1
        peak_idx = max(i for i, v in enumerate(vals) if v == peak)
        for j, (x, y) in enumerate(pts):
            if j % 5 == 0:
                s.append(path(f'M{x} {y + 10}V{H - 40}', DIM, 1, 'stroke-dasharray="2 5" opacity=".28"'))
                s.append(text(x, H - 16, weeks[j][0].strftime('%d %b'), 17, DIM, 400, 'middle', True))
            if j != last:
                s.append(f'<circle cx="{x}" cy="{y}" r="4.5" fill="{NIGHT}" stroke="{GOLD}" stroke-width="2.5"/>')
        if peak:
            x, y = pts[peak_idx]
            if peak_idx == last:
                s.append(text(x - 34, y - 28, f'Peak · {peak}', 22, WHITE, 700, 'end'))
            else:
                side = 1 if x < 990 else -1
                s.append(path(f'M{x} {y - 6}v-44', WHITE, 3))
                s.append(f'<path d="M{x} {y - 50}l{24 * side} 8 -{24 * side} 9Z" fill="{GOLD}"/>')
                s.append(text(x + side * 36, y - 34, f'Peak · {peak}', 22, WHITE, 700, 'start' if side == 1 else 'end'))
        x, y = pts[last]
        s.append(f'<circle class="ping" cx="{x}" cy="{y - 6}" r="6" fill="none" stroke="{GOLD}" stroke-width="2"/>')
        s.append(hiker(x, y - 3, 1.2))
    else:
        s.append(text(44, 56, 'data  →  models  →  applications', 22, DIM, 400, 'start', True))
        for i, label in enumerate(['Data science', 'AI', 'Full-stack']):
            x, y = pts[i * 2 + 1]
            s.append(f'<circle cx="{x}" cy="{y}" r="8" fill="{NIGHT}" stroke="{GOLD}" stroke-width="3.5"/>')
            lift = 76 if i == 1 else 28
            s.append(text(x, y - lift, label, 32, WHITE, 700, 'middle'))
            if i == 1:
                s.append(path(f'M{x} {y - 8}v-46', WHITE, 3))
                s.append(f'<path d="M{x} {y - 54}l26 8 -26 9Z" fill="{GOLD}"/>')
        s.append(hiker(pts[3][0] - 34, pts[3][1] + 7, 1.2))
        for i, caption in enumerate(['01 · explore data', '02 · build models', '03 · ship apps']):
            s.append(text(pts[i * 2 + 1][0], H - 26, caption, 18, DIM, 400, 'middle', True, 'letter-spacing="1"'))
    return ''.join(s) + '</svg>'


# ---------------------------------------------------------------- language peaks
def stack(languages):
    """languages: list of (name, repo_count), biggest first."""
    languages = languages[:6]
    most = languages[0][1]
    H, base = 300, 226
    rng = random.Random(404)
    r_css, r_svg = rain(rng, 'hush', 70, 34, 1.0, .14, 1.6, 10, H)
    css = MOTION % r_css
    defs = ('<linearGradient id="ssky" x2="0" y2="1"><stop stop-color="#0c1c23"/><stop offset="1" stop-color="#37605e"/></linearGradient>'
            '<linearGradient id="ground" x2="0" y2="1"><stop stop-color="#0b2227"/><stop offset="1" stop-color="#05121a"/></linearGradient>')
    for i, (name, _) in enumerate(languages):
        c = LANG_COLORS.get(name, FALLBACK_COLOR)
        defs += (f'<linearGradient id="p{i}" x2="0" y2="1"><stop stop-color="{c}"/>'
                 f'<stop offset="1" stop-color="{c}" stop-opacity=".25"/></linearGradient>')
    s = [svg(1200, H, 'Languages across my public repositories: ' + ', '.join(f'{n} ({c})' for n, c in languages),
             defs + f'<style>{css}</style>'),
         f'<rect width="1200" height="{H}" fill="url(#ssky)"/>', r_svg,
         text(44, 52, 'Terrain', 34, WHITE, 700),
         text(1156, 50, 'main language of each public repo', 18, DIM, 400, 'end', True)]
    slot = min(190, 1000 / len(languages))
    order = sorted(range(len(languages)), key=lambda i: -languages[i][1])  # tall peaks sit behind
    for i in order:
        name, count = languages[i]
        cx = 600 + (i - (len(languages) - 1) / 2) * slot
        h = 70 + 95 * (count / most)
        half = slot * .78
        apex = (cx + rng.uniform(-10, 10), base - h)
        ridge = hill([(cx - half, base), (cx - half * .45, base - h * .55), apex,
                      (cx + half * .5, base - h * .5), (cx + half, base)], 3, rng)
        s.append(f'<path d="{ridge}Z" fill="url(#p{i})"/>')
        ax, ay = apex
        s.append(f'<path d="M{ax:.1f} {ay:.1f}L{ax - half * .22:.1f} {ay + h * .26:.1f}l{half * .1:.1f} -{h * .06:.1f}'
                 f'l{half * .09:.1f} {h * .08:.1f}l{half * .1:.1f} -{h * .08:.1f}l{half * .1:.1f} {h * .09:.1f}Z" '
                 f'fill="{WHITE}" opacity=".85"/>')
    s.append(f'<rect y="{base}" width="1200" height="{H - base}" fill="url(#ground)"/>')
    for i, (name, count) in enumerate(languages):
        cx = 600 + (i - (len(languages) - 1) / 2) * slot
        shown = clean(name.replace('Jupyter Notebook', 'Jupyter'), 12)
        half_w = len(shown) * 5.9 + 2
        s.append(f'<circle cx="{cx - half_w - 13:.1f}" cy="{base + 25}" r="5.5" fill="{LANG_COLORS.get(name, FALLBACK_COLOR)}"/>')
        s.append(text(f'{cx:.1f}', base + 31, shown, 21, WHITE, 700, 'middle'))
        s.append(text(f'{cx:.1f}', base + 54, f'{count} repo{"s" if count != 1 else ""}', 16, DIM, 400, 'middle', True))
    return ''.join(s) + '</svg>'


# ---------------------------------------------------------------- project waypoints
def card(repo, index):
    name = clean(repo['name'], 34)
    desc = clean(repo['desc'], 62) or 'Open the repository to explore it.'
    lang = clean(repo['lang'], 18)
    day = date.fromisoformat(repo['day']).strftime('%d %b %Y')
    stars = f'★ {repo["stars"]}' if repo['stars'] else ''
    right = ' '.join(filter(None, [lang, stars]))
    css = MOTION % '.ping{transform-box:fill-box;transform-origin:center;animation:ping 2.2s ease-out infinite}@keyframes ping{from{transform:scale(.8);opacity:.9}to{transform:scale(2.4);opacity:0}}'
    s = [svg(1200, 112, repo['name'], f'<linearGradient id="row" x2="1"><stop stop-color="#10242b"/>'
            f'<stop offset="1" stop-color="#17333a"/></linearGradient><style>{css}</style>'),
         '<rect width="1200" height="112" fill="url(#row)"/>',
         '<path d="M0 111.5H1200" stroke="#27474d" stroke-width="1"/>',
         path('M58 0V112', '#769899', 2, 'stroke-dasharray="4 5"')]
    if index == 0:
        s.append(f'<circle class="ping" cx="58" cy="56" r="11" fill="none" stroke="{GOLD}" stroke-width="2"/>')
    s.append(f'<circle cx="58" cy="56" r="11" fill="{GOLD if index == 0 else NIGHT}" stroke="{GOLD}" stroke-width="3"/>')
    s.append(text(98, 52, name, 29, WHITE, 700))
    s.append(text(98, 88, desc, 20, DIM))
    s.append(text(1118, 52, day, 21, WHITE, 400, 'end', True))
    if right:
        w = len(right) * 12
        s.append(f'<circle cx="{1118 - w - 14:.1f}" cy="82" r="6" fill="{LANG_COLORS.get(repo["lang"], FALLBACK_COLOR)}"/>' if lang else '')
        s.append(text(1118, 88, right, 20, DIM, 400, 'end', True))
    s.append(path('M1151 62l20-20m-19 0h19v19', GOLD, 3))
    return ''.join(s) + '</svg>'


# ---------------------------------------------------------------- README wiring
def update(root, weeks, repos):
    readme = root / 'README.md'
    current = readme.read_text(encoding='utf8')
    assets = root / 'assets'
    start, end = '<!-- trail:start -->', '<!-- trail:end -->'
    if current.count(start) != 1 or current.count(end) != 1:
        raise ValueError('Missing or duplicate README markers')
    link = f'https://github.com/{OWNER}?tab=repositories&amp;sort=pushed'
    lines = [start]
    if weeks is not None:
        vals = [n for _, n in weeks]
        (assets / 'ridge.svg').write_text(mountain(weeks), encoding='utf8')
        lines.append(f'<a href="{link}"><img src="assets/ridge.svg" width="100%" alt="{sum(vals)} contributions over 26 weeks. '
                     f'Highest weekly count: {max(vals)}."></a>')
    else:
        lines.append(f'<a href="{link}"><img src="assets/route.svg" width="100%" alt="My route from data to models to '
                     f'applications. Browse my public repositories."></a>')
    for old in list(assets.glob('stop-?.svg')) + [assets / 'stack.svg']:
        old.unlink(missing_ok=True)
    langs = Counter(r['lang'] for r in (repos or []) if r['lang']).most_common(6)
    if langs:
        (assets / 'stack.svg').write_text(stack(langs), encoding='utf8')
        lines.append('<h3 align="center">Terrain</h3>')
        lines.append('<img src="assets/stack.svg" width="100%" alt="Main languages of my public repositories: '
                     + escape(', '.join(f'{n} ({c})' for n, c in langs), quote=True) + '.">')
    recent = (repos or [])[:4]
    if recent:
        lines.append('<h3 align="center">Recent projects</h3>')
        cards = []
        for i, repo in enumerate(recent):
            file = f'stop-{i}.svg'
            (assets / file).write_text(card(repo, i), encoding='utf8')
            alt = escape(' · '.join(filter(None, [repo['name'], repo['lang'], repo['day']])), quote=True)
            cards.append(f'<a href="https://github.com/{OWNER}/{repo["name"]}"><img width="100%" src="assets/{file}" alt="{alt}"></a>')
        lines.append('<p>' + ''.join(cards) + '</p>')
    lines.append(end)
    readme.write_text(current.split(start)[0] + '\n\n'.join(lines) + current.split(end)[1], encoding='utf8')


def draw_static(root):
    assets = root / 'assets'
    (assets / 'header.svg').write_text(header(), encoding='utf8')
    (assets / 'footer.svg').write_text(footer(), encoding='utf8')
    (assets / 'route.svg').write_text(mountain(), encoding='utf8')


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
        print('::warning::Calendar unavailable. Using the illustrated route.', type(error).__name__)
        weeks = None
    update(ROOT, weeks, repos)
