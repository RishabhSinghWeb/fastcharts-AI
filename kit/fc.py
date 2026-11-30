#!/usr/bin/env python3
"""fc.py - charts authored as HTML/CSS -> fastchart, plus the tools to look at the result.   Guide: ../MAKE_CHART.md

  python3 kit/fc.py build path/chart.html       compile to path/chart.fchart, lint, write previews (overview + zoom tiles)
                    ... --no-shots              the same without previews (half the time: use it while fixing lint)
  python3 kit/fc.py lint  path/chart.html       compile in memory and report problems only
  python3 kit/fc.py shots path/chart.fchart     previews only -> path/.preview/chart/
  python3 kit/fc.py crop  path/chart.fchart X Y W H [SCALE] [out.png]    one region (world units) as a PNG
  python3 kit/fc.py snapshot path/chart.html REPO COMMIT file [file ...]  copy code at one commit into path/chart-sources/
  python3 kit/fc.py text  path/chart.html [out.txt]    every node and every edge as text, for the independent check

How it works: headless Chrome lays the page out; kit/extract.js (injected) dumps every painted box, text line and
<fc-arrow>; this file turns that into fastchart objects: one box per background, one transparent box per text block with
the browser's line breaks kept (wrap=0), real arrows attached to the boxes. CSS px = fastchart world units.
Needs: google-chrome or chromium, node (for routing), the fastchart binary (../fastcharts/fastchart next to this repository,
or $FASTCHART). Python stdlib only.
"""
import html, json, math, os, re, shutil, subprocess, sys, tempfile, urllib.parse

KIT = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(KIT)
FASTCHART = os.environ.get('FASTCHART') or os.path.join(os.path.dirname(ROOT), 'fastcharts', 'fastchart')   # a clone of fastcharts next to this one
TILE = (2000, 1200)   # px of one preview tile: an image this size is shown to a vision model without downscaling


class Err(Exception):
    pass


# ------------------------------------------------------------------------------------------------ layout in Chrome
def chrome():
    for c in (os.environ.get('CHROME'), 'google-chrome', 'chromium', 'chromium-browser', 'google-chrome-stable'):
        if c and shutil.which(c):
            return shutil.which(c)
    raise Err('no Chrome/Chromium found (set $CHROME)')


def layout(path):
    """run the page in headless Chrome and return what extract.js saw"""
    src = open(path, encoding='utf-8').read()
    js = open(os.path.join(KIT, 'extract.js'), encoding='utf-8').read()
    inject = '<script>\n' + js + '\n</script>'
    i = src.lower().rfind('</body>')
    page = src[:i] + inject + src[i:] if i >= 0 else src + inject
    tmp = os.path.join(os.path.dirname(os.path.abspath(path)), f'.fcbuild-{os.getpid()}-' + os.path.basename(path))
    try:
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write(page)
        with tempfile.TemporaryDirectory() as prof:
            cmd = [chrome(), '--headless=new', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=1', '--window-size=1600,1000',
                   '--allow-file-access-from-files', '--no-first-run', '--disable-extensions', f'--user-data-dir={prof}',
                   '--virtual-time-budget=15000', '--dump-dom', 'file://' + tmp]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    m = re.search(r'<pre id="__fc_out">\x01?FCJSON(.*?)FCJSON\x02?</pre>', r.stdout, re.S)
    if not m:
        raise Err('Chrome produced no layout (is the HTML valid? does a script throw?)\n' + r.stderr[-800:])
    data = json.loads(html.unescape(m[1]))
    if data.get('error'):
        raise Err('extract.js failed in the page: ' + data['error'])
    ext = [(i['x'] + i['w'], i['y'] + i['h']) for i in data['items'] if i['k'] != 'text']
    ext += [(k['r'], k['b']) for i in data['items'] if i['k'] == 'text' for ln in i['lines'] for k in ln]
    if not ext:
        raise Err('the page painted nothing: no backgrounds, borders or text found')
    data['page']['w'], data['page']['h'] = max(e[0] for e in ext), max(e[1] for e in ext)   # the content, not the headless viewport
    data['page']['dir'] = os.path.dirname(os.path.abspath(path))
    return data


# ------------------------------------------------------------------------------------------------ engine features
_caps = None


def caps():
    """what this fastchart build understands. A build whose -help lists -export-scale (the headless export) also reads
    the style keys, img=, [i] and [m] markup and dash=; an older build gets the plain output. --legacy forces the plain
    output. $FASTCHART may be a wrapper script: only its -help output is read."""
    global _caps
    if _caps is None:
        try:
            r = subprocess.run([FASTCHART, '-help'], capture_output=True, text=True, timeout=20)
        except OSError:
            raise Err(f'fastchart binary not found at {FASTCHART} (build fastcharts next to this repository, or set $FASTCHART)')
        v2 = 'export-scale' in r.stdout + r.stderr
        _caps = {'v2': v2, 'img': v2, 'font': v2, 'italic': v2, 'dash': v2}
    return _caps


# ------------------------------------------------------------------------------------------------ text -> boxes
def esc_markup(s):
    return s.replace('[', '[[')


def esc_attr(s):
    return s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')


def num(v):
    s = f'{v:.2f}'.rstrip('0').rstrip('.')
    return s if s not in ('-0', '') else '0'


def line_markup(toks, base, c):
    runs = []
    for i, k in enumerate(toks):
        st = (k['bold'], k['italic'], k['mono'], k['color'], k['size'])
        txt = (' ' if i and k['sp'] else '') + esc_markup(k['t'])
        if runs and runs[-1][0] == st:
            runs[-1][1] += txt
        else:
            runs.append([st, txt])
    s = ''
    for (bold, ital, mono, color, size), txt in runs:
        o = cl = ''
        if size != base['size']:
            o, cl = o + f'[size={num(size)}]', '[/size]' + cl
        if color != base['color']:
            o, cl = o + f'[color={color}]', '[/color]' + cl
        if bold and not base['bold']:
            o, cl = o + '[b]', '[/b]' + cl
        if ital and c['italic']:
            o, cl = o + '[i]', '[/i]' + cl
        if mono and c['italic']:
            o, cl = o + '[m]', '[/m]' + cl
        lead = len(txt) - len(txt.lstrip(' '))  # keep the joining space outside the tags: it belongs to the line, not the run
        s += txt[:lead] + o + txt[lead:] + cl
    return s


def most(vals_weights):
    acc = {}
    for v, w in vals_weights:
        acc[v] = acc.get(v, 0) + w
    return max(acc, key=acc.get)


