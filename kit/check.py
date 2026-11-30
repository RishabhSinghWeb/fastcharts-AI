#!/usr/bin/env python3
"""check.py - does the text on a chart come from its sources?   python3 kit/check.py chart.fchart sources_dir [more_dirs ...] [report.md]

Reads every text box of the built .fchart and every text file under the sources folder (one .txt per page works best
for documents; code files as they are, see `fc.py snapshot`), then checks mechanically:
  1. quotations ("..."): every quoted run of 3+ words must appear in a source, words in order (gaps allowed, because
     two-column pages interleave side boxes with the main text);
  2. numbers (years, sizes, counts): every number on the chart must occur somewhere in the sources;
  3. references: every "Source N", "Fig. N.M", "Timeline N" named on the chart must be printed in the sources;
  4. names: every capitalised word inside a sentence must occur in the sources;
  5. coverage, the other way round: names and numbers of the first sources folder that the chart never mentions (advice);
  6. code citations ("render.cpp:836-877 ensureCap, uploadArray"): the file is in the sources, the lines exist, and each
     identifier named after the range occurs in those lines.
It cannot judge paraphrase or reasoning: it finds what a reviewer should look at first. Exit code 1 if anything is flagged.
"""
import os, re, sys

BINARY = {'png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'pdf', 'zip', 'gz', 'xz', 'ttf', 'otf', 'woff', 'woff2', 'o', 'so', 'bin', 'json'}
CODE_EXT = r'(?:cpp|cc|c|h|hpp|py|js|mjs|ts|tsx|rs|go|java|kt|swift|glsl|vert|frag|sh|css|html|md|toml|yaml|yml|sql|txt)'
SEG = re.compile(r'(?<![\w/])[\w.-]+\.' + CODE_EXT + r':\d[^·;|)]*')    # one code citation: file.ext:lines names, lines names
TAGS = re.compile(r'\[/?(?:b|i|m|c|color|s|size|left|center|right)(?:=[^\]]*)?\]')


def norm(s):
    s = s.replace('’', "'").replace('‘', "'").replace('“', '"').replace('”', '"').replace('–', '-').replace('—', '-').replace('…', ' ... ')
    return s


def words(s):
    return re.findall(r"[a-z0-9]+(?:[.,][0-9]+)*", norm(s).lower())


def chart_texts(path):
    out = []
    for line in open(path, encoding='utf-8'):
        m = re.search(r' text="((?:[^"\\]|\\.)*)"', line)
        if line.startswith('box ') and m:
            t = m[1].replace('\\n', ' ').replace('\\"', '"').replace('\\\\', '\\')
            t = TAGS.sub('', t).replace('[[', '[')
            if t.strip():
                out.append(re.sub(r'\s+', ' ', t).strip())
    return out


def load_sources(d):
    pages = []
    for root, _, files in os.walk(d):
        for f in sorted(files):
            if f.rsplit('.', 1)[-1].lower() not in BINARY and os.path.getsize(os.path.join(root, f)) < 4_000_000:
                raw = open(os.path.join(root, f), encoding='utf-8', errors='replace').read()
                # a hyphen at a line end is either a broken word or a real hyphen: index both readings
                pages.append((os.path.relpath(os.path.join(root, f), d), words(raw) + ['|'] + words(re.sub(r'-\n\s*', '', raw)), norm(raw)))
    return pages


def find_seq(q, toks, gap=40):
    """best ordered match of the word list q in toks: (matched fraction, position). Words may be `gap` tokens apart."""
    if not q:
        return 1.0, 0
    best = (0.0, 0)
    starts = [i for i, t in enumerate(toks) if t == q[0]]
    for st in starts:
        pos, hit = st, 1
        for w in q[1:]:
            nxt = next((j for j in range(pos + 1, min(len(toks), pos + 1 + gap)) if toks[j] == w), None)
            if nxt is None:
                continue
            pos, hit = nxt, hit + 1
        if hit / len(q) > best[0]:
            best = (hit / len(q), st)
            if hit == len(q):
                break
    return best


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    texts = chart_texts(argv[0])
    dirs = [a for a in argv[1:] if os.path.isdir(a)]
    out = next((a for a in argv[1:] if a.endswith('.md')), None)
    pages = [pg for d in dirs for pg in load_sources(d)]
    argv = [argv[0], ', '.join(dirs)] + ([out] if out else [])
    if not pages:
        print('no .txt files under ' + argv[1])
        return 2
    vocab = set(w for _, toks, _ in pages for w in toks)
    rawall = ' '.join(r for _, _, r in pages)
    R, flagged = [], 0
    # 1. quotations
    quotes = []
    for t in texts:
        segs = norm(t).split('"')            # odd pieces are inside quotation marks
        for q in segs[1::2]:
            if any(o is not t and q.strip().lower() in o.lower() for o in texts):
                continue                         # the chart quoting one of its own titles
            for part in re.split(r'\s*(?:\.\.\.|…)\s*', q):
                w = words(part)
                if len(w) >= 3:
                    quotes.append((part.strip(), w))
    R.append(f'## 1. Quotations ({len(quotes)} quoted passages of 3+ words)\n')
    bad = []
    for part, w in quotes:
        frac, page = max(((find_seq(w, toks)[0], name) for name, toks, _ in pages), key=lambda v: v[0])
        if frac < 0.999:      # a passage may run over a page break: try each page joined to the next
            f2, p2 = max(((find_seq(w, a[1] + b[1])[0], a[0] + ' + ' + b[0]) for a, b in zip(pages, pages[1:])), key=lambda v: v[0])
            if f2 > frac:
                frac, page = f2, p2
        if frac < 0.999:
            bad.append(f'- **{frac * 100:.0f}% found** (closest: {page}): "{part}"')
        else:
            R.append(f'- ok, {page}: "{part[:90]}"')
    flagged += len(bad)
    R.append('\n**Not found word for word:**\n' + ('\n'.join(bad) if bad else 'none') + '\n')
    # 2. numbers
    nums = {}
    for t in texts:
        if re.fullmatch(r'[\d,.\s-]+', t):
            continue                             # a bare number is an axis tick, not a statement
        tn = SEG.sub(lambda m: re.sub(r'\d', '', m[0]), t)      # line numbers of code citations are checked in section 6
        for m in re.finditer(r'(?<![\w.])\d[\d,]*(?:\.\d+)?(?![\w])', tn):
            n = m[0].rstrip(',')
            nums.setdefault(n, t)
    miss = []
    for n, ctx in sorted(nums.items()):
        plain = n.replace(',', '')
        if n.lower() in vocab or plain in vocab or re.search(r'(?<!\d)' + re.escape(n) + r'(?!\d)', rawall) or re.search(r'(?<!\d)' + re.escape(plain) + r'(?!\d)', rawall):
            continue
        i = ctx.find(n)
        miss.append(f'- **{n}** in: "...{ctx[max(0, i - 50):i + 60]}..."')
    flagged += len(miss)
    R.append(f'## 2. Numbers ({len(nums)} different numbers on the chart)\n\n**Not in the sources:**\n' + ('\n'.join(miss) if miss else 'none') + '\n')
    # 3. references
    refs = set()
    for t in texts:
        for m in re.finditer(r'\b(Source|SOURCE|Fig\.|FIG\.|Timeline|TIMELINE|Map|MAP)\s+(\d+(?:\.\d+)?)(?:\s*(?:-|to|TO)\s*(\d+(?:\.\d+)?))?', t):
            kind = m[1].rstrip('.').capitalize()
            for v in (m[2], m[3]):
                if v:
                    refs.add((kind, v))
        for m in re.finditer(r'(?<![\d.])(\d+\.\d+)(?:-(\d+\.\d+))?(?![\d.])', t):   # bare "7.13-7.15" after a Fig. label
            if re.search(r'(?i)\bfig', t):       # "Fig", not "config"
                for v in (m[1], m[2]):
                    if v:
                        refs.add(('Fig', v))
    missr = []
    for kind, v in sorted(refs):
        pat = (r'Fig\.?\s*' if kind == 'Fig' else kind + r'\s*') + re.escape(v) + r'(?!\d)'
        if not re.search(pat, rawall, re.I):
            missr.append(f'- **{kind} {v}** is named on the chart but not printed in the sources')
    flagged += len(missr)
    R.append(f'## 3. References ({len(refs)}: Source / Fig. / Timeline numbers)\n\n**Not in the sources:**\n' + ('\n'.join(missr) if missr else 'none') + '\n')
    # 4. names
    names = {}
    for t in texts:
        for m in re.finditer(r"(?<=[a-z,;:)] )([A-Z][a-z]{2,}(?:-[A-Za-z]+)?)(?![A-Za-z0-9])", t):      # whole words: not the start of GrapheneOS
            names.setdefault(m[1], t)
    missn = []
    for n, ctx in sorted(names.items()):
        ok = lambda w: w in vocab or w + 's' in vocab or (w.endswith('s') and w[:-1] in vocab)
        if all(ok(p) for p in words(n)):
            continue
        i = ctx.find(n)
        missn.append(f'- **{n}** in: "...{ctx[max(0, i - 40):i + 50]}..."')
    flagged += len(missn)
    R.append(f'## 4. Names ({len(names)} capitalised words inside sentences)\n\n**Not in the sources:**\n' + ('\n'.join(missn) if missn else 'none') + '\n')
    # 5. coverage, the other way round: what the first source folder names that the chart never mentions (advice, not errors)
    first = [pg for pg in load_sources(dirs[0])]
    cv = set(w for t in texts for w in words(t))
    okc = lambda w: w in cv or w + 's' in cv or (w.endswith('s') and w[:-1] in cv)
    cnt = {}
    for _, _, raw in first:
        for m in re.finditer(r"(?<=[a-z,;:)] )([A-Z][a-z]{3,}(?:-[A-Za-z]+)?)", raw):
            cnt[m[1]] = cnt.get(m[1], 0) + 1
    absent = sorted(((n, k) for n, k in cnt.items() if not all(okc(p) for p in words(n))), key=lambda v: -v[1])
    nums_src = {}
    for _, _, raw in first:
        for m in re.finditer(r'(?<![\w.,])\d{2,4}(?:,\d{3})?(?![\w.,]\d)', raw):
            nums_src[m[0]] = nums_src.get(m[0], 0) + 1
    chart_all = ' '.join(texts)
    absent_n = sorted((n for n in nums_src if not re.search(r'(?<!\d)' + re.escape(n) + r'(?!\d)', chart_all) and not re.search(r'(?<!\d)' + re.escape(n.replace(',', '')) + r'(?!\d)', chart_all)), key=lambda n: -nums_src[n])
    R.append(f'## 5. Coverage: in `{dirs[0]}` but not on the chart (review these: is anything important missing?)\n')
    R.append('**Names:** ' + (', '.join(f'{n} ({k})' for n, k in absent[:80]) or 'none') + '\n')
    R.append('**Numbers:** ' + (', '.join(f'{n}' for n in absent_n[:80]) or 'none') + '\n')
    # 6. code citations: file:lines symbol
    cites, badc = 0, []
    files = {}
    for name, _, raw in pages:
        files.setdefault(os.path.basename(name).split('__')[-1], raw.split('\n'))
    ident = lambda w: bool(re.fullmatch(r'[A-Za-z_]\w*(?:::\w+)*(?:\(\))?', w)) and bool(re.search(r'[a-z0-9][A-Z]|_|::|\(\)$', w))
    for t in texts:
        for m in SEG.finditer(t):
            fname, rest = m[0].split(':', 1)
            for part in re.split(r',\s*(?=\d)', rest):
                pm = re.match(r'\s*(\d+)(?:-\s*(\d+))?(.*)', part)
                if not pm:
                    continue
                cites += 1
                a, b = int(pm[1]), int(pm[2] or pm[1])
                lines = files.get(fname)
                if lines is None:
                    badc.append(f'- **{fname}:{a}** is cited but `{fname}` is not in the sources')
                    continue
                if b > len(lines) or a < 1 or a > b:
                    badc.append(f'- **{fname}:{a}-{b}**: the file in the sources has {len(lines)} lines')
                    continue
                body = "\n".join(lines[max(0, a - 120):b + 3])   # the name may be that of the enclosing function, further up
                for w in re.findall(r'[A-Za-z_][\w:]*(?:\(\))?', pm[3]):
                    if ident(w) and not re.search(r'(?<!\w)' + re.escape(w.split('::')[-1].rstrip('()')) + r'(?!\w)', body):
                        badc.append(f'- **{fname}:{a}-{b} {w}**: `{w}` does not occur in those lines of the source')
    if cites:
        flagged += len(badc)
        R.append(f'## 6. Code citations ({cites} file:line ranges)\n\n**Wrong:**\n' + ('\n'.join(badc) if badc else 'none') + '\n')
    head = [f'# Source check: {os.path.basename(argv[0])}', '',
            f'{len(texts)} text boxes checked against {len(pages)} source pages in `{argv[1]}`. **{flagged} items flagged.**',
            'Mechanical check: it proves quotations, numbers, reference numbers and names occur in the sources; it does not judge paraphrase or reasoning.', '']
    rep = '\n'.join(head + R)
    if len(argv) > 2:
        open(argv[2], 'w', encoding='utf-8').write(rep + '\n')
        print(f'{flagged} items flagged; report: {argv[2]}')
    else:
        print(rep)
    return 1 if flagged else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
