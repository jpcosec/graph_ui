// Carriles por partición (contrato de notación §14, `layout.by`; la actividad UML usa `data.partition`): una columna por partición, en orden
// de aparición, y el flujo bajando por filas. ELK no sirve aquí: los pasos de una partición no son
// contiguos en el flujo (Dev -> Script -> Dev), y un contenedor por partición lo apila en bloques. El
// layout y el ruteo ortogonal son propios y puros; la vista los recibe con la misma forma que el de
// ELK (nodos con padre, aristas con recorrido, rótulos colocados por placeLabels).
import {sizeGlyph, containerHeader, edgeLabelBox, placeLabels} from './notation-layout.mjs';

// TRACK: separación entre dos tramos paralelos (pistas de un canal, pasillos de un carril); a los
// zooms en que se lee el diagrama son >= 12 px en pantalla.
export const LANE_PAD = 30, ROW_GAP = 40, ITEM_GAP = 24, TRACK = 15, GUTTER = 8, NOTE_WRAP = 150, LANE_GAP = 4;

// Filas: el rango de cada paso es su camino más largo desde el inicio por las aristas hacia adelante.
// Una arista es un bucle (hacia atrás) si en un DFS desde el inicio llega a un paso todavía abierto.
export function flowRanks(nodes, edges) {
  const ids = nodes.map(n => n.id), index = new Map(ids.map((id, i) => [id, i]));
  const out = new Map(ids.map(id => [id, []]));
  for (const e of [...edges].sort((a, b) => (a.order || 0) - (b.order || 0))) if (out.has(e.source) && index.has(e.target)) out.get(e.source).push(e);
  const incoming = new Set(edges.map(e => e.target));
  const roots = [...nodes.filter(n => n.glyph?.shape === 'filled-circle'), ...nodes.filter(n => !incoming.has(n.id)), ...nodes].map(n => n.id);
  const state = new Map(), back = new Set(), discovery = [];
  for (const root of roots) {
    if (state.has(root)) continue;
    const stack = [[root, 0]];
    state.set(root, 1); discovery.push(root);
    while (stack.length) {
      const top = stack[stack.length - 1], list = out.get(top[0]);
      if (top[1] >= list.length) { state.set(top[0], 2); stack.pop(); continue; }
      const e = list[top[1]++];
      const s = state.get(e.target);
      if (s === 1) back.add(e.id);
      else if (!s) { state.set(e.target, 1); discovery.push(e.target); stack.push([e.target, 0]); }
    }
  }
  const forward = edges.filter(e => !back.has(e.id) && index.has(e.source) && index.has(e.target));
  const rank = new Map(ids.map(id => [id, 0]));
  const indeg = new Map(ids.map(id => [id, 0]));
  for (const e of forward) indeg.set(e.target, indeg.get(e.target) + 1);
  const queue = ids.filter(id => !indeg.get(id));
  while (queue.length) {
    const id = queue.shift();
    for (const e of forward.filter(f => f.source === id)) {
      rank.set(e.target, Math.max(rank.get(e.target), rank.get(id) + 1));
      indeg.set(e.target, indeg.get(e.target) - 1);
      if (!indeg.get(e.target)) queue.push(e.target);
    }
  }
  return {rank, back, discovery};
}

// Carril de un paso sin partición (inicio, fin, un merge suelto): el de su predecesor, si no el de
// su sucesor, si no el primero. Con `layout.by: parent` el carril puede venir del padre: `byParent`
// mapea la caja contenedora (`lane.doc`) al carril, para escenas que aún traen al miembro con su `parent`.
function laneOf(nodes, edges, back, byParent = new Map()) {
  const lane = new Map([...nodes.filter(n => byParent.has(n.parent)).map(n => [n.id, byParent.get(n.parent)]),
    ...nodes.filter(n => n.lane).map(n => [n.id, n.lane])]);
  const forward = edges.filter(e => !back.has(e.id));
  for (let pass = 0; pass < nodes.length && lane.size < nodes.length; pass++) {
    for (const n of nodes) {
      if (lane.has(n.id)) continue;
      const pred = forward.find(e => e.target === n.id && lane.has(e.source));
      const succ = forward.find(e => e.source === n.id && lane.has(e.target));
      if (pred) lane.set(n.id, lane.get(pred.source)); else if (succ) lane.set(n.id, lane.get(succ.target));
    }
  }
  return lane;
}

