// Anillos concéntricos por ejes (layout declarado por la notación: `style: rings` +
// `ring_field` + `ring_order`): la escena lee el anillo de cada nodo del campo declarado y
// `ringsLayout` lo pone sobre su círculo, de adentro hacia afuera según el orden declarado.
// Lógica pura, sin ELK.
import test from 'node:test';
import assert from 'node:assert/strict';
import {buildScene} from '../frontends/mindmap/views/specs/notation/notation.mjs';
import {usesRings, bestLayout, absoluteBoxes} from '../frontends/mindmap/views/specs/notation/notation-layout.mjs';
import {ringsLayout} from '../frontends/mindmap/views/specs/notation/notation-rings.mjs';
import {exportSvg} from '../frontends/mindmap/views/specs/notation/notation-svg.mjs';

const measure = (text, size) => (text || '').length * size * 0.5;
const node = (id, anillo, extra = {}) => ({doc: `SpecNodeDoc:piezas.${id}`, label: id, shape: extra.shape || 'box',
  ...(extra.strokeStyle ? {stroke_style: extra.strokeStyle, style: {stroke_style: extra.strokeStyle}} : {}),
  data: {extensions: {anillo, clase: extra.clase || 'estructura', quien: extra.quien || 'núcleo', estado: extra.estado || 'decidido'}}});
const dep = (from, to) => ({doc: `Rel:${from}-${to}`, source: `SpecNodeDoc:piezas.${from}`, target: `SpecNodeDoc:piezas.${to}`,
  relation: 'depends_on', draw: 'line', line: 'solid', target_end: 'open-arrow', label: 'depends on'});
const view = {spec: 'SpecDoc:piezas.anillos', diagram_type: 'rings',
  layout: {kind: 'graph', style: 'rings', ring_field: 'extensions.anillo', ring_order: [['0a', '0b'], '1', '2', '3']},
  nodes: [
    node('arbol', '0a', {shape: 'circle'}), node('leer', '0a'),
    node('nodo', '0b', {shape: 'circle'}), node('relacion', '0b', {shape: 'circle'}),
    node('anclaje', '1', {shape: 'diamond', clase: 'mecanismo'}),
    node('store', '2', {shape: 'circle', strokeStyle: 'dashed', estado: 'lectura'}),
    node('modelo', '3', {shape: 'circle', quien: 'base', strokeStyle: 'open', estado: 'abierto'}),
  ],
  links: [dep('leer', 'arbol'), dep('relacion', 'nodo'), dep('anclaje', 'nodo'), dep('modelo', 'anclaje')]};

test('§rings: la escena lee el anillo del campo declarado, en el orden declarado', () => {
  const scene = buildScene(view);
  assert.ok(usesRings(scene));
  assert.equal(scene.rings.field, 'extensions.anillo');
  assert.deepEqual(scene.rings.order, ['0a', '0b', '1', '2', '3']);
  assert.deepEqual(scene.rings.groups.map(g => g.values), [['0a', '0b'], ['1'], ['2'], ['3']]);
  assert.equal(scene.nodes.find(n => n.id.endsWith('.anclaje')).ring, '1');
  assert.equal(scene.nodes.find(n => n.id.endsWith('.leer')).ring, '0a');
  // 0a y 0b son sectores (0 y 1) del mismo anillo (0), no dos anillos
  const sectorOf = id => { const n = scene.nodes.find(n => n.id.endsWith('.' + id)); return [n.ringIndex, n.sector]; };
  assert.deepEqual(sectorOf('leer'), [0, 0]);
  assert.deepEqual(sectorOf('nodo'), [0, 1]);
  assert.deepEqual(sectorOf('anclaje'), [1, 0]);
  assert.deepEqual(scene.notices, []);
});

