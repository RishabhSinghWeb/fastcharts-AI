// fc.js - page runtime for charts authored in HTML (include it at the end of <body>).
//
// <fc-arrow from="idA" to="idB" label="causes" sides="r-l" bend="1" from-at="0.5" to-at="0.5" heads="end" dash="1" class="...">
//   Routes one cubic bezier between two elements, draws it in an SVG overlay (so the page looks right in a browser)
//   and records it in window.fcArrows for the compiler (kit/fc.py), which writes a real fastchart arrow attached to both boxes.
//   cross="ok" marks an edge that is meant to run across the others (a skip, a feedback loop): the lint counts its crossings apart.
//   sides: r-l, l-r, b-t, t-b, r-r, l-l, t-t, b-b, r-t ... (side of the source - side of the target); default = chosen from the geometry.
//   Style it with CSS: color = line colour, --fc-width = line width (default 2), font-size/color of the label via fc-arrow::part is not
//   needed: labels are real elements with class "fc-label" (style .fc-label in your CSS).
(() => {
'use strict';
const N = {r: [1, 0], l: [-1, 0], t: [0, -1], b: [0, 1]};
const rectOf = (el) => { const r = el.getBoundingClientRect(); return {x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height}; };
const anchor = (r, side, at) => side === 'r' ? [r.x + r.w, r.y + r.h * at] : side === 'l' ? [r.x, r.y + r.h * at]
    : side === 't' ? [r.x + r.w * at, r.y] : [r.x + r.w * at, r.y + r.h];
const uv = (side, at) => side === 'r' ? [1, at] : side === 'l' ? [0, at] : side === 't' ? [at, 0] : [at, 1];

function autoSides(a, b) {
    const gx = Math.max(b.x - (a.x + a.w), a.x - (b.x + b.w)), gy = Math.max(b.y - (a.y + a.h), a.y - (b.y + b.h));
    const right = b.x + b.w / 2 >= a.x + a.w / 2, down = b.y + b.h / 2 >= a.y + a.h / 2;
    if (gx > 0 && gx >= gy) return right ? 'r-l' : 'l-r';
    if (gy > 0) return down ? 'b-t' : 't-b';
    return Math.abs(b.x + b.w / 2 - a.x - a.w / 2) > Math.abs(b.y + b.h / 2 - a.y - a.h / 2) ? (right ? 'r-l' : 'l-r') : (down ? 'b-t' : 't-b');
}

function route(a, b, sides, bend, fromAt, toAt) {
    const [s0, s1] = (sides || autoSides(a, b)).split('-');
    const p0 = anchor(a, s0, fromAt), p1 = anchor(b, s1, toAt), n0 = N[s0], n1 = N[s1];
    const dx = p1[0] - p0[0], dy = p1[1] - p0[1], dist = Math.hypot(dx, dy);
    const along0 = dx * n0[0] + dy * n0[1], along1 = -(dx * n1[0] + dy * n1[1]);
    const k0 = (along0 > 0 ? Math.max(along0 * 0.5, 24) : Math.max(60, dist * 0.35)) * bend;
    const k1 = (along1 > 0 ? Math.max(along1 * 0.5, 24) : Math.max(60, dist * 0.35)) * bend;
    return {p0, p1, c0: [p0[0] + n0[0] * k0, p0[1] + n0[1] * k0], c1: [p1[0] + n1[0] * k1, p1[1] + n1[1] * k1], fa: uv(s0, fromAt), ta: uv(s1, toAt)};
}

const bez = (r, t) => {
    const u = 1 - t, a = u * u * u, b = 3 * u * u * t, c = 3 * u * t * t, d = t * t * t;
    return [a * r.p0[0] + b * r.c0[0] + c * r.c1[0] + d * r.p1[0], a * r.p0[1] + b * r.c0[1] + c * r.c1[1] + d * r.p1[1]];
};

window.fcLayoutArrows = function () {
    document.querySelectorAll('[data-fc-overlay]').forEach((e) => e.remove());
    const NS = 'http://www.w3.org/2000/svg';
    const de = document.documentElement;
    const W = Math.max(de.scrollWidth, document.body.scrollWidth), H = Math.max(de.scrollHeight, document.body.scrollHeight);
    const svg = document.createElementNS(NS, 'svg');
    svg.setAttribute('data-fc-overlay', '1');
    svg.setAttribute('width', W);
    svg.setAttribute('height', H);
    svg.style.cssText = 'position:absolute;left:0;top:0;pointer-events:none;overflow:visible;z-index:9999';
    const list = [];
    for (const el of document.querySelectorAll('fc-arrow')) {
        const g = (k, d = '') => el.getAttribute(k) ?? d;
        const A = document.getElementById(g('from').replace(/^#/, '')), B = document.getElementById(g('to').replace(/^#/, ''));
        if (!A || !B) { list.push({bad: `fc-arrow from="${g('from')}" to="${g('to')}": ${!A ? 'no element with id ' + g('from') : 'no element with id ' + g('to')}`}); continue; }
        const cs = getComputedStyle(el);
        const width = parseFloat(g('width')) || parseFloat(cs.getPropertyValue('--fc-width')) || 2;
        const color = g('color') || cs.color;
        const heads = g('heads', 'end'), dash = parseInt(g('dash', '0'), 10) || 0;
        const r = route(rectOf(A), rectOf(B), g('sides'), parseFloat(g('bend', '1')) || 1, parseFloat(g('from-at', '0.5')), parseFloat(g('to-at', '0.5')));
        const rec = {from: A.id, to: B.id, color, width, heads, dash, ...r, label: null, labelId: '', sides: g('sides'), route: g('route'), cross: g('cross'),
                     fromAt: el.hasAttribute('from-at') ? parseFloat(g('from-at')) : null, toAt: el.hasAttribute('to-at') ? parseFloat(g('to-at')) : null};
        // preview: the curve and plain triangular heads (fastchart draws its own heads: 6 + 3 * width long)
        const path = document.createElementNS(NS, 'path');
        path.setAttribute('d', `M${r.p0} C${r.c0} ${r.c1} ${r.p1}`);
        path.setAttribute('fill', 'none');
        path.setAttribute('stroke', color);
        path.setAttribute('stroke-width', width);
        if (dash) path.setAttribute('stroke-dasharray', dash === 2 ? `${width} ${width * 2}` : `${width * 4} ${width * 3}`);
        svg.appendChild(path);
        const head = (tip, from) => {
            const L = 6 + 3 * width, a = Math.atan2(tip[1] - from[1], tip[0] - from[0]), w = L * 0.45;
            const bx = tip[0] - L * Math.cos(a), by = tip[1] - L * Math.sin(a);
            const tri = document.createElementNS(NS, 'path');
            tri.setAttribute('d', `M${tip} L${bx - w * Math.sin(a)},${by + w * Math.cos(a)} L${bx + w * Math.sin(a)},${by - w * Math.cos(a)} Z`);
            tri.setAttribute('fill', color);
            svg.appendChild(tri);
        };
        if (heads === 'end' || heads === 'both') head(r.p1, bez(r, 0.92));
        if (heads === 'start' || heads === 'both') head(r.p0, bez(r, 0.08));
        const text = g('label');
        if (text) {  // a real element beside the curve's midpoint, so CSS styles it and the compiler sees it like any other text
            const lab = document.createElement('div');
            lab.className = 'fc-label ' + (el.className || '');
            lab.setAttribute('data-fc-overlay', '1');
            lab.id = rec.labelId = 'fc-lab-' + list.length;
            lab.textContent = text;
            lab.style.position = 'absolute';
            lab.style.left = lab.style.top = '0';     // measured at the origin, so shrink-to-fit never squeezes it against the page edge
            lab.style.width = 'max-content';
            document.body.appendChild(lab);
            const t = parseFloat(g('label-at', '0.5')), m = bez(r, t), q = bez(r, Math.min(1, t + 0.02)), q0 = bez(r, Math.max(0, t - 0.02));
            const tx = q[0] - q0[0], ty = q[1] - q0[1], tl = Math.hypot(tx, ty) || 1;
            let nx = -ty / tl, ny = tx / tl;      // normal; prefer "above" for flat lines and "right" for steep ones
            if (Math.abs(ny) >= Math.abs(nx) ? ny > 0 : nx < 0) nx = -nx, ny = -ny;
            const lw = lab.offsetWidth, lh = lab.offsetHeight;
            const off = Math.abs(nx) * (lw / 2) + Math.abs(ny) * (lh / 2) + width / 2 + 4;
            const side = g('label-side') === 'flip' ? -1 : 1;
            lab.style.left = (m[0] + nx * off * side - lw / 2) + 'px';
            lab.style.top = (m[1] + ny * off * side - lh / 2) + 'px';
            rec.label = text;
        }
        list.push(rec);
    }
    document.body.appendChild(svg);
    window.fcArrows = list;
    return list;
};

const start = () => (document.fonts && document.fonts.ready ? document.fonts.ready : Promise.resolve()).then(() => window.fcLayoutArrows());
if (document.readyState === 'complete') start();
else window.addEventListener('load', start);
})();