def text_boxes(t, legacy):
    """one extract.js text record -> list of box dicts (x y w h + text attributes)"""
    c = caps() if not legacy else {'italic': False}
    pad = 6 if legacy else 0
    lines = []
    for ln in t['lines']:
        smax = max(k['size'] for k in ln)
        big = [k for k in ln if k['size'] == smax]
        top, bot = min(k['y'] for k in big), max(k['b'] for k in big)
        frags, cur = [], [ln[0]]
        for p, k in zip(ln, ln[1:]):
            gap = k['x'] - p['r']
            want = k['space'] if k['sp'] else 0
            if abs(gap - want) > max(1.5, 0.14 * k['size']):
                frags.append(cur)
                cur = []
            cur.append(k)
        frags.append(cur)
        lines.append({'toks': ln, 'smax': smax, 'top': top, 'bot': bot, 'nat': bot - top, 'left': ln[0]['x'], 'right': ln[-1]['r'], 'frags': frags})
    alltoks = [k for ln in t['lines'] for k in ln]
    base = {'size': most((k['size'], len(k['t'])) for k in alltoks), 'color': most((k['color'], len(k['t'])) for k in alltoks),
            'bold': all(k['bold'] for k in alltoks)}
    align, cl, cr = t['align'], t['cl'], t['cr']
    if align == 'left':
        ok = all(abs(l['left'] - lines[0]['left']) <= 1.2 for l in lines)
    elif align == 'center':
        ok = all(abs((l['left'] + l['right']) / 2 - (cl + cr) / 2) <= 1.6 for l in lines)
    else:
        ok = all(abs(l['right'] - cr) <= 1.6 for l in lines)
    simple = ok and all(len(l['frags']) == 1 for l in lines)
    out = []

    def mk(x, y, w, h, text, al, lh=0):
        b = {'k': 'text', 'x': x, 'y': y, 'w': w, 'h': h, 'text': text, 'size': base['size'], 'color': base['color'], 'bold': base['bold'],
             'align': al, 'lh': lh, 'under': t['under'], 'src': t}
        out.append(b)
        return b

    if not simple:  # exact position per fragment
        for l in lines:
            for fr in l['frags']:
                fb = {'size': base['size'], 'color': base['color'], 'bold': base['bold']}
                fs = max(k['size'] for k in fr)
                ftop = min(k['y'] for k in fr if k['size'] == fs)
                fbot = max(k['b'] for k in fr if k['size'] == fs)
                mk(fr[0]['x'] - pad, ftop - pad, fr[-1]['r'] - fr[0]['x'] + 2 * pad + (4 if legacy else 1), fbot - ftop + 2 * pad, line_markup(fr, fb, c), 'left')
        return out
    lhf = 0 if legacy else t['lh']
    i = 0
    while i < len(lines):
        half = lambda l: (lhf * l['smax'] - l['nat']) / 2 if lhf else 0
        adv = lambda l: lhf * l['smax'] if lhf else l['nat']
        y0 = lines[i]['top'] - half(lines[i]) - pad
        y, j = y0 + pad, i
        while j < len(lines) and abs(y + half(lines[j]) - lines[j]['top']) <= 0.8:
            y += adv(lines[j])
            j += 1
        j = max(j, i + 1)
        part = lines[i:j]
        if align == 'left':
            x0 = min(l['left'] for l in part)
            x1 = max(max(l['right'] for l in part), cr if not legacy else 0) + (4 if legacy else 0)
        else:
            x0, x1 = cl, cr
            if legacy:  # room so the app's own wrap never triggers
                x0, x1 = x0 - 3, x1 + 3
        mk(x0 - pad, y0, x1 - x0 + 2 * pad, y - y0 + pad, '\n'.join(line_markup(l['toks'], base, c) for l in part), align, lhf)
        i = j
    return out


# ------------------------------------------------------------------------------------------------ edge routing
def ink_box(t):
    ks = [k for ln in t['lines'] for k in ln]
    return min(k['x'] for k in ks), min(k['y'] for k in ks), max(k['r'] for k in ks), max(k['b'] for k in ks)


def move_item(it, dx, dy):
    if it['k'] == 'text':
        for key in ('cl', 'cr'):
            it[key] += dx
        for key in ('top', 'bottom'):
            it[key] += dy
        for ln in it['lines']:
            for k in ln:
                k['x'] += dx
                k['r'] += dx
                k['y'] += dy
                k['b'] += dy
    else:
        it['x'] += dx
        it['y'] += dy


def seg_hits_rect(p, q, r, pad=0):
    x0, x1, y0, y1 = min(p[0], q[0]), max(p[0], q[0]), min(p[1], q[1]), max(p[1], q[1])
    return x0 < r[2] + pad and x1 > r[0] - pad and y0 < r[3] + pad and y1 > r[1] - pad


