// Anillos concéntricos por ejes (contrato de notación: `layout: {kind: graph, style: rings,
// ring_field: <campo>, ring_order: [...]}`): cada grupo de `ring_order` es un círculo y el
// orden declarado va de adentro hacia afuera; una lista es un sector de ese círculo, así que
// sus nodos ocupan solo su arco (el centro partido 0a/0b son dos mitades del mismo anillo).
// Los nodos se reparten en ángulos iguales dentro de su arco —el radio alcanza para que
// ningún vecino se toque— y las bandas no se pisan: el radio de cada anillo deja fuera la
// banda del anterior. Las dependencias se dibujan como aristas curvas hacia adentro
// (polilínea que se curva hacia el centro, como en el diagrama de piezas de sldb).
// Lógica pura, con la misma forma de salida que el layout de ELK (nodos con posición, aristas
// con recorrido y `rings` con centro, radios, sectores y rótulos).
import {sizeGlyph, edgeLabelBox, placeLabels, simplifyPoints} from './notation-layout.mjs';

export const RING_GAP = 36, RING_PAD = 34, RING_ITEM_GAP = 18;

const centerOf = b => ({x: b.x + b.width / 2, y: b.y + b.height / 2});

// Radio que un anillo necesita para que sus nodos no se pisen entre sí ni con la banda de adentro.
// Con sectores, cada sector reparte sus nodos en su arco: el paso angular manda el radio.
function ringRadius(members, sizes, innerRadius, innerHeight, sectorCount) {
  if (!members.length) return innerRadius;
  const maxW = Math.max(...members.map(n => sizes.get(n.id).width));
  const maxH = Math.max(...members.map(n => sizes.get(n.id).height));
  const bySector = new Map();
  for (const n of members) bySector.set(n.sector || 0, [...(bySector.get(n.sector || 0) || []), n]);
  let around = 0;
  for (const sectorNodes of bySector.values()) {
    if (sectorNodes.length < 2) continue;
    const step = (2 * Math.PI / sectorCount) / sectorNodes.length;
    around = Math.max(around, (maxW + RING_ITEM_GAP) / (2 * Math.sin(step / 2)));
  }
  const band = innerRadius + (innerHeight + maxH) / 2 + RING_GAP;
  return Math.max(around, band);
}