const cxOf = b => b.x + b.width / 2, cyOf = b => b.y + b.height / 2;
const VERTEX = {right: 'E', left: 'W'};

function laneIdOfAny(ctx, id) {
  return ctx.lane.get(id) ?? ctx.lane.get(ctx.scene.edges.find(e => e.note && e.target === id)?.source);
}

function swimlanePrepare(scene, {measure, wrapWidth}) {
  const lanes = scene.lanes || [];
  // La caja que da el carril (`by: parent`) es cabecera de su columna, no un paso más del flujo.
  const byParent = new Map(lanes.filter(l => l.doc).map(l => [l.doc, l.id]));
  const notes = scene.nodes.filter(n => n.glyph?.function === 'note');
  const steps = scene.nodes.filter(n => n.glyph?.function !== 'note' && !byParent.has(n.id));
  const flow = scene.edges.filter(e => !e.note);
  const noteOf = new Map(scene.edges.filter(e => e.note).map(e => [e.source, notes.find(n => n.id === e.target)]));
  const {rank, back, discovery} = flowRanks(steps, flow);
  const lane = laneOf(steps, flow, back, byParent);
  for (const n of steps) if (!lane.has(n.id)) lane.set(n.id, lanes[0].id);
  // Una nota va al lado de su paso: más angosta, para no ensanchar el carril.
  const sizes = new Map(scene.nodes.map(n => [n.id, sizeGlyph(n.glyph, {measure, wrapWidth: n.glyph?.function === 'note' ? Math.min(wrapWidth, NOTE_WRAP) : wrapWidth})]));
  const heads = new Map(lanes.map(l => [l.id, containerHeader(l.glyph, {measure, wrapWidth: wrapWidth + 60})]));
  return {scene, lanes, byParent, notes, steps, flow, noteOf, rank, back, discovery, lane, sizes, heads};
}

function swimlaneGeometry(ctx) {
  const {steps, rank, discovery, lane, noteOf, sizes, heads, lanes} = ctx;
  // Celdas (fila x carril): los pasos en orden de descubrimiento, cada nota justo a la derecha del suyo.
  const rows = Math.max(0, ...steps.map(n => rank.get(n.id))) + 1;
  const cells = new Map();
  const cell = (r, l) => { const key = `${r}|${l}`; if (!cells.has(key)) cells.set(key, []); return cells.get(key); };
  for (const id of discovery) {
    cell(rank.get(id), lane.get(id)).push(id);
    if (noteOf.get(id)) cell(rank.get(id), lane.get(id)).push(noteOf.get(id).id);
  }
  const extent = ids => ids.reduce((w, id) => w + sizes.get(id).width, 0) + ITEM_GAP * Math.max(0, ids.length - 1);
  const headH = Math.max(...[...heads.values()].map(h => h.height));
  const laneW = new Map(lanes.map(l => [l.id, Math.max(heads.get(l.id).width,
    ...Array.from({length: rows}, (_, r) => extent(cells.get(`${r}|${l.id}`) || []))) + LANE_PAD * 2]));
  const laneX = new Map();
  let x = 0;
  for (const l of lanes) { laneX.set(l.id, x); x += laneW.get(l.id) + LANE_GAP; }
  x -= LANE_GAP;
  const outsideH = id => (sizes.get(id).outside ? sizes.get(id).outside.height + 4 : 0);
  const rowH = Array.from({length: rows}, (_, r) => Math.max(0, ...[...cells.entries()].filter(([k]) => k.startsWith(`${r}|`))
    .flatMap(([, ids]) => ids.map(id => sizes.get(id).height + outsideH(id)))));
  const rowTop = [];
  let y = headH + ROW_GAP;
  for (let r = 0; r < rows; r++) { rowTop.push(y); y += rowH[r] + ROW_GAP; }
  const height = y - ROW_GAP / 2;
  // Cajas absolutas.
  const box = new Map();
  for (const [key, ids] of cells) {
    const [r, l] = [Number(key.split('|')[0]), key.slice(key.indexOf('|') + 1)];
    let cx = laneX.get(l) + (laneW.get(l) - extent(ids)) / 2;
    for (const id of ids) {
      const s = sizes.get(id);
      box.set(id, {x: cx, y: rowTop[r] + (rowH[r] - s.height - outsideH(id)) / 2, width: s.width, height: s.height});
      cx += s.width + ITEM_GAP;
    }
  }
  Object.assign(ctx, {rows, cells, extent, headH, laneW, laneX, rowH, rowTop, height, width: x, box, outsideH});
}