def route_all(data, has_text):
    """orthogonal routes for every <fc-arrow> around the chart's boxes and free texts; moves each edge label next to its
    route. Returns ({arrow index: [(x, y), ...]}, obstacle rects, notes). Falls back to the page's beziers without node."""
    arrows = data.get('arrows', [])
    notes = []
    if not arrows:
        return {}, [], notes
    items = data['items']
    by_n = {it['n']: it for it in items}
    ep = {a['from'] for a in arrows} | {a['to'] for a in arrows}
    lab_ids = {a['labelId'] for a in arrows if a.get('labelId')}

    def in_label(it):
        while it is not None:
            if it.get('id') in lab_ids:
                return True
            it = by_n.get(it.get('parent', -1))
        return False

    cands = []
    for it in items:
        if it['k'] in ('shape', 'img') and not it.get('sub') and not it.get('inline') and not in_label(it):
            if it['n'] in has_text or it.get('id') in ep or it['k'] == 'img' or it.get('role') == 'node':
                cands.append({'id': it['id'] if it.get('id') in ep else f'_s{it["n"]}', 'x': it['x'], 'y': it['y'], 'w': it['w'], 'h': it['h'], 'n': it['n']})
    # card or container? Count the text. A card says most of its text itself (a chip or tag inside it does not change
    # that): it is an obstacle, and whatever sits inside it is not routed separately. A container (lane, panel, zone,
    # section) keeps most of its text in the boxes it holds: edges may cross it, so it is no obstacle.
    own, deep = {}, {}
    for it in items:
        if it['k'] != 'text' or in_label(it):
            continue
        n_chars = sum(len(k['t']) for ln in it['lines'] for k in ln)
        p = it['parent']
        if p >= 0:
            own[p] = own.get(p, 0) + n_chars
            p = by_n[p]['parent']
            while p >= 0:
                deep[p] = deep.get(p, 0) + n_chars
                p = by_n[p]['parent']
    # data-fc-node / data-fc-container on the element overrule the count.
    role = {it['n']: it['role'] for it in items if it.get('role')}
    card = {c['n'] for c in cands if role.get(c['n']) != 'container' and (role.get(c['n']) == 'node' or own.get(c['n'], 0) >= deep.get(c['n'], 0))}

    def under_card(n):
        p = by_n[n]['parent']
        while p >= 0:
            if p in card:
                return True
            p = by_n[p]['parent']
        return False

    keep = [c for c in cands if c['n'] in card and not under_card(c['n'])]
    kept_n = {c['n'] for c in keep}
    for it in items:   # text that is not inside an obstacle box (headings, notes on a panel) is an obstacle too
        if it['k'] != 'text' or in_label(it):
            continue
        p, inside = it['parent'], False
        while p >= 0:
            if p in kept_n:
                inside = True
                break
            p = by_n[p]['parent']
        if not inside:
            x0, y0, x1, y1 = ink_box(it)
            keep.append({'id': it['id'] if it.get('id') in ep and it['id'] not in {c['id'] for c in keep} else f'_t{it["n"]}', 'x': x0 - 3, 'y': y0 - 2, 'w': x1 - x0 + 6, 'h': y1 - y0 + 4, 'n': -1})
    ids = {c['id'] for c in keep}
    gap = data['page'].get('routeGap') or 16      # free space kept between an edge and a box; parallel edges sit a little further apart
    # a side with another box right against it (a note attached under a card) has no room for an edge to leave: the
    # router gets no pin there, unless the two boxes are themselves connected
    joined = {(a['from'], a['to']) for a in arrows} | {(a['to'], a['from']) for a in arrows}
    reach = gap + 4
    for c in keep:
        if c['n'] < 0:
            continue
        x, y, w, h = c['x'], c['y'], c['w'], c['h']
        probes = {'r': (x + w, y + h * 0.25, x + w + reach, y + h * 0.75), 'l': (x - reach, y + h * 0.25, x, y + h * 0.75),
                  't': (x + w * 0.25, y - reach, x + w * 0.75, y), 'b': (x + w * 0.25, y + h, x + w * 0.75, y + h + reach)}
        c['blocked'] = ''.join(k for k, pr in probes.items() if any(o is not c and (c['id'], o['id']) not in joined and pr[0] < o['x'] + o['w'] and pr[2] > o['x']
                                                                    and pr[1] < o['y'] + o['h'] and pr[3] > o['y'] for o in keep))
    edges = []
    for i, a in enumerate(arrows):
        if a.get('route') in ('curve', 'direct'):
            continue
        e = {'id': str(i), 'from': a['from'], 'to': a['to']}
        s0, s1 = (a.get('sides') or '-').split('-')[:2] if '-' in (a.get('sides') or '') else ('', '')
        for k, side, at, pt in (('from', s0, a.get('fromAt'), a['p0']), ('to', s1, a.get('toAt'), a['p1'])):
            if a[k] not in ids:
                e[k + 'Pt'] = pt          # the end is a container or has no box: use the point the page chose
            elif side:
                e[k + 'Side'] = side
                if at is not None:
                    e[k + 'At'] = at
        edges.append(e)
    routes = {}
    node = shutil.which('node')
    if edges and node and not os.path.isdir(os.path.join(KIT, 'node_modules', 'libavoid-js')):
        notes.append('libavoid-js is not installed (run `npm install` in kit/): edges are plain curves, not routed around boxes')
    elif edges and node:
        r = subprocess.run([node, os.path.join(KIT, 'route.mjs')], input=json.dumps({'obstacles': [{k: c.get(k, '') for k in ('id', 'x', 'y', 'w', 'h', 'blocked')} for c in keep],
                           'edges': edges, 'opts': {'buffer': gap, 'nudge': gap * 1.15}}), capture_output=True, text=True, timeout=300)
        try:
            res = json.loads(r.stdout)
            routes = {int(k): [tuple(p) for p in v] for k, v in res['routes'].items()}
            for k in res.get('failed', []):
                notes.append(f'edge {arrows[int(k)]["from"]} -> {arrows[int(k)]["to"]} could not be routed')
        except (ValueError, KeyError):
            notes.append('edge router failed, drawing plain curves: ' + (r.stderr.strip().splitlines() or ['no output'])[-1][:200])
    elif edges:
        notes.append('node is not installed: edges are plain curves, not routed around boxes')
    for i in list(routes):
        routes[i] = straighten(routes[i])
    # a route that is not orthogonal means the router gave up on it (an end inside an obstacle): keep the page's curve
    for i in list(routes):
        if any(abs(p[0] - q[0]) > 0.5 and abs(p[1] - q[1]) > 0.5 for p, q in zip(routes[i], routes[i][1:])):
            del routes[i]
    # labels: beside the longest free stretch of their route
    obst = [(c['x'], c['y'], c['x'] + c['w'], c['y'] + c['h']) for c in keep]
    placed = []
    allsegs = [(i, p, q) for i, pts in routes.items() for p, q in zip(pts, pts[1:])]
    for i, a in enumerate(arrows):
        if not a.get('labelId') or i not in routes:
            continue
        its = [it for it in items if in_label(it) and (it.get('id') == a['labelId'] or by_n.get(it.get('parent', -1), {}).get('id') == a['labelId'])]
        txt = next((it for it in its if it['k'] == 'text'), None)
        if not txt:
            continue
        shp = next((it for it in its if it['k'] != 'text'), None)
        bx = (shp['x'], shp['y'], shp['x'] + shp['w'], shp['y'] + shp['h']) if shp else (txt['cl'], txt['top'], txt['cr'], txt['bottom'])
        w, h = bx[2] - bx[0], bx[3] - bx[1]
        par = by_n.get((shp or txt).get('parent', -1))      # the label must stay inside the element it was made in (the chart)
        lim = (par['x'], par['y'], par['x'] + par['w'], par['y'] + par['h']) if par else (0, 0, data['page']['w'], data['page']['h'])
        pts = routes[i]
        total = sum(abs(p[0] - q[0]) + abs(p[1] - q[1]) for p, q in zip(pts, pts[1:]))
        best, bestbad = None, 1e9
        # walk the route from its source: the label goes on the first stretch it fits along, close to where the edge starts
        # (a short edge gets it in the middle); a reader finds the label next to the box the statement is about
        for si, (p, q) in enumerate(zip(pts, pts[1:])):
            horiz = abs(p[1] - q[1]) < 0.5
            length = abs(p[0] - q[0]) + abs(p[1] - q[1])
            need = (w if horiz else h) + 24
            if length < need and si < len(pts) - 2:
                continue
            near = min(0.5, (need / 2 + 6) / max(length, 1))
            ts = [0.5, near] if total < 700 else [near, min(0.5, near * 1.8), 0.5]
            step = max(need, 60)                  # then every free place further along this stretch
            ts += [d / length for d in (need / 2 + 6 + step * k for k in range(1, 12)) if d < length - need / 2 - 6]
            for t in ts:
                mx, my = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
                for side in (-1, 1):
                    cx, cy = (mx, my + side * (h / 2 + a['width'] / 2 + 4)) if horiz else (mx + side * (w / 2 + a['width'] / 2 + 6), my)
                    r_ = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
                    bad = sum(1 for o in obst if r_[0] < o[2] and r_[2] > o[0] and r_[1] < o[3] and r_[3] > o[1]) * 10
                    bad += sum(1 for o in placed if r_[0] < o[2] + 4 and r_[2] > o[0] - 4 and r_[1] < o[3] + 2 and r_[3] > o[1] - 2) * 10
                    bad += sum(1 for j, sp, sq in allsegs if seg_hits_rect(sp, sq, r_, 1)) * 4
                    bad += 10 if (r_[0] < lim[0] or r_[1] < lim[1] or r_[2] > lim[2] or r_[3] > lim[3]) else 0
                    bad += 0 if length >= need else 1
                    if bad < bestbad:
                        best, bestbad = r_, bad
                    if bad == 0:
                        break
                if bestbad == 0:
                    break
            if bestbad == 0:
                break
        if best:
            dx, dy = best[0] - bx[0], best[1] - bx[1]
            for it in its:
                move_item(it, dx, dy)
            placed.append(best)
            if bestbad >= 4:
                notes.append(f'no free place for the label "{a["label"][:30]}" of edge {a["from"]} -> {a["to"]} ({w:.0f}px wide): it overlaps something. A label sits beside a run of its edge, '
                             f'so the channel must be wider than the label plus {2 * gap:.0f}px: widen the channel, shorten the label, or set .fc-label{{max-width:150px}}')
    return routes, obst, notes


