// route.mjs - obstacle-avoiding orthogonal edge routing (libavoid, the router of Inkscape/Dunnart, as WebAssembly).
// kit/fc.py pipes JSON in and reads JSON out:
//   in : {obstacles:[{id,x,y,w,h,blocked}], edges:[{id,from,to,fromSide,toSide,fromPt,toPt}], opts:{buffer,nudge}}
//        from/to = obstacle ids; fromSide/toSide = 'r','l','t','b' or '' (router picks the best side);
//        fromPt/toPt = [x,y] for an end that is a free point instead of a shape.
//   out: {routes:{edgeId:[[x,y],...]}, failed:[edgeId]}
// Edges that share an end are spread along that side (nudging), parallel runs are kept apart, crossings are penalised.
import { AvoidLib } from 'libavoid-js';

const input = JSON.parse(await new Promise((res) => { let s = ''; process.stdin.on('data', (d) => (s += d)); process.stdin.on('end', () => res(s)); }));
await AvoidLib.load();
const Avoid = AvoidLib.getInstance();
const P = Avoid.RoutingParameter, O = Avoid.RoutingOption, D = Avoid.ConnDirFlag;
const opts = Object.assign({buffer: 14, nudge: 12, bend: 50, cross: 400, shared: 0}, input.opts || {});
const router = new Avoid.Router(Avoid.RouterFlag.OrthogonalRouting);
router.setRoutingParameter(P.shapeBufferDistance, opts.buffer);
router.setRoutingParameter(P.idealNudgingDistance, opts.nudge);
router.setRoutingParameter(P.segmentPenalty, opts.bend);
router.setRoutingParameter(P.crossingPenalty, opts.cross);
router.setRoutingParameter(P.fixedSharedPathPenalty, opts.shared);
router.setRoutingOption(O.nudgeOrthogonalSegmentsConnectedToShapes, true);
router.setRoutingOption(O.nudgeOrthogonalTouchingColinearSegments, false);
router.setRoutingOption(O.performUnifyingNudgingPreprocessingStep, true);
router.setRoutingOption(O.nudgeSharedPathsWithCommonEndPoint, true);

const SIDE = {r: [1, 0.5, D.ConnDirRight, 2], l: [0, 0.5, D.ConnDirLeft, 3], t: [0.5, 0, D.ConnDirUp, 4], b: [0.5, 1, D.ConnDirDown, 5]};
const shapes = new Map(), rects = new Map();
for (const o of input.obstacles) {
    const s = router.addShape({x: o.x, y: o.y, width: Math.max(o.w, 2), height: Math.max(o.h, 2)});
    const blocked = (o.blocked || '').length < 4 ? (o.blocked || '') : '';   // sides with another box right against them get no pin
    for (const k of 'rltb') {
        if (blocked.includes(k)) continue;
        const [x, y, dir] = SIDE[k];
        s.addPin({classId: 1, x, y, directions: dir}).setExclusive(false);   // any side: several edges may share a pin, nudging then spreads them
    }
    shapes.set(o.id, s);
    rects.set(o.id, o);
}
const conns = [], failed = [];
for (const e of input.edges) {
    const end = (id, side, at, pt) => {
        if (pt) return {x: pt[0], y: pt[1]};
        if (!shapes.has(id)) return null;
        if (!side || !SIDE[side]) return {shape: shapes.get(id), pin: 1};
        const o = rects.get(id), f = at ?? 0.5;       // a given side: a point on that side that may only leave outwards
        const [x, y] = side === 'r' ? [o.x + o.w, o.y + o.h * f] : side === 'l' ? [o.x, o.y + o.h * f] : side === 't' ? [o.x + o.w * f, o.y] : [o.x + o.w * f, o.y + o.h];
        return {x, y, directions: SIDE[side][2]};
    };
    const a = end(e.from, e.fromSide, e.fromAt, e.fromPt), b = end(e.to, e.toSide, e.toAt, e.toPt);
    if (!a || !b) { failed.push(e.id); continue; }
    conns.push([e.id, router.addConnector(a, b)]);
}
router.processTransaction();
const routes = {};
for (const [id, c] of conns) {
    const pts = c.displayRoute().map((p) => [Math.round(p.x * 100) / 100, Math.round(p.y * 100) / 100]);
    // drop repeated and collinear points
    const out = [];
    for (const p of pts) {
        if (out.length && Math.abs(out[out.length - 1][0] - p[0]) < 0.01 && Math.abs(out[out.length - 1][1] - p[1]) < 0.01) continue;
        if (out.length >= 2) {
            const a = out[out.length - 2], b = out[out.length - 1];
            if ((Math.abs(a[0] - b[0]) < 0.01 && Math.abs(b[0] - p[0]) < 0.01) || (Math.abs(a[1] - b[1]) < 0.01 && Math.abs(b[1] - p[1]) < 0.01)) out.pop();
        }
        out.push(p);
    }
    if (out.length < 2) failed.push(id); else routes[id] = out;
}
router.delete();
process.stdout.write(JSON.stringify({routes, failed}));