const isDiamond = (ctx, id) => ctx.sizes.has(id) && ctx.scene.nodes.find(n => n.id === id)?.glyph?.shape === 'diamond';
const freeV = (ctx, x0, y0, y1, skip) => !ctx.leaves.some(([id, b]) => !skip.includes(id) && x0 > b.x - 4 && x0 < b.x + b.width + 4
  && Math.max(y0, y1) > b.y - 2 && Math.min(y0, y1) < b.y + b.height + 2);
const freeH = (ctx, y0, x0, x1, skip) => !ctx.leaves.some(([id, b]) => !skip.includes(id) && y0 > b.y - 2 && y0 < b.y + b.height + 2
  && Math.max(x0, x1) > b.x - 4 && Math.min(x0, x1) < b.x + b.width + 4);

function channelY(ctx, c, x0, x1) {
  const lo = Math.min(x0, x1) - 6, hi = Math.max(x0, x1) + 6;
  const used = ctx.tracks.get(c) || []; ctx.tracks.set(c, used);
  let k = 0;
  while (used.some(t => t.k === k && t.lo < hi && lo < t.hi)) k++;
  used.push({k, lo, hi});
  const top = c === 0 ? ctx.headH : ctx.rowTop[c - 1] + ctx.rowH[c - 1];
  const span = (c === 0 ? ctx.rowTop[0] : ctx.rowTop[c]) - top;
  // Pistas alrededor del centro del canal: 0, +1, -1, +2...
  return top + span / 2 + (k % 2 ? 1 : -1) * Math.ceil(k / 2) * TRACK;
}

function gutterX(ctx, l, side) {
  const key = `${l}|${side}`, k = ctx.gutters.get(key) || 0; ctx.gutters.set(key, k + 1);
  return side === 'right' ? ctx.laneX.get(l) + ctx.laneW.get(l) - GUTTER - k * TRACK : ctx.laneX.get(l) + GUTTER + k * TRACK;
}

function takeVertex(ctx, id, v) {
  const set = ctx.usedVertex.get(id) || new Set(); ctx.usedVertex.set(id, set);
  if (set.has(v)) return false; set.add(v); return true;
}

function neighbour(ctx, id, side) {
  const b = ctx.box.get(id), l = laneIdOfAny(ctx, id);
  return ctx.leaves.some(([o, ob]) => o !== id && laneIdOfAny(ctx, o) === l && Math.abs(cyOf(ob) - cyOf(b)) < b.height / 2 + ob.height / 2
    && (side === 'right' ? ob.x >= b.x + b.width : ob.x + ob.width <= b.x));
}

// Puertos repartidos: las salidas por abajo y las entradas por arriba de una caja, ordenadas por x.
function swimlanePorts(ctx, id, list, other) {
  const b = ctx.box.get(id), sorted = [...list].sort((a, c) => cxOf(ctx.box.get(other(a))) - cxOf(ctx.box.get(other(c))));
  const point = isDiamond(ctx, id) || !['box', 'rounded-box', 'node-box', 'class-box'].includes(ctx.scene.nodes.find(n => n.id === id)?.glyph?.shape);
  return new Map(sorted.map((e, i) => [e.id, point ? cxOf(b) : b.x + b.width * (i + 1) / (sorted.length + 1)]));
}