def straighten(pts, tol=0.75):
    """drop jogs smaller than tol and the collinear points that leaves: one straight run stays one run"""
    out = [pts[0]]
    for p in pts[1:]:
        q = out[-1]
        if abs(p[0] - q[0]) < tol and abs(p[1] - q[1]) < tol:
            continue
        out.append((q[0] if abs(p[0] - q[0]) < tol else p[0], q[1] if abs(p[1] - q[1]) < tol else p[1]))
    res = []
    for p in out:
        if len(res) >= 2 and ((abs(res[-2][0] - res[-1][0]) < 0.01 and abs(res[-1][0] - p[0]) < 0.01) or (abs(res[-2][1] - res[-1][1]) < 0.01 and abs(res[-1][1] - p[1]) < 0.01)):
            res.pop()
        res.append(p)
    return res if len(res) >= 2 else pts


def chain(pts, radius=10):
    """polyline -> pieces [(p0, c0, c1, p1)]: straight runs joined by quarter-circle beziers"""
    out = []
    cur = pts[0]
    for i in range(1, len(pts)):
        v = pts[i]
        if i == len(pts) - 1:
            out.append((cur, v))
            break
        a, b = pts[i - 1], pts[i + 1]
        lin, lout = math.hypot(v[0] - a[0], v[1] - a[1]), math.hypot(b[0] - v[0], b[1] - v[1])
        if lin < 0.01 or lout < 0.01:
            continue
        din, dout = ((v[0] - a[0]) / lin, (v[1] - a[1]) / lin), ((b[0] - v[0]) / lout, (b[1] - v[1]) / lout)
        r = min(radius, lin / 2, lout / 2)
        s, e = (v[0] - din[0] * r, v[1] - din[1] * r), (v[0] + dout[0] * r, v[1] + dout[1] * r)
        if math.hypot(s[0] - cur[0], s[1] - cur[1]) > 0.05:
            out.append((cur, s))
        k = 0.5523 * r
        out.append((s, (s[0] + din[0] * k, s[1] + din[1] * k), (e[0] - dout[0] * k, e[1] - dout[1] * k), e))
        cur = e
    res = []
    for pc in out:
        if len(pc) == 2:
            p, q = pc
            pc = (p, (p[0] + (q[0] - p[0]) / 3, p[1] + (q[1] - p[1]) / 3), (p[0] + 2 * (q[0] - p[0]) / 3, p[1] + 2 * (q[1] - p[1]) / 3), q)
        res.append(pc)
    return res


# ------------------------------------------------------------------------------------------------ compile
def compile_page(data, src_name, legacy=False):
    """extract.js data -> (fchart text, flat object list for lint)"""
    c = caps()
    legacy = legacy or not c['v2']
    items = data['items']
    has_text, has_kids = set(), set()
    for it in items:
        if it['k'] == 'text' and it['parent'] >= 0:
            has_text.add(it['parent'])
        elif it['k'] != 'text' and it['parent'] >= 0 and not it.get('sub'):
            has_kids.add(it['parent'])
    routes, obst, notes = route_all(data, has_text)
    data['routes'], data['obst'], data['route_notes'] = routes, obst, notes
    groups, objs, boxid, elid = {}, [], {}, {}

    def group_of(it):
        key = it.get('group') or ''
        if not key:
            anchor = it['n'] if it['k'] != 'text' else it['parent']
            if it.get('sub'):
                anchor = it['parent']
            if anchor < 0 or anchor not in has_text or anchor in has_kids:
                return 0
            key = f's{anchor}'
        return groups.setdefault(key, len(groups) + 1)

    for it in items:
        g = group_of(it)
        if it['k'] in ('shape', 'img'):
            o = {'k': it['k'], 'x': it['x'], 'y': it['y'], 'w': it['w'], 'h': it['h'], 'fill': it['fill'], 'radius': it['radius'], 'bw': it['bw'],
                 'border': it['border'], 'group': g, 'el': it.get('id', ''), 'n': it['n'], 'parent': it['parent'], 'sub': it.get('sub', 0),
                 'lock': 1 if it.get('lock') or (it['n'] in has_kids and not it.get('group')) else 0, 'src': it}
            if it['k'] == 'img':
                o['img'], o['fit'] = it.get('src', ''), it.get('fit', 'contain')
            objs.append(o)
            boxid[it['n']] = o
            if it.get('id') and not it.get('sub'):
                elid.setdefault(it['id'], o)
        else:
            for b in text_boxes(it, legacy):
                b.update(group=g, parent=it['parent'], n=it['n'], el=it.get('id', ''))
                objs.append(b)
    # arrows: attach to the shape of each end element; an element without a shape gets an invisible anchor box
    arrows = []
    for i, a in enumerate(data.get('arrows', [])):
        ends = []
        for k in ('from', 'to'):
            o = elid.get(a[k])
            if o is None and not legacy and i not in routes:
                r = a.get('ends', {}).get(k)
                if r:
                    o = {'k': 'anchor', 'x': r['x'], 'y': r['y'], 'w': r['w'], 'h': r['h'], 'fill': '#00000000', 'radius': 0, 'bw': 0, 'border': '',
                         'group': 0, 'el': a[k], 'lock': 0}
                    objs.append(o)
                    elid[a[k]] = o
            ends.append(o)
        arrows.append((i, a, ends))
    out = ['fastchart 1', f'# built by kit/fc.py from {src_name}. Edit the HTML and rebuild: hand edits here are lost.']
    n = 0
    for o in objs:
        n += 1
        o['id'] = n
        s = f'box id={n} x={num(o["x"])} y={num(o["y"])} w={num(o["w"])} h={num(o["h"])}'
        if o['k'] == 'text':
            fill = o['under'] if legacy else '#00000000'
            s += f' fill={fill} color={o["color"]} size={num(o["size"])}'
            if o['bold']:
                s += ' bold=1'
            if o['align'] != 'center':
                s += f' align={o["align"]}'
            s += ' valign=top'
            if not legacy:
                s += ' bw=0 pad=0 wrap=0'
                if o['lh']:
                    s += f' lh={num(o["lh"])}'
        else:
            s += f' fill={o["fill"]}'
            if not legacy:
                if o['radius'] > 0.2:
                    s += f' radius={num(o["radius"])}'
                s += f' bw={num(o["bw"])}' + (f' border={o["border"]}' if o['bw'] > 0 else '')
                if o['k'] == 'img' and c['img']:
                    p = urllib.parse.unquote(re.sub(r'^file://', '', o['img']))
                    if os.path.isabs(p) and data['page'].get('dir'):      # relative to the chart's folder: the chart can move with its pictures
                        p = os.path.relpath(p, data['page']['dir'])
                    s += f' img="{esc_attr(p)}"' + (f' fit={o["fit"]}' if o['fit'] != 'contain' else '')
        if o.get('group'):
            s += f' group={o["group"]}'
        if o.get('lock'):
            s += ' lock=1'
        if o['k'] == 'text':
            s += f' text="{esc_attr(o["text"])}"'
        out.append(s)
    gid = len(groups)
    pt = lambda v: f'{num(v[0])},{num(v[1])}'
    for i, a, (o0, o1) in arrows:
        col = f'color={a["color"]} width={num(a["width"])}'
        dash = f' dash={a["dash"]}' if a.get('dash') and c['dash'] and not legacy else ''
        if i in routes:   # one connection = a chain of pieces in one group; only the ends carry heads
            pcs = chain(routes[i], max(6, 3 * a['width']))
            gid += 1
            for j, (p0, c0, c1, p1) in enumerate(pcs):
                first, last = j == 0, j == len(pcs) - 1
                hs = a['heads']
                head = 'both' if (first and last and hs == 'both') else 'start' if (first and hs in ('start', 'both') and not (last and hs == 'both')) \
                    else 'end' if (last and hs in ('end', 'both')) else 'none'
                if first and last:
                    head = hs
                grp = f' group={gid}' if len(pcs) > 1 else ''
                out.append(f'arrow p0={pt(p0)} c0={pt(c0)} c1={pt(c1)} p1={pt(p1)} {col} heads={head}{dash}{grp}')
            continue
        hs = f'c0={pt(a["c0"])} c1={pt(a["c1"])}'
        if o0 and o1:
            out.append(f'arrow from={o0["id"]} fa={a["fa"][0]:.3f},{a["fa"][1]:.3f} to={o1["id"]} ta={a["ta"][0]:.3f},{a["ta"][1]:.3f} {hs} {col} heads={a["heads"]}{dash}')
        else:
            out.append(f'arrow p0={pt(a["p0"])} {hs} p1={pt(a["p1"])} {col} heads={a["heads"]}{dash}')
    return '\n'.join(out) + '\n', objs


