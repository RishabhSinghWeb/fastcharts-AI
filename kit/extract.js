// extract.js - runs inside the page (headless Chrome), turns the laid-out DOM into a flat list of
// shapes, text blocks, images and arrows in page px. kit/fc.py injects it and reads the JSON it leaves in
// <pre id="__fc_out">. No dependencies. Coordinates: CSS px from the page's top-left = fastchart world units.
(() => {
'use strict';
const SKIP = new Set(['SCRIPT', 'STYLE', 'TEMPLATE', 'HEAD', 'META', 'LINK', 'TITLE', 'NOSCRIPT', 'FC-ARROW', 'BR']);
const out = {page: {}, items: [], arrows: [], warnings: [], fonts: {}};
const warned = new Set();
const warn = (code, msg, el) => {
    const key = code + '|' + msg;
    if (warned.has(key)) return;
    warned.add(key);
    out.warnings.push({code, msg, where: el ? where(el) : ''});
};
const where = (el) => {
    let s = el.tagName.toLowerCase();
    if (el.id) s += '#' + el.id;
    else if (el.classList.length) s += '.' + [...el.classList].slice(0, 2).join('.');
    const t = (el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 40);
    return t ? `${s} "${t}"` : s;
};
const r2 = (v) => Math.round(v * 100) / 100;

// ---- colours: computed colours are rgb()/rgba()/color(srgb ...); normalise to [r,g,b,a] 0..255 / 0..1
const cvs = document.createElement('canvas');
cvs.width = cvs.height = 1;
const ctx = cvs.getContext('2d', {willReadFrequently: true});
const colCache = new Map();
function rgba(str) {
    if (!str || str === 'transparent') return [0, 0, 0, 0];
    let c = colCache.get(str);
    if (c) return c;
    const m = str.match(/^rgba?\(\s*([\d.]+)[, ]+([\d.]+)[, ]+([\d.]+)(?:\s*[,/]\s*([\d.]+%?))?\s*\)$/);
    if (m) {
        let a = m[4] === undefined ? 1 : m[4].endsWith('%') ? parseFloat(m[4]) / 100 : parseFloat(m[4]);
        c = [Math.round(+m[1]), Math.round(+m[2]), Math.round(+m[3]), a];
    } else {  // oklch(), color-mix() ...: let the canvas resolve it
        ctx.clearRect(0, 0, 1, 1);
        ctx.fillStyle = '#000';
        ctx.fillStyle = str;
        ctx.fillRect(0, 0, 1, 1);
        const d = ctx.getImageData(0, 0, 1, 1).data;
        c = d[3] ? [Math.round(d[0] * 255 / d[3]), Math.round(d[1] * 255 / d[3]), Math.round(d[2] * 255 / d[3]), d[3] / 255] : [0, 0, 0, 0];
    }
    colCache.set(str, c);
    return c;
}
const over = (top, under) => {  // composite top (with alpha) over an opaque colour
    const a = top[3];
    return [0, 1, 2].map((i) => Math.round(top[i] * a + under[i] * (1 - a))).concat(1);
};
const hex = (c, alphaMul = 1) => {
    const a = Math.max(0, Math.min(1, c[3] * alphaMul));
    const h = (v) => v.toString(16).padStart(2, '0');
    return '#' + h(c[0]) + h(c[1]) + h(c[2]) + (a < 0.999 ? h(Math.round(a * 255)) : '');
};

// ---- fonts: width of a space per (family, weight, style), in em
const spaceCache = new Map();
function spaceEm(cs) {
    const key = cs.fontFamily + '|' + cs.fontWeight + '|' + cs.fontStyle;
    let v = spaceCache.get(key);
    if (v === undefined) {
        ctx.font = `${cs.fontStyle} ${cs.fontWeight} 100px ${cs.fontFamily}`;
        v = ctx.measureText(' ').width / 100;
        spaceCache.set(key, v);
    }
    return v;
}

const sx = () => window.scrollX, sy = () => window.scrollY;
const items = out.items;

function transformText(s, tt) {
    if (tt === 'uppercase') return s.toUpperCase();
    if (tt === 'lowercase') return s.toLowerCase();
    if (tt === 'capitalize') return s.replace(/(^|[\s(\[{"'‘“-])(\p{L})/gu, (m, a, b) => a + b.toUpperCase());
    return s;
}

// ---- shapes ------------------------------------------------------------------------------------------------
function shapeOf(el, cs, rect, opacity, under) {
    const bg = rgba(cs.backgroundColor);
    const sides = ['Top', 'Right', 'Bottom', 'Left'].map((s) => {
        const w = parseFloat(cs['border' + s + 'Width']) || 0;
        const st = cs['border' + s + 'Style'];
        const c = rgba(cs['border' + s + 'Color']);
        return (w > 0 && st !== 'none' && st !== 'hidden' && c[3] > 0) ? {w, c, st} : {w: 0, c: [0, 0, 0, 0], st: 'none'};
    });
    const anyBorder = sides.some((s) => s.w > 0);
    const isImg = el.tagName === 'IMG';
    if (cs.backgroundImage && cs.backgroundImage !== 'none') {
        if (/gradient/.test(cs.backgroundImage)) warn('gradient', 'background gradients are not drawn in fastchart (only background-color is)', el);
        else warn('bgimage', 'background-image is not drawn: use an <img> element', el);
    }
    if (cs.boxShadow && cs.boxShadow !== 'none') warn('shadow', 'box-shadow is not drawn in fastchart', el);
    if (cs.transform && cs.transform !== 'none') {
        const m = cs.transform.match(/matrix\(([^)]+)\)/);
        const v = m ? m[1].split(',').map(parseFloat) : null;
        if (!v || Math.abs(v[1]) > 1e-3 || Math.abs(v[2]) > 1e-3) warn('transform', 'rotated or skewed elements come out axis-aligned in fastchart', el);
    }
    if (bg[3] <= 0 && !anyBorder && !isImg) return null;
    const x = rect.left + sx(), y = rect.top + sy(), w = rect.width, h = rect.height;
    if (w < 0.5 || h < 0.5) return null;
    const rad = ['TopLeft', 'TopRight', 'BottomRight', 'BottomLeft'].map((k) => parseFloat(cs['border' + k + 'Radius']) || 0);
    let radius = Math.max(...rad);
    if (/%/.test(cs.borderTopLeftRadius)) radius = Math.min(w, h) / 2 * Math.min(1, parseFloat(cs.borderTopLeftRadius) / 50);
    if (Math.max(...rad) - Math.min(...rad) > 1 && Math.min(...rad) < Math.max(...rad) * 0.5) warn('radius', 'corners with different radii: fastchart uses one radius per box (the largest)', el);
    radius = Math.min(radius, Math.min(w, h) / 2);
    const uniform = sides.every((s) => s.w === sides[0].w && hex(s.c) === hex(sides[0].c));
    const rec = {k: 'shape', x: r2(x), y: r2(y), w: r2(w), h: r2(h), fill: hex(bg, opacity), radius: r2(radius), bw: 0, border: '', id: el.id || '',
                 cls: typeof el.className === 'string' ? el.className : '', tag: el.tagName.toLowerCase()};
    if (anyBorder && uniform) {
        rec.bw = r2(sides[0].w);
        rec.border = hex(sides[0].c, opacity);
        if (sides[0].st === 'dashed' || sides[0].st === 'dotted') warn('dashborder', 'dashed box borders are drawn solid in fastchart', el);
    } else if (anyBorder) {
        // uneven borders (accent stripes): an outer box in the border colour, an inner box inset by each side's width
        const cols = new Set(sides.filter((s) => s.w > 0).map((s) => hex(s.c)));
        if (cols.size > 1) warn('bordercolors', 'sides with different border colours: the first one is used for all', el);
        const c = sides.find((s) => s.w > 0).c;
        const inner = {...rec, x: r2(x + sides[3].w), y: r2(y + sides[0].w), w: r2(w - sides[1].w - sides[3].w), h: r2(h - sides[0].w - sides[2].w)};
        if (bg[3] <= 0) inner.fill = hex(under);  // a transparent card with stripes: the inner box takes the colour behind
        inner.radius = r2(Math.min(radius, Math.min(inner.w, inner.h) / 2));
        inner.sub = 1;
        rec.fill = hex(c, opacity);
        rec.inner = inner;
    }
    return rec;
}

// ---- text --------------------------------------------------------------------------------------------------
// A text owner is the nearest ancestor of a text node that is not display:inline. All its inline text becomes one
// record with explicit lines; fc.py decides whether that is one fastchart box or several.
function ownerOf(node) {
    let e = node.parentElement;
    while (e && e !== document.documentElement) {
        const d = getComputedStyle(e).display;
        if (d !== 'inline' && d !== 'contents') return e;
        e = e.parentElement;
    }
    return document.body;
}

function tokensOf(node, st) {  // words of one text node with their boxes; a word split over lines becomes pieces
    const res = [];
    const data = node.data;
    const range = document.createRange();
    const re = /\S+/g;
    let m;
    while ((m = re.exec(data))) {
        range.setStart(node, m.index);
        range.setEnd(node, m.index + m[0].length);
        const rects = [...range.getClientRects()].filter((r) => r.width > 0 || r.height > 0);
        if (!rects.length) continue;
        const lead = m.index > 0 || res.length > 0;  // whitespace before it inside this node
        if (rects.length === 1 || new Set(rects.map((r) => Math.round(r.top))).size === 1) {
            const l = Math.min(...rects.map((r) => r.left)), rr = Math.max(...rects.map((r) => r.right));
            res.push({t: m[0], x: l, r: rr, y: rects[0].top, b: rects[0].bottom, sp: lead && m.index > 0, st});
        } else {  // broken inside the word: find the pieces character by character
            let cur = null;
            let off = m.index;
            for (const ch of [...m[0]]) {
                range.setStart(node, off);
                range.setEnd(node, off + ch.length);
                off += ch.length;
                const r = range.getClientRects()[0];
                if (!r) continue;
                if (cur && Math.abs(r.top - cur.y) < 1) cur.t += ch, cur.r = r.right;
                else {
                    cur = {t: ch, x: r.left, r: r.right, y: r.top, b: r.bottom, sp: !cur && m.index > 0, st};
                    res.push(cur);
                }
            }
        }
    }
    // whitespace between the previous token and the first word of this node
    if (res.length && /^\s/.test(data)) res[0].sp = true;
    res.trailing = /\s$/.test(data) && data.trim().length > 0;
    res.blank = data.trim().length === 0 && data.length > 0;
    return res;
}

function styleOf(el, opacity) {
    const cs = getComputedStyle(el);
    const fam = cs.fontFamily.toLowerCase();
    if (cs.letterSpacing !== 'normal' && parseFloat(cs.letterSpacing) !== 0) warn('letterspacing', 'letter-spacing is not kept in fastchart', el);
    if (cs.textDecorationLine && cs.textDecorationLine !== 'none') warn('decoration', 'underline / line-through are not drawn in fastchart', el);
    return {size: r2(parseFloat(cs.fontSize)), bold: (parseInt(cs.fontWeight, 10) || 400) >= 600, italic: cs.fontStyle !== 'normal',
            mono: /mono|courier|consolas/.test(fam), color: hex(rgba(cs.color), opacity), tt: cs.textTransform, space: spaceEm(cs), fam: cs.fontFamily};
}

function collectText(ownerEl, opacity, under, depthPath) {
    // inline text of this owner only: stop at descendants that are owners themselves
    const toks = [];
    let pendingSpace = false;
    const styleCache = new Map();
    const walk = (node) => {
        for (const ch of node.childNodes) {
            if (ch.nodeType === 3) {
                let st = styleCache.get(node);
                if (!st) styleCache.set(node, st = styleOf(node, opacity));
                const ts = tokensOf(ch, st);
                if (ts.blank) { pendingSpace = toks.length > 0; continue; }
                if (ts.length && pendingSpace) ts[0].sp = true;
                for (const t of ts) toks.push(t);
                pendingSpace = ts.trailing;
            } else if (ch.nodeType === 1) {
                if (ch.tagName === 'BR') { if (toks.length) toks[toks.length - 1].br = true; pendingSpace = false; continue; }
                if (SKIP.has(ch.tagName)) continue;
                const cs = getComputedStyle(ch);
                if (cs.display === 'none' || cs.visibility === 'hidden') continue;
                if (cs.display === 'inline' || cs.display === 'contents') walk(ch);
                else pendingSpace = false;  // an atomic inline or a block: its text belongs to it
            }
        }
    };
    walk(ownerEl);
    if (!toks.length) return null;
    toks[0].sp = false;
    // lines: a token continues the line when it sits to the right of the previous one and overlaps it vertically
    const lines = [];
    let cur = null;
    for (const t of toks) {
        const p = cur && cur[cur.length - 1];
        const same = p && !p.br && t.x >= p.r - 1.5 && Math.min(t.b, p.b) - Math.max(t.y, p.y) > 0.4 * Math.min(t.b - t.y, p.b - p.y);
        if (same) cur.push(t);
        else lines.push(cur = [t]);
    }
    const cs = getComputedStyle(ownerEl);
    const fs = parseFloat(cs.fontSize);
    const rect = ownerEl.getBoundingClientRect();
    const pl = parseFloat(cs.paddingLeft) + parseFloat(cs.borderLeftWidth), pr = parseFloat(cs.paddingRight) + parseFloat(cs.borderRightWidth);
    let align = cs.textAlign;
    align = align === 'center' ? 'center' : (align === 'right' || align === 'end') ? 'right' : 'left';
    if (cs.textAlign === 'justify') warn('justify', 'justified text comes out left-aligned in fastchart', ownerEl);
    const lh = cs.lineHeight === 'normal' ? 0 : r2(parseFloat(cs.lineHeight) / fs);
    return {
        k: 'text', align, lh, size: r2(fs), cl: r2(rect.left + sx() + pl), cr: r2(rect.right + sx() - pr), top: r2(rect.top + sy()), bottom: r2(rect.bottom + sy()),
        under: hex(under), id: ownerEl.id || '', tag: ownerEl.tagName.toLowerCase(),
        lines: lines.map((ln) => ln.map((t) => ({
            t: transformText(t.t, t.st.tt), x: r2(t.x + sx()), r: r2(t.r + sx()), y: r2(t.y + sy()), b: r2(t.b + sy()), sp: t.sp ? 1 : 0,
            size: t.st.size, bold: t.st.bold ? 1 : 0, italic: t.st.italic ? 1 : 0, mono: t.st.mono ? 1 : 0, color: t.st.color, space: r2(t.st.space * t.st.size),
        }))),
    };
}

// inline descendants of a block that have a background (a <mark>, a highlighted span, a chip): one shape per line fragment
function inlineShapes(block, op, under, parentShape, group) {
    for (const d of block.querySelectorAll('*')) {
        if (d.tagName === 'IMG' || SKIP.has(d.tagName)) continue;
        const cs = getComputedStyle(d);
        if (cs.display !== 'inline' || rgba(cs.backgroundColor)[3] <= 0) continue;
        let a = d.parentElement;                      // the nearest ancestor that is not inline must be this block
        while (a && a !== block && getComputedStyle(a).display === 'inline') a = a.parentElement;
        if (a !== block) continue;
        for (const r of d.getClientRects()) {
            if (r.width < 0.5) continue;
            const s = shapeOf(d, cs, r, op, under);
            if (s) { s.n = items.length; s.parent = parentShape; s.group = group; s.inline = 1; delete s.inner; items.push(s); }
        }
    }
}

// ---- walk --------------------------------------------------------------------------------------------------
let seq = 0;
function visit(el, opacity, under, parentShape, group) {
    if (SKIP.has(el.tagName) || el.id === '__fc_out') return;
    if (el.tagName.toLowerCase() === 'svg') {
        if (!el.hasAttribute('data-fc-overlay')) warn('svg', 'inline <svg> is not converted: draw with boxes and fc-arrow, or use an <img>', el);
        return;
    }
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') return;
    const op = opacity * (parseFloat(cs.opacity) || (cs.opacity === '0' ? 0 : 1));
    if (op <= 0.01) return;
    const rect = el.getBoundingClientRect();
    if (el.hasAttribute('data-fc-group')) group = 'g' + (++seq);
    let myShape = parentShape;
    const inlineEl = cs.display === 'inline';
    let rec = null;
    if (inlineEl && el.tagName !== 'IMG') {
        // an inline element with a background (a <mark>, a chip) was already drawn by its block, under the block's text: see inlineShapes()
    } else {
        rec = shapeOf(el, cs, rect, op, under);
    }
    if (rec) {
        rec.n = items.length;
        rec.parent = parentShape;
        rec.group = group;
        if (el.hasAttribute('data-fc-lock')) rec.lock = 1;
        if (el.hasAttribute('data-fc-node')) rec.role = 'node';             // routing: always an obstacle, whatever it holds
        if (el.hasAttribute('data-fc-container')) rec.role = 'container';   // routing: never an obstacle, edges may cross it
        if (el.tagName === 'IMG') {
            rec.k = 'img';
            rec.src = el.currentSrc || el.src;
            rec.fit = cs.objectFit === 'cover' ? 'cover' : cs.objectFit === 'fill' ? 'stretch' : 'contain';
            if (!el.complete || !el.naturalWidth) warn('imgload', 'image did not load: ' + el.getAttribute('src'), el);
        }
        const inner = rec.inner;
        delete rec.inner;
        items.push(rec);
        myShape = rec.n;
        if (inner) { inner.n = items.length; inner.parent = rec.n; inner.group = group; items.push(inner); }
        const fillC = rgba(cs.backgroundColor);
        if (fillC[3] > 0) under = over([fillC[0], fillC[1], fillC[2], fillC[3] * op], under);
    }
    if (el.tagName === 'IMG') return;
    if (!inlineEl && cs.display !== 'contents') {
        inlineShapes(el, op, under, myShape, group);       // before the text, so the text is drawn on top of them
        const t = collectText(el, op, under);
        if (t) { t.n = items.length; t.parent = myShape; t.group = group; items.push(t); }
        if ((cs.overflowX === 'hidden' || cs.overflowY === 'hidden') && (el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1))
            warn('clip', 'content is cut by overflow:hidden in the page, but fastchart does not clip: it will spill out', el);
    }
    for (const pe of ['::before', '::after']) {
        const c = getComputedStyle(el, pe).content;
        if (c && c !== 'none' && c !== 'normal' && c !== '""' && c !== "''") warn('pseudo', `text or shapes made with ${pe} do not reach fastchart: use a real element`, el);
    }
    for (const ch of el.children) visit(ch, op, under, myShape, group);
}

function arrows() {
    if (document.querySelector('fc-arrow') && typeof window.fcLayoutArrows !== 'function')
        warn('arrow', 'the page has <fc-arrow> elements but does not include kit/fc.js: no arrows were made');
    for (const a of window.fcArrows || []) {
        if (a.bad) { warn('arrow', a.bad); continue; }
        const p = (v) => [r2(v[0]), r2(v[1])];
        const rr = (id) => { const e = document.getElementById(id); if (!e) return null; const r = e.getBoundingClientRect(); return {x: r2(r.left + sx()), y: r2(r.top + sy()), w: r2(r.width), h: r2(r.height)}; };
        out.arrows.push({from: a.from, to: a.to, color: hex(rgba(a.color)), width: a.width, heads: a.heads, dash: a.dash,
                         p0: p(a.p0), c0: p(a.c0), c1: p(a.c1), p1: p(a.p1), fa: a.fa, ta: a.ta, label: a.label || '', labelId: a.labelId || '', sides: a.sides || '', route: a.route || '', cross: a.cross || '',
                         fromAt: a.fromAt, toAt: a.toAt, ends: {from: rr(a.from), to: rr(a.to)}});
    }
}

async function run() {
    try {
        if (document.fonts && document.fonts.ready) await document.fonts.ready;
        await Promise.all([...document.images].map((im) => im.complete ? 0 : new Promise((res) => { im.onload = im.onerror = res; })));
        if (typeof window.fcBeforeExtract === 'function') await window.fcBeforeExtract();
        // let the layout settle: two frames (or 300 ms if no frame comes), so nothing is measured half-way
        await Promise.race([new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))), new Promise((r) => setTimeout(r, 300))]);
        if (typeof window.fcLayoutArrows === 'function') window.fcLayoutArrows();  // again: fonts and images are in now; makes the label elements
        const de = document.documentElement;
        const bodyBg = rgba(getComputedStyle(document.body).backgroundColor), htmlBg = rgba(getComputedStyle(de).backgroundColor);
        const pageBg = bodyBg[3] > 0 ? over(bodyBg, [255, 255, 255, 1]) : htmlBg[3] > 0 ? over(htmlBg, [255, 255, 255, 1]) : [255, 255, 255, 1];
        out.page = {w: Math.max(de.scrollWidth, document.body.scrollWidth), h: Math.max(de.scrollHeight, document.body.scrollHeight), bg: hex(pageBg),
                    title: document.title || '', font: getComputedStyle(document.body).fontFamily, legend: !!document.querySelector('[data-fc-legend]'),
                    routeGap: parseFloat(document.body.getAttribute('data-fc-gap')) || 0};
        visit(document.body, 1, pageBg, -1, '');
        out.ids = [...document.querySelectorAll('[id]')].filter((e) => !e.hasAttribute('data-fc-overlay') && e.id !== '__fc_out').map((e) => e.id);
        out.codes = Object.fromEntries([...document.querySelectorAll('[data-fc-code][id]')].map((e) => [e.getAttribute('data-fc-code'), e.id]));
        out.walks = [...document.querySelectorAll('[data-fc-walk]')].map((e) => e.innerText.replace(/\s+/g, ' ').trim());
        arrows();
        for (const f of document.fonts) out.fonts[f.family.replace(/["']/g, '')] = f.status;
    } catch (e) {
        out.error = String(e && e.stack || e);
    }
    const pre = document.createElement('pre');
    pre.id = '__fc_out';
    pre.textContent = '\u0001FCJSON' + JSON.stringify(out) + 'FCJSON\u0002';
    document.body.appendChild(pre);
}
if (document.readyState === 'complete') run();
else window.addEventListener('load', run);
})();