function computeBranchSides(ctx) {
  // Vértice por el que sale cada rama de un rombo: hacia el lado de su destino, o por abajo.
  // Si el rombo además tiene un bucle y las ramas ocupan W y E, la rama más cercana al centro sale por S
  // y deja un costado libre para el bucle.
  const rawSide = e => { const d = cxOf(ctx.box.get(e.target)) - cxOf(ctx.box.get(e.source)); return Math.abs(d) < 2 ? 'S' : d < 0 ? 'W' : 'E'; };
  ctx.rawSide = rawSide;
  ctx.sideOf = new Map();
  for (const [id, list] of ctx.forwardOut) {
    if (!isDiamond(ctx, id)) continue;
    for (const e of list) ctx.sideOf.set(e.id, rawSide(e));
    const loops = ctx.flow.some(e => e.source === id && ctx.back.has(e.id)), sides = new Set(list.map(e => ctx.sideOf.get(e.id)));
    if (loops && sides.has('W') && sides.has('E') && !sides.has('S')) {
      const nearest = [...list].sort((a, b) => Math.abs(cxOf(ctx.box.get(a.target)) - cxOf(ctx.box.get(id))) - Math.abs(cxOf(ctx.box.get(b.target)) - cxOf(ctx.box.get(id))))[0];
      ctx.sideOf.set(nearest.id, 'S');
    }
  }
}

const branchSide = (ctx, e) => ctx.sideOf.get(e.id) ?? ctx.rawSide(e);
const branchSides = (ctx, id) => new Set((ctx.forwardOut.get(id) || []).map(e => branchSide(ctx, e)));

function loopSideFor(ctx, e, dl) {
  let side = dl < 0 ? 'left' : dl > 0 ? 'right' : (neighbour(ctx, e.source, 'right') ? 'left' : 'right');
  if (neighbour(ctx, e.source, side) || (isDiamond(ctx, e.source) && branchSides(ctx, e.source).has(VERTEX[side]))) side = side === 'right' ? 'left' : 'right';
  return side;
}

function loopEnterFor(ctx, e, side, tside, dl) {
  const t = ctx.box.get(e.target);
  const facing = dl === 0 || (dl < 0) === (side === 'left');
  const laneId = ctx.lane.get(e.source);
  const gx = side === 'right' ? ctx.laneX.get(laneId) + ctx.laneW.get(laneId) - GUTTER : ctx.laneX.get(laneId) + GUTTER;
  const tx = tside === 'right' ? t.x + t.width : t.x;
  const enter = facing && !neighbour(ctx, e.target, tside) && freeH(ctx, cyOf(t), gx, tx, [e.target])
    && (!isDiamond(ctx, e.target) || !branchSides(ctx, e.target).has(VERTEX[tside]));
  // A un rombo con los costados ocupados por sus ramas, un bucle que viene de más abajo entra por su
  // vértice inferior (S), desde el canal bajo su fila: así no cae en el mismo punto que el flujo.
  const below = !enter && isDiamond(ctx, e.target) && ctx.rank.get(e.source) > ctx.rank.get(e.target) && !branchSides(ctx, e.target).has('S')
    && ![...ctx.loopPlan.values()].some(v => v.below === e.target);
  return {enter, below};
}

function computeLoopPlans(ctx) {
  // Plan de cada bucle: sale por el costado que mira a su destino, sube por el pasillo de su carril y
  // entra por el costado del destino si la fila está libre; si no, por arriba, en su propia pista.
  const laneIdx = id => ctx.lanes.findIndex(l => l.id === ctx.lane.get(id));
  ctx.loopPlan = new Map();
  for (const e of ctx.flow) if (ctx.back.has(e.id)) {
    const dl = laneIdx(e.target) - laneIdx(e.source);
    const side = loopSideFor(ctx, e, dl);
    const tside = dl === 0 ? side : dl < 0 ? 'right' : 'left';
    const {enter, below} = loopEnterFor(ctx, e, side, tside, dl);
    ctx.loopPlan.set(e.id, {side, tside, enter, below: below ? e.target : null});
  }
}