test('§rings: sin style rings no hay anillos, y un valor no declarado sigue tras los declarados', () => {
  const layered = buildScene({...view, layout: {kind: 'graph', style: 'layered'}});
  assert.equal(layered.rings, null);
  assert.ok(!usesRings(layered));

  const extra = buildScene({...view, nodes: [...view.nodes, node('cara', 'caras', {quien: 'puerta'})]});
  assert.deepEqual(extra.rings.order, ['0a', '0b', '1', '2', '3', 'caras']);
});

test('ringsLayout: cada nodo sobre el círculo de su anillo, sin pisarse, con sus dependencias', () => {
  const scene = buildScene(view);
  const layout = ringsLayout(scene, {measure, wrapWidth: 170});
  assert.deepEqual(layout.rings.map(r => r.values), [['0a', '0b'], ['1'], ['2'], ['3']]);
  assert.deepEqual(layout.rings[0].sectors.map(s => [s.value, s.sector]), [['0a', 0], ['0b', 1]]);
  assert.ok(layout.rings[0].sectors[1].startAngle > layout.rings[0].sectors[0].endAngle - 1e-9);
  const radii = layout.rings.map(r => r.radius);
  assert.ok(radii.every((r, i) => i === 0 || r > radii[i - 1]), `radios crecientes: ${radii}`);
  const {x: cx, y: cy} = layout.center;
  for (const n of layout.nodes) {
    const ring = layout.rings[n.ringIndex];
    const d = Math.hypot(n.x + n.width / 2 - cx, n.y + n.height / 2 - cy);
    assert.ok(Math.abs(d - ring.radius) < 0.51, `${n.id}: centro a ${d} del anillo ${ring.values} (r=${ring.radius})`);
    // cada nodo cae en el arco de su sector
    const sector = ring.sectors[n.sector];
    let angle = Math.atan2(n.y + n.height / 2 - cy, n.x + n.width / 2 - cx);
    while (angle < sector.startAngle) angle += 2 * Math.PI;
    while (angle >= sector.startAngle + 2 * Math.PI) angle -= 2 * Math.PI;
    assert.ok(angle >= sector.startAngle - 1e-9 && angle < sector.endAngle + 1e-9,
      `${n.id}: ángulo ${angle} fuera del sector ${sector.value} [${sector.startAngle}, ${sector.endAngle})`);
  }
  // ningún par de cajas se pisa
  const boxes = layout.nodes.map(n => absoluteBoxes(layout).get(n.id));
  for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
    const a = boxes[i], b = boxes[j];
    assert.ok(a.x + a.width <= b.x || b.x + b.width <= a.x || a.y + a.height <= b.y || b.y + b.height <= a.y,
      `${layout.nodes[i].id} pisa a ${layout.nodes[j].id}`);
  }
  assert.equal(layout.edges.length, 4);
  assert.ok(layout.edges.every(e => e.points.length >= 2));
  // Todo dentro del lienzo: ninguna caja se sale por un costado.
  for (const n of layout.nodes) {
    assert.ok(n.x >= 0 && n.y >= 0 && n.x + n.width <= layout.width && n.y + n.height <= layout.height, n.id);
  }
});

test('bestLayout: con rings declarados usa el layout radial sin ELK', async () => {
  const scene = buildScene(view);
  const layout = await bestLayout(null, scene, {measure, canvas: {width: 1200, height: 900}});
  assert.equal(layout.engine, 'rings');
  assert.ok(layout.rings.length === 4);
  assert.ok(layout.zoom > 0);
});

test('exportSvg: el contorno abierto/punteado y los sectores del centro se dibujan', async () => {
  const svg = await exportSvg(view);
  assert.ok(svg.includes('data-ring="0a"') && svg.includes('data-sector="0"'));
  assert.ok(svg.includes('data-ring="0b"') && svg.includes('data-sector="1"'));
  assert.ok(svg.includes('data-stroke-style="open"'));
  assert.ok(svg.includes('data-stroke-style="dashed"') && svg.includes('stroke-dasharray="6 4"'));
});