# ------------------------------------------------------------------------------------------------ lint
def lum(hexc):
    v = [int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]


def contrast(a, b):
    la, lb = lum(a), lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def plain(markup):
    return re.sub(r'\[/?(?:b|i|m|c|color|s|size|left|center|right)(?:=[^\]]*)?\]', '', markup).replace('[[', '[').replace('\n', ' ')


def bez(a, t):
    u = 1 - t
    return tuple(u * u * u * a['p0'][i] + 3 * u * u * t * a['c0'][i] + 3 * u * t * t * a['c1'][i] + t * t * t * a['p1'][i] for i in (0, 1))


def ink(t):
    """rects the glyphs really cover, per line of an extract.js text record: cap top to descender, not the whole line box"""
    r = []
    for ln in t['lines']:
        s = max(k['size'] for k in ln)
        r.append((min(k['x'] for k in ln), min(k['y'] for k in ln if k['size'] == s) + 0.2 * s, max(k['r'] for k in ln), max(k['b'] for k in ln if k['size'] == s) - 0.06 * s))
    return r


def lint(data, objs):
    """-> (errors, warnings, info lines)"""
    E, W, I = [], [], []
    page = data['page']
    for w in data.get('warnings', []):
        W.append(f'{w["code"]}: {w["msg"]}' + (f'  [{w["where"]}]' if w.get('where') else ''))
    texts = [o for o in objs if o['k'] == 'text']
    shapes = {o['n']: o for o in objs if o['k'] in ('shape', 'img') and not o.get('sub')}
    has_text_n = {o['parent'] for o in texts}
    snip = lambda o: '"' + plain(o['text'])[:50] + '"'
    # 1. text spilling out of its card
    for o in texts:
        p = shapes.get(o['parent'])
        if not p:
            continue
        s = o['src']
        x0, x1 = min(k['x'] for ln in s['lines'] for k in ln), max(k['r'] for ln in s['lines'] for k in ln)
        y0, y1 = min(k['y'] for ln in s['lines'] for k in ln), max(k['b'] for ln in s['lines'] for k in ln)
        dx, dy = max(p['x'] - x0, x1 - (p['x'] + p['w'])), max(p['y'] - y0, y1 - (p['y'] + p['h']))
        if (dx > 1.5 or dy > 1.5) and str(o.get('el', '')).startswith('fc-lab-'):
            ed = next((a for a in data.get('arrows', []) if a.get('labelId') == o['el']), None)
            E.append(f'the label "{(ed or {}).get("label", "")[:30]}" of edge {(ed or {}).get("from")} -> {(ed or {}).get("to")} lies outside the chart at ({o["x"]:.0f},{o["y"]:.0f})'
                     '  -> the edge runs along the chart edge: give the chart padding there, or free a lane inside')
        elif dx > 1.5 or dy > 1.5:
            E.append(f'text spills {max(dx, dy):.0f}px out of its box at ({o["x"]:.0f},{o["y"]:.0f}): {snip(o)}  -> widen the box, shorten the text, or let the height grow (no fixed height)')
    # 2. text over text (ink against ink)
    recs = [it for it in data['items'] if it['k'] == 'text']
    inks = [ink(t) for t in recs]
    cells = {}
    for i, rs in enumerate(inks):
        for x0, y0, x1, y1 in rs:
            for cx in range(int(x0 // 300), int(x1 // 300) + 1):
                for cy in range(int(y0 // 300), int(y1 // 300) + 1):
                    cells.setdefault((cx, cy), set()).add(i)
    seen = set()
    lab_edge = {a['labelId']: a for a in data.get('arrows', []) if a.get('labelId')}
    first = lambda t: '"' + ' '.join(k['t'] for k in t['lines'][0])[:50] + '"'
    for ids in cells.values():
        for a in ids:
            for b in ids:
                if a >= b or (a, b) in seen:
                    continue
                seen.add((a, b))
                hit = next(((max(p[0], q[0]), max(p[1], q[1])) for p in inks[a] for q in inks[b]
                            if min(p[2], q[2]) - max(p[0], q[0]) > 2 and min(p[3], q[3]) - max(p[1], q[1]) > 2), None)
                if hit:
                    la, lb = lab_edge.get(recs[a].get('id')), lab_edge.get(recs[b].get('id'))
                    if la or lb:
                        ed, other = (la, recs[b]) if la else (lb, recs[a])
                        E.append(f'the label "{ed["label"][:30]}" of edge {ed["from"]} -> {ed["to"]} sits on the text {first(other)} at ({hit[0]:.0f},{hit[1]:.0f})'
                                 '  -> give that edge a wider channel, shorten the label, or set sides=".." so it runs where there is room')
                    else:
                        E.append(f'two texts overlap at ({hit[0]:.0f},{hit[1]:.0f}): {first(recs[a])} and {first(recs[b])}')
    # 2b. sibling boxes that overlap partly (one card on top of another)
    sib = {}
    for o in objs:
        if o['k'] in ('shape', 'img') and not o.get('sub') and not o['src'].get('inline') and not str(o.get('el', '')).startswith('fc-lab-'):
            sib.setdefault(o['parent'], []).append(o)
    nover = 0
    for group in sib.values():
        if len(group) > 400:
            continue
        for x in range(len(group)):
            p = group[x]
            for q in group[x + 1:]:
                ox = min(p['x'] + p['w'], q['x'] + q['w']) - max(p['x'], q['x'])
                oy = min(p['y'] + p['h'], q['y'] + q['h']) - max(p['y'], q['y'])
                if ox > 4 and oy > 4 and min(p['w'], q['w']) > 12 and min(p['h'], q['h']) > 12:
                    inside = (ox >= min(p['w'], q['w']) - 1 and oy >= min(p['h'], q['h']) - 1)
                    if not inside and (p['n'] in has_text_n or q['n'] in has_text_n):
                        nover += 1
                        if nover <= 6:
                            E.append(f'two boxes overlap by {ox:.0f}x{oy:.0f}px at ({max(p["x"], q["x"]):.0f},{max(p["y"], q["y"]):.0f}): give them separate rows or more distance')
    if nover > 6:
        E.append(f'... and {nover - 6} more overlapping boxes')
    # 3. small text, contrast
    small = [o for o in texts if o['size'] < 11]
    if small:
        W.append(f'{len(small)} text blocks are under 11px (hard to read even at 100%), e.g. {snip(small[0])} at {small[0]["size"]}px')
    low = []
    for o in texts:
        if len(o['color']) == 7 and len(o['under']) == 7:
            cr = contrast(o['color'], o['under'])
            if cr < (3.0 if o['size'] >= 24 or (o['bold'] and o['size'] >= 18) else 4.5):
                low.append((cr, o))
    for cr, o in sorted(low, key=lambda v: v[0])[:8]:
        W.append(f'low contrast {cr:.1f}:1 ({o["color"]} on {o["under"]}): {snip(o)}')
    if len(low) > 8:
        W.append(f'... and {len(low) - 8} more low-contrast texts')
    # 4. connections: what the reader has to follow
    arrows, routes = data.get('arrows', []), data.get('routes', {})
    for s_ in data.get('route_notes', []):
        W.append(s_)
    def path(i):   # sample points along edge i
        if i in routes:
            pts = routes[i]
            return [(p[0] + (q[0] - p[0]) * t / 6, p[1] + (q[1] - p[1]) * t / 6) for p, q in zip(pts, pts[1:]) for t in range(1, 6)]
        return [bez(arrows[i], k / 20) for k in range(1, 20)]
    for i, a in enumerate(arrows):
        hit = None
        for x, y in path(i):
            for ti, rs in enumerate(inks):
                if recs[ti].get('id') in (a['from'], a['to'], a.get('labelId')):
                    continue
                if any(r[0] - 2 < x < r[2] + 2 and r[1] - 1 < y < r[3] + 1 for r in rs):
                    hit = recs[ti]
                    break
            if hit:
                break
        if hit:
            W.append(f'edge {a["from"]} -> {a["to"]} runs over the text {first(hit)}  -> move the boxes apart, or set sides=".." on the fc-arrow')
    if routes:
        segs = [(i, p, q) for i, pts in routes.items() for p, q in zip(pts, pts[1:])]
        cross, cross_ok, per = 0, 0, {}
        for x in range(len(segs)):
            i, p, q = segs[x]
            for y in range(x + 1, len(segs)):
                j, u, v = segs[y]
                if i == j or (abs(p[0] - q[0]) < 0.5) == (abs(u[0] - v[0]) < 0.5):
                    continue
                (hp, hq), (vp, vq) = ((p, q), (u, v)) if abs(p[1] - q[1]) < 0.5 else ((u, v), (p, q))
                if min(hp[0], hq[0]) + 1 < vp[0] < max(hp[0], hq[0]) - 1 and min(vp[1], vq[1]) + 1 < hp[1] < max(vp[1], vq[1]) - 1:
                    if arrows[i].get('cross') or arrows[j].get('cross'):
                        cross_ok += 1
                    else:
                        cross += 1
                        per[i], per[j] = per.get(i, 0) + 1, per.get(j, 0) + 1
        bends = sum(len(p) - 2 for p in routes.values())
        worst = max(routes, key=lambda i: sum(abs(p[0] - q[0]) + abs(p[1] - q[1]) for p, q in zip(routes[i], routes[i][1:])) /
                    max(60, abs(routes[i][0][0] - routes[i][-1][0]) + abs(routes[i][0][1] - routes[i][-1][1])))
        wl = sum(abs(p[0] - q[0]) + abs(p[1] - q[1]) for p, q in zip(routes[worst], routes[worst][1:]))
        wd = max(60, abs(routes[worst][0][0] - routes[worst][-1][0]) + abs(routes[worst][0][1] - routes[worst][-1][1]))
        I.append(f'connections: {len(arrows)} edges, {len(routes)} routed around boxes, {cross} crossings{f' (and {cross_ok} on edges marked cross="ok")' if cross_ok else ''}, {bends / max(1, len(routes)):.1f} bends per edge, '
                 f'longest detour x{wl / wd:.1f} ({arrows[worst]["from"]} -> {arrows[worst]["to"]})')
        if cross > max(2, 0.2 * len(routes)):
            top = ', '.join(f'{arrows[i]["from"]} -> {arrows[i]["to"]} ({k})' for i, k in sorted(per.items(), key=lambda v: -v[1])[:4])
            W.append(f'{cross} edge crossings for {len(routes)} edges, most on {top}: reorder or regroup the nodes so connected ones sit next to each other; '
                     'an edge that is meant to cut across the flow (a skip, a feedback loop) can be marked cross="ok"')
        if wl / wd > 2.6 and wl > 600:
            W.append(f'edge {arrows[worst]["from"]} -> {arrows[worst]["to"]} takes a long way round (x{wl / wd:.1f}): bring the two nodes closer or clear the lane between them')
        if bends / max(1, len(routes)) > 2.5:
            W.append('edges bend more than 2.5 times on average: align connected nodes on the same row or column')
    unlabeled = [a for a in arrows if not a.get('label')]
    if len(arrows) >= 6 and len(unlabeled) > 0.6 * len(arrows) and not page.get('legend'):
        W.append(f'{len(unlabeled)} of {len(arrows)} edges have no label: say on each edge what the relation is (causes, pays, evidence for ...), or explain the arrow colours in a legend element marked data-fc-legend')
    # 4b. codes: a text that points to "P7" needs a node P7; a walk marked data-fc-walk must follow real arrows
    code_re = r'[A-Za-z]{1,3}\d{1,3}[a-z]?'
    codes = {i.lower(): i for i in data.get('ids', []) if re.fullmatch(code_re, i)}
    codes.update({k.lower(): v for k, v in (data.get('codes') or {}).items()})
    if len(codes) >= 4:
        prefixes = {re.match(r'[a-z]*', k)[0] for k in codes}
        dangling = {}
        for o in texts:
            for m in re.finditer(r'(?<![\w.#-])(' + code_re + r')(?![\w-])', plain(o['text'])):
                k = m[1].lower()
                if m[1][0].isupper() and k not in codes and re.match(r'[a-z]*', k)[0] in prefixes:
                    dangling.setdefault(m[1], o)
        for k, o in sorted(dangling.items())[:12]:
            W.append(f'the text {snip(o)} names {k}, but no node on the chart has that code')
        joined = {(a['from'].lower(), a['to'].lower()) for a in arrows} | {(a['to'].lower(), a['from'].lower()) for a in arrows}
        for wk in data.get('walks', []):
            tk = [t.strip('.,;:()[]') for t in wk.replace('->', ' → ').replace('→', ' → ').split()]
            gaps = [f'{a} and {b}' for a, arrow, b in zip(tk, tk[1:], tk[2:]) if arrow == '→' and a.lower() in codes and b.lower() in codes
                    and (codes[a.lower()].lower(), codes[b.lower()].lower()) not in joined]
            if gaps:
                W.append(f'walk "{wk[:40]}": no arrow joins {"; ".join(gaps[:6])}  -> add the arrow, or the walk skips a step')
    # 5. dead space inside containers
    kids = {}
    for o in objs:
        if o.get('parent', -1) >= 0 and not o.get('sub'):
            kids.setdefault(o['parent'], []).append(o)
    ends = [(r['x'] + r['w'] / 2, r['y'] + r['h'] / 2) for a in arrows for r in (a.get('ends') or {}).values() if r]
    for n, p in shapes.items():
        ks = kids.get(n, [])
        if p['w'] * p['h'] < 250000 or len(ks) < 2:
            continue
        if any(p['x'] < x < p['x'] + p['w'] and p['y'] < y < p['y'] + p['h'] for x, y in ends):
            continue      # it holds connected nodes: the free space is the channels the edges and labels need
        gx = 40
        nx, ny = max(1, int(p['w'] // gx)), max(1, int(p['h'] // gx))
        grid = bytearray(nx * ny)
        for k in ks:
            for cx in range(max(0, int((k['x'] - p['x']) // gx)), min(nx, int((k['x'] + k['w'] - p['x']) // gx) + 1)):
                for cy in range(max(0, int((k['y'] - p['y']) // gx)), min(ny, int((k['y'] + k['h'] - p['y']) // gx) + 1)):
                    grid[cy * nx + cx] = 1
        fill = sum(grid) / len(grid)
        if fill < 0.45:
            name = p['el'] or p['src'].get('cls') or p['src'].get('tag')
            W.append(f'dead space: container "{name}" at ({p["x"]:.0f},{p["y"]:.0f}) {p["w"]:.0f}x{p["h"]:.0f} is only {fill * 100:.0f}% used  -> shrink it, add columns, or balance the content')
    # 6. zoom ladder: what is readable at which zoom
    sizes = sorted({o['size'] for o in texts})
    I.append(f'page {page["w"]:.0f} x {page["h"]:.0f} world units, {len(objs)} boxes ({len(texts)} text), {len(data.get("arrows", []))} arrows, text sizes: {" ".join(num(s) for s in sizes)}')
    if len(sizes) > 9:
        W.append(f'{len(sizes)} different text sizes: a type scale of 5-8 steps reads as designed, more reads as noise')
    for label, sw, sh in (('laptop 1920x1080', 1920, 950), ('TV 4K at 175%', 3840 / 1.75, 1100)):
        z = min(sw / page['w'], sh / page['h'], 1)
        need = 9 / z
        vis = [o for o in texts if max(k['size'] for ln in o['src']['lines'] for k in ln) >= need]
        names = '; '.join(plain(o['text'])[:28] for o in sorted(vis, key=lambda o: -o['size'])[:6])
        I.append(f'whole chart on {label}: zoom {z * 100:.0f}%, text must be >= {need:.0f}px to be readable there: {len(vis)} of {len(texts)} blocks are ({names})')
        if len(texts) > 30 and len(vis) < 3:
            W.append(f'at the whole-chart zoom on {label} almost nothing is readable: add landmark labels of {need:.0f}px or more (title, section names)')
    return E, W, I


# ------------------------------------------------------------------------------------------------ previews
def bounds_of(fchart):
    xs0, ys0, xs1, ys1 = [], [], [], []
    for line in open(fchart, encoding='utf-8'):
        if line.startswith('box '):
            m = {k: float(v) for k, v in re.findall(r' (x|y|w|h)=(-?[\d.]+)', line)}
            x, y, w, h = m.get('x', 0), m.get('y', 0), m.get('w', 160), m.get('h', 60)
            xs0.append(x), ys0.append(y), xs1.append(x + w), ys1.append(y + h)
    if not xs0:
        raise Err('no boxes in ' + fchart)
    return min(xs0), min(ys0), max(xs1), max(ys1), list(zip(xs0, ys0, xs1, ys1))


def export_list(fchart, jobs):
    """jobs: [(png, scale, x, y, w, h)] -> one fastchart process writes them all"""
    with tempfile.TemporaryDirectory() as tmp:
        lst = os.path.join(tmp, 'list.txt')
        with open(lst, 'w') as f:
            for png, sc, x, y, w, h in jobs:
                f.write(f'{png} {sc:.5f} {x:.1f} {y:.1f} {w:.1f} {h:.1f}\n')
        env = dict(os.environ, XDG_CONFIG_HOME=tmp, XDG_DATA_HOME=tmp)
        r = subprocess.run([FASTCHART, fchart, '-theme', 'light', '-export-bg', '#ffffff', '-export-list', lst], env=env, capture_output=True, text=True, timeout=600)
        if r.returncode:
            raise Err('fastchart export failed: ' + (r.stderr or r.stdout)[-600:])


def shots(fchart, quiet=False):
    if not caps()['v2']:
        raise Err('this fastchart build has no -export-list yet: previews need the v2 engine')
    x0, y0, x1, y1, rects = bounds_of(fchart)
    W, H = x1 - x0, y1 - y0
    name = os.path.basename(fchart)[:-7]
    d = os.path.join(os.path.dirname(os.path.abspath(fchart)), '.preview', name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    m = 0.02 * max(W, H)
    jobs = [(os.path.join(d, 'overview.png'), min(1, 2000 / (W + 2 * m), 2000 / (H + 2 * m)), x0 - m, y0 - m, W + 2 * m, H + 2 * m)]
    listing = [f'overview.png   whole chart at {jobs[0][1] * 100:.0f}%']
    for tag, sc in (('half', 0.5), ('full', 1.0)):
        tw, th = TILE[0] / sc, TILE[1] / sc
        if sc < 1 and jobs[0][1] >= 0.35:
            continue  # the overview already shows that level
        nx, ny = max(1, math.ceil(W / tw)), max(1, math.ceil(H / th))
        tw, th = W / nx + 20, H / ny + 20      # even tiles that just cover the chart
        for r in range(ny):
            for c in range(nx):
                tx, ty = x0 - 10 + c * (tw - 20), y0 - 10 + r * (th - 20)
                if not any(a < tx + tw and b < ty + th and e > tx and f > ty for a, b, e, f in rects):
                    continue
                fn = f'{tag}-r{r + 1}c{c + 1}.png'
                jobs.append((os.path.join(d, fn), sc, tx, ty, tw, th))
                listing.append(f'{fn}   {sc * 100:.0f}% zoom, world x {tx:.0f}..{tx + tw:.0f}, y {ty:.0f}..{ty + th:.0f}')
    export_list(fchart, jobs)
    with open(os.path.join(d, 'INDEX.txt'), 'w') as f:
        f.write('\n'.join(listing) + '\n')
    if not quiet:
        print(f'previews in {os.path.relpath(d)}/  ({len(jobs)} images; rows r1.. top to bottom, columns c1.. left to right)')
        for s in listing:
            print('  ' + s)
    return d


def crop(fchart, x, y, w, h, scale=1.0, out=None):
    name = os.path.basename(fchart)[:-7]
    d = os.path.join(os.path.dirname(os.path.abspath(fchart)), '.preview', name)
    os.makedirs(d, exist_ok=True)
    out = out or os.path.join(d, f'crop-{x:.0f}-{y:.0f}-{w:.0f}x{h:.0f}@{scale:g}.png')
    export_list(fchart, [(os.path.abspath(out), scale, x, y, w, h)])
    print(out)


# ------------------------------------------------------------------------------------------------ commands
def snapshot(chart, repo, commit, files):
    """freeze the code a chart is about: the files as they are at one commit, into <chart>-sources/ (step 2 of the method
    for code; the working tree may change while you write, and line numbers must stay citable)"""
    def git(*a):
        r = subprocess.run(['git', '-C', repo] + list(a), capture_output=True)
        if r.returncode:
            raise Err('git ' + ' '.join(a) + ': ' + r.stderr.decode(errors='replace').strip()[:300])
        return r.stdout
    full = git('rev-parse', commit).decode().strip()
    when = git('show', '-s', '--format=%ci  %s', full).decode().strip()
    d = re.sub(r'\.(html|fchart)$', '', chart) + '-sources'
    os.makedirs(d, exist_ok=True)
    for f in files:
        body = git('show', f'{full}:./{f}')       # ./ = relative to REPO, which may be a folder inside the repository
        with open(os.path.join(d, f.replace('/', '__')), 'wb') as fh:
            fh.write(body)
    with open(os.path.join(d, 'SNAPSHOT.txt'), 'a', encoding='utf-8') as fh:
        fh.write(f'repo {os.path.abspath(repo)}\ncommit {full}\n{when}\nfiles: {" ".join(files)}\n\n')
    print(f'{len(files)} files of {full[:10]} in {os.path.relpath(d)}/  (cite them as file:lines plus the function or field name, and print the commit on the chart)')


def as_text(path, out=None):
    """every node with its code and every edge as a sentence: the form in which a chart is checked against its sources"""
    data = layout(path)
    items = data['items']
    by_n = {it['n']: it for it in items}
    arrows = data.get('arrows', [])
    labs = {a['labelId'] for a in arrows if a.get('labelId')}
    words = lambda it: ' '.join(''.join((' ' if k['sp'] else '') + k['t'] for k in ln).strip() for ln in it['lines'])

    def owner(it):          # nearest element with an id that holds this text
        if it.get('id'):
            return it['id']
        p = it.get('parent', -1)
        while p >= 0:
            if by_n[p].get('id'):
                return by_n[p]['id']
            p = by_n[p]['parent']
        return ''
    nodes, order, free = {}, [], []
    for it in items:
        if it['k'] != 'text':
            continue
        o = owner(it)
        if o in labs:
            continue
        if o:
            if o not in nodes:
                order.append(o)
            nodes.setdefault(o, []).append(words(it))
        else:
            free.append((round(it['top'] / 40), it['cl'], words(it)))
    L = [f'# {data["page"].get("title") or os.path.basename(path)}', '', f'## Nodes ({len(order)} elements with an id)', '']
    L += [f'[{o}] ' + ' | '.join(nodes[o]) for o in order]
    L += ['', f'## Edges ({len(arrows)}), each to be read as a sentence', '']
    head = lambda o: (nodes.get(o) or ['(no text)'])[0][:70] if len(nodes.get(o) or []) < 2 else ' | '.join(nodes[o][:2])[:70]
    L += [f'{a["from"]} --[{a["label"] or "NO LABEL"}]--> {a["to"]}      ({head(a["from"])}  ->  {head(a["to"])})' for a in arrows]
    L += ['', '## Text outside any id (titles, legends, notes), top to bottom', '']
    L += [t for _, _, t in sorted(free)]
    text = '\n'.join(L) + '\n'
    if out:
        with open(out, 'w', encoding='utf-8') as f:
            f.write(text)
        print(f'{len(order)} nodes, {len(arrows)} edges: {out}')
    else:
        print(text)


def build(path, legacy=False, do_shots=True, write=True):
    data = layout(path)
    text, objs = compile_page(data, os.path.basename(path), legacy)
    E, W, I = lint(data, objs)
    out = path[:-5] + '.fchart'
    if write:
        with open(out, 'w', encoding='utf-8') as f:
            f.write(text)
    for s in I:
        print('info: ' + s)
    for s in W:
        print('warning: ' + s)
    for s in E:
        print('ERROR: ' + s)
    if write:
        print(f'{"built with errors" if E else "built"}: {os.path.relpath(out)}  ({len(E)} errors, {len(W)} warnings)')
        if do_shots and caps()['v2'] and not legacy:
            shots(out)
    return 1 if E else 0


def main(argv):
    if len(argv) < 2 or argv[0] in ('-h', '--help'):
        print(__doc__)
        return 2
    cmd, path = argv[0], argv[1]
    flags = [a for a in argv[2:] if a.startswith('--')]
    args = [a for a in argv[2:] if not a.startswith('--')]
    try:
        if cmd == 'build':
            return build(path, '--legacy' in flags, '--no-shots' not in flags)
        if cmd == 'lint':
            return build(path, write=False)
        if cmd == 'shots':
            shots(path)
            return 0
        if cmd == 'text':
            as_text(path, args[0] if args else None)
            return 0
        if cmd == 'snapshot':
            if len(args) < 3:
                raise Err('usage: fc.py snapshot chart.html REPO COMMIT file [file ...]')
            snapshot(path, args[0], args[1], args[2:])
            return 0
        if cmd == 'crop':
            v = [float(a) for a in args[:5]]
            crop(path, *v[:4], scale=v[4] if len(v) > 4 else 1.0, out=args[5] if len(args) > 5 else None)
            return 0
        raise Err(f'unknown command {cmd}')
    except Err as e:
        print(f'ERROR: {e}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