function computeMergeEntries(ctx) {
  // Un rombo que recibe varias ramas hacia adelante (un merge) las recibe por vértices distintos: la de
  // más a la izquierda por W, la de más a la derecha por E y el resto por arriba.
  ctx.mergeEntry = new Map();
  for (const [id, list] of ctx.forwardIn) {
    if (!isDiamond(ctx, id) || list.length < 2) continue;
    const t = ctx.box.get(id), sorted = [...list].sort((a, b) => cxOf(ctx.box.get(a.source)) - cxOf(ctx.box.get(b.source)));
    const busy = new Set([...ctx.loopPlan.entries()].filter(([k, v]) => v.enter && ctx.flow.find(f => f.id === k)?.target === id).map(([, v]) => VERTEX[v.tside]));
    const first = sorted[0], last = sorted[sorted.length - 1];
    if (cxOf(ctx.box.get(first.source)) < t.x && !busy.has('W') && !branchSides(ctx, id).has('W')) ctx.mergeEntry.set(first.id, 'W');
    if (cxOf(ctx.box.get(last.source)) > t.x + t.width && !busy.has('E') && !branchSides(ctx, id).has('E')) ctx.mergeEntry.set(last.id, 'E');
  }
}

function computeTopPorts(ctx) {
  // Las entradas por arriba: cada flecha, su punto.
  const topIn = new Map();
  for (const e of ctx.flow) if (!ctx.loopPlan.get(e.id)?.enter && !ctx.loopPlan.get(e.id)?.below && !ctx.mergeEntry.has(e.id)) topIn.set(e.target, [...(topIn.get(e.target) || []), e]);
  ctx.outPort = new Map(); ctx.inPort = new Map();
  for (const [id, list] of topIn) for (const [k, v] of swimlanePorts(ctx, id, list, e => e.source)) ctx.inPort.set(k, v);
}

function swimlaneRouteContext(ctx) {
  ctx.leaves = [...ctx.box.entries()];
  ctx.tracks = new Map();
  ctx.gutters = new Map();
  ctx.usedVertex = new Map();
  ctx.forwardOut = new Map(); ctx.forwardIn = new Map();
  for (const e of ctx.flow) if (!ctx.back.has(e.id)) {
    ctx.forwardOut.set(e.source, [...(ctx.forwardOut.get(e.source) || []), e]);
    ctx.forwardIn.set(e.target, [...(ctx.forwardIn.get(e.target) || []), e]);
  }
  computeBranchSides(ctx);
  computeLoopPlans(ctx);
  computeMergeEntries(ctx);
  computeTopPorts(ctx);
  ctx.routes = new Map();
}

const simplifyPoints = pts => pts.filter((p, i) => i === 0 || Math.abs(p.x - pts[i - 1].x) > 0.1 || Math.abs(p.y - pts[i - 1].y) > 0.1)
  .filter((p, i, a) => i === 0 || i === a.length - 1 || !((Math.abs(a[i - 1].x - p.x) < 0.1 && Math.abs(p.x - a[i + 1].x) < 0.1)
    || (Math.abs(a[i - 1].y - p.y) < 0.1 && Math.abs(p.y - a[i + 1].y) < 0.1)));

// Baja desde (x0, y0) de la fila r1 a la entrada (ex, top) de la fila r2, por canales y un pasillo libre.
function descend(ctx, x0, y0, r1, ex, t, r2, skip) {
  const top = ctx.box.get(t).y;
  if (r2 === r1 + 1) { const yc = channelY(ctx, r2, x0, ex); return [{x: x0, y: y0}, {x: x0, y: yc}, {x: ex, y: yc}, {x: ex, y: top}]; }
  const y1 = ctx.rowTop[r1 + 1], y2 = ctx.rowTop[r2 - 1] + ctx.rowH[r2 - 1];
  const candidates = [ex, x0, ...[...ctx.laneX.keys()].flatMap(l => [ctx.laneX.get(l) + GUTTER + 2 * TRACK, ctx.laneX.get(l) + ctx.laneW.get(l) - GUTTER - 2 * TRACK])]
    .sort((a, b) => Math.abs(a - ex) - Math.abs(b - ex));
  const cx = candidates.find(c => freeV(ctx, c, y1, y2, skip)) ?? ex;
  if (cx === x0) { const yc = channelY(ctx, r2, x0, ex); return [{x: x0, y: y0}, {x: x0, y: yc}, {x: ex, y: yc}, {x: ex, y: top}]; }
  const ya = channelY(ctx, r1 + 1, x0, cx);
  if (cx === ex) return [{x: x0, y: y0}, {x: x0, y: ya}, {x: ex, y: ya}, {x: ex, y: top}];
  const yb = channelY(ctx, r2, cx, ex);
  return [{x: x0, y: y0}, {x: x0, y: ya}, {x: cx, y: ya}, {x: cx, y: yb}, {x: ex, y: yb}, {x: ex, y: top}];
}