export function ringsLayout(scene, {measure, wrapWidth = 170} = {}) {
  const sizes = new Map(scene.nodes.map(n => [n.id, sizeGlyph(n.glyph, {measure, wrapWidth})]));
  // Grupos de anillo (12b): la escena ya trae `ringIndex`/`sector` por nodo; sin escena de
  // `notation.mjs`, el valor del anillo es su propio grupo, como antes.
  const groups = (scene.rings?.groups?.length ? scene.rings.groups : null)
    || (scene.rings?.order || []).map((value, ring) => ({ring, values: [value], sectors: [{value, sector: 0, ring}]}));
  const ringOf = n => (n.ringIndex != null ? groups[n.ringIndex] : groups.find(g => g.values.includes(n.ring ?? null)))
    || {ring: groups.length, values: [n.ring ?? null], sectors: [{value: n.ring ?? null, sector: 0, ring: groups.length}]};
  const byRing = new Map();
  for (const n of scene.nodes) {
    const group = ringOf(n);
    if (!byRing.has(group)) byRing.set(group, []);
    byRing.get(group).push(n);
    if (n.ringIndex == null) { n.ringIndex = group.ring; n.sector = group.sectors.findIndex(s => s.value === (n.ring ?? null)) || 0; }
  }
  const present = groups.filter(g => byRing.has(g));
  // Radios de adentro hacia afuera; un anillo de un solo nodo va al centro solo si es el primero.
  const radius = new Map();
  let prevRadius = 0, prevHeight = 0;
  present.forEach((group, i) => {
    const members = byRing.get(group);
    const sectors = Math.max(1, ...members.map(n => group.sectors.length || 1));
    const r = i === 0 && members.length === 1 ? 0 : ringRadius(members, sizes, prevRadius, prevHeight, sectors);
    radius.set(group, r);
    prevRadius = r;
    prevHeight = Math.max(...members.map(n => sizes.get(n.id).height));
  });
  // Centros relativos al centro del diagrama; al final se trasladan para que nada salga del lienzo.
  // Cada sector ocupa su arco del círculo completo, girado como el anillo entero.
  const cx = 0, cy = 0;
  const box = new Map();
  present.forEach((group, i) => {
    const members = byRing.get(group), r = radius.get(group), sectorCount = Math.max(1, group.sectors.length);
    const start = -Math.PI / 2 + i * 0.37;
    const bySector = new Map();
    for (const n of members) bySector.set(n.sector || 0, [...(bySector.get(n.sector || 0) || []), n]);
    for (const [sector, sectorNodes] of bySector) {
      sectorNodes.forEach((n, j) => {
        const s = sizes.get(n.id);
        if (r === 0) { box.set(n.id, {x: cx - s.width / 2, y: cy - s.height / 2, width: s.width, height: s.height}); return; }
        const arc = 2 * Math.PI / sectorCount;
        const angle = start + sector * arc + (j + 0.5) * (arc / sectorNodes.length);
        box.set(n.id, {x: cx + r * Math.cos(angle) - s.width / 2, y: cy + r * Math.sin(angle) - s.height / 2, width: s.width, height: s.height});
      });
    }
  });
  const minX = Math.min(0, ...[...box.values()].map(b => b.x)), maxX = Math.max(0, ...[...box.values()].map(b => b.x + b.width));
  const minY = Math.min(0, ...[...box.values()].map(b => b.y)), maxY = Math.max(0, ...[...box.values()].map(b => b.y + b.height));
  const shiftX = RING_PAD - minX, shiftY = RING_PAD - minY;
  for (const b of box.values()) { b.x += shiftX; b.y += shiftY; }
  const nodes = scene.nodes.map(n => {
    const b = box.get(n.id), s = sizes.get(n.id);
    const outside = s.outside ? {x: (b.width - s.outside.width) / 2, y: b.height + 4, width: s.outside.width, height: s.outside.height, lines: s.outside.lines} : null;
    return {id: n.id, parent: null, depth: 0, x: b.x, y: b.y, width: b.width, height: b.height,
      container: false, glyph: n.glyph, lines: s.lines || [], header: null, outside, ring: n.ring ?? null,
      ringIndex: n.ringIndex ?? null, sector: n.sector ?? 0};
  });
  const edges = scene.edges.filter(e => box.has(e.source) && box.has(e.target)).map(e => {
    const s = centerOf(box.get(e.source)), t = centerOf(box.get(e.target));
    // Punto medio acercado al centro: la arista se curva hacia adentro como en el dibujo de referencia.
    const mid = {x: (s.x + t.x) / 2 + (cx + shiftX - (s.x + t.x) / 2) * 0.14, y: (s.y + t.y) / 2 + (cy + shiftY - (s.y + t.y) / 2) * 0.14};
    const points = Math.hypot(t.x - s.x, t.y - s.y) < 1 ? [s, t] : [s, mid, t];
    return {...e, points: simplifyPoints(points), labelSize: e.label ? edgeLabelBox(e.label, {measure}) : null, labelBox: null};
  });
  const rings = present.map((group, i) => {
    const sectorCount = Math.max(1, group.sectors.length), start = -Math.PI / 2 + i * 0.37;
    return {value: group.values.join('/'), values: group.values, ring: group.ring,
      label: group.values.map(v => (v == null ? '' : String(v))).join(' / '), radius: radius.get(group),
      sectors: group.sectors.map(s => ({...s, startAngle: start + s.sector * (2 * Math.PI / sectorCount),
        endAngle: start + (s.sector + 1) * (2 * Math.PI / sectorCount),
        midAngle: start + (s.sector + 0.5) * (2 * Math.PI / sectorCount)})),
      x: cx + shiftX, y: cy + shiftY};
  });
  const layout = {nodes, edges, width: maxX - minX + RING_PAD * 2, height: maxY - minY + RING_PAD * 2, rings, center: {x: cx + shiftX, y: cy + shiftY}};
  placeLabels(layout);
  return layout;
}