function routeMergeForward(ctx, e, s, t, skip) {
  // Al merge, por su vértice lateral: baja por la vertical de su salida y entra de costado.
  if (!ctx.mergeEntry.has(e.id) || isDiamond(ctx, e.source)) return false;
  const px = ctx.outPort.get(e.id) ?? cxOf(s), vy = cyOf(t), vx = ctx.mergeEntry.get(e.id) === 'W' ? t.x : t.x + t.width;
  if (!freeV(ctx, px, s.y + s.height, vy, skip) || !freeH(ctx, vy, px, vx, skip)) return false;
  ctx.routes.set(e.id, [{x: px, y: s.y + s.height}, {x: px, y: vy}, {x: vx, y: vy}]);
  return true;
}

function routeDiamondForward(ctx, e, s, t, r1, r2, skip, ex) {
  if (!isDiamond(ctx, e.source)) return false;
  const side = branchSide(ctx, e);
  if (side !== 'S' && r2 === r1 + 1 && takeVertex(ctx, e.source, side)) {
    const vx = side === 'W' ? s.x : s.x + s.width, vy = cyOf(s);
    const beyond = side === 'W' ? ex < vx - 8 : ex > vx + 8;
    if (beyond && freeH(ctx, vy, vx, ex, skip) && freeV(ctx, ex, vy, t.y, skip)) { ctx.routes.set(e.id, [{x: vx, y: vy}, {x: ex, y: vy}, {x: ex, y: t.y}]); return true; }
    const gx = side === 'W' ? vx - 14 : vx + 14;
    ctx.routes.set(e.id, [{x: vx, y: vy}, ...descend(ctx, gx, vy, r1, ex, e.target, r2, skip)]);
    return true;
  }
  if (!takeVertex(ctx, e.source, 'S')) takeVertex(ctx, e.source, side === 'W' ? 'E' : 'W');
  ctx.routes.set(e.id, descend(ctx, cxOf(s), s.y + s.height, r1, ex, e.target, r2, skip));
  return true;
}

function routeForward(ctx, e, s, t, r1, r2, skip) {
  const ex = ctx.inPort.get(e.id) ?? cxOf(t);
  if (routeMergeForward(ctx, e, s, t, skip)) return;
  if (routeDiamondForward(ctx, e, s, t, r1, r2, skip, ex)) return;
  ctx.routes.set(e.id, descend(ctx, ctx.outPort.get(e.id) ?? cxOf(s), s.y + s.height, r1, ex, e.target, r2, skip));
}

function routeLoop(ctx, e, s, t, r2) {
  // Bucle: sale por un costado al pasillo de su carril, sube y entra por el costado (o por arriba).
  const {side, tside, enter, below} = ctx.loopPlan.get(e.id);
  if (isDiamond(ctx, e.source)) takeVertex(ctx, e.source, VERTEX[side]);
  const sx = side === 'right' ? s.x + s.width : s.x, sy = cyOf(s);
  const gx = gutterX(ctx, ctx.lane.get(e.source), side);
  if (enter) {
    if (isDiamond(ctx, e.target)) takeVertex(ctx, e.target, VERTEX[tside]);
    const tx = tside === 'right' ? t.x + t.width : t.x;
    ctx.routes.set(e.id, [{x: sx, y: sy}, {x: gx, y: sy}, {x: gx, y: cyOf(t)}, {x: tx, y: cyOf(t)}]);
  } else if (below) {
    takeVertex(ctx, e.target, 'S');
    const yc = channelY(ctx, r2 + 1, gx, cxOf(t));
    ctx.routes.set(e.id, [{x: sx, y: sy}, {x: gx, y: sy}, {x: gx, y: yc}, {x: cxOf(t), y: yc}, {x: cxOf(t), y: t.y + t.height}]);
  } else {
    const ex = ctx.inPort.get(e.id) ?? cxOf(t), yc = channelY(ctx, r2, gx, ex);
    ctx.routes.set(e.id, [{x: sx, y: sy}, {x: gx, y: sy}, {x: gx, y: yc}, {x: ex, y: yc}, {x: ex, y: t.y}]);
  }
}

function routeAllMain(ctx) {
  // Primero las ramas de los rombos (eligen vértice), después el resto, en el orden del spec.
  const ordered = [...ctx.flow].sort((a, b) => isDiamond(ctx, b.source) - isDiamond(ctx, a.source) || (a.order || 0) - (b.order || 0));
  for (const [id, list] of ctx.forwardOut) if (!isDiamond(ctx, id)) for (const [k, v] of swimlanePorts(ctx, id, list, e => e.target)) ctx.outPort.set(k, v);
  for (const e of ordered) {
    const s = ctx.box.get(e.source), t = ctx.box.get(e.target);
    if (!s || !t) continue;
    const r1 = ctx.rank.get(e.source), r2 = ctx.rank.get(e.target), skip = [e.source, e.target];
    if (!ctx.back.has(e.id)) routeForward(ctx, e, s, t, r1, r2, skip);
    else routeLoop(ctx, e, s, t, r2);
  }
  for (const e of ctx.scene.edges.filter(f => f.note)) {
    const s = ctx.box.get(e.source), t = ctx.box.get(e.target);
    if (s && t) ctx.routes.set(e.id, [{x: s.x + s.width, y: cyOf(s)}, {x: t.x, y: cyOf(s)}]);
  }
}

function swimlaneOutput(ctx) {
  // ---- salida con la forma del layout de ELK ----
  const {scene, lanes, laneX, laneW, height, width, sizes, heads, headH, box} = ctx;
  const nodes = lanes.map(l => ({id: l.id, parent: null, depth: 0, x: laneX.get(l.id), y: 0, width: laneW.get(l.id), height,
    container: true, glyph: l.glyph, lines: heads.get(l.id).lines, header: {...heads.get(l.id), x: 0, y: 0, width: laneW.get(l.id), height: headH}, outside: null}));
  for (const n of scene.nodes) {
    const b = box.get(n.id); if (!b) continue;
    const s = sizes.get(n.id), parent = n.lane || null, dx = parent ? laneX.get(parent) : 0;
    const outside = s.outside ? {x: (b.width - s.outside.width) / 2, y: b.height + 4, width: s.outside.width, height: s.outside.height, lines: s.outside.lines} : null;
    nodes.push({id: n.id, parent, depth: parent ? 1 : 0, x: b.x - dx, y: b.y, width: b.width, height: b.height, container: false,
      glyph: n.glyph, lines: s.lines || [], header: null, outside});
  }
  const edges = scene.edges.filter(e => ctx.routes.has(e.id)).map(e => ({...e, points: simplifyPoints(ctx.routes.get(e.id)),
    labelSize: e.label ? edgeLabelBox(e.label, {measure: ctx.measure}) : null, labelBox: null}));
  const layout = {nodes, edges, width, height, swimlanes: true};
  placeLabels(layout);
  return layout;
}

export function swimlaneLayout(scene, {measure, wrapWidth = 170} = {}) {
  const ctx = swimlanePrepare(scene, {measure, wrapWidth});
  ctx.measure = measure;
  swimlaneGeometry(ctx);
  swimlaneRouteContext(ctx);
  routeAllMain(ctx);
  return swimlaneOutput(ctx);
}
