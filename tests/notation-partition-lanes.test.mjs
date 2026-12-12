// Carriles por partición como capacidad genérica: una notación que no es la de actividad declara
// layout {kind: 'partition-lanes', by: <campo>} y se dibuja con una columna por valor del campo.
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync, readdirSync} from 'node:fs';
import {buildScene} from '../frontends/mindmap/views/specs/notation/notation.mjs';
import {usesSwimlanes, absoluteBoxes, layoutIssues} from '../frontends/mindmap/views/specs/notation/notation-layout.mjs';
import {swimlaneLayout} from '../frontends/mindmap/views/specs/notation/notation-swimlanes.mjs';

const measure = (text, size) => (text || '').length * size * 0.5;
const view = JSON.parse(readFileSync(new URL('./fixtures/notation-partition-lanes/view-components.json', import.meta.url)));

test('tres particiones por `by: layer` dan tres carriles titulados con el valor del campo', () => {
  const scene = buildScene(view);
  assert.deepEqual(scene.lanes.map(l => l.name), ['Presentación', 'Lógica', 'Datos']);
  assert.ok(scene.lanes.every(l => l.glyph.lines?.length || l.glyph.label || l.name));
  assert.equal(scene.nodes.find(n => n.id === 'C.svc').lane, scene.lanes[1].id);
  assert.ok(!scene.notices.some(n => n.includes('todavía no está soportado')));
  assert.ok(usesSwimlanes(scene));
});

test('cada nodo queda dentro de la columna de su partición, columnas lado a lado', () => {
  const layout = swimlaneLayout(buildScene(view), {measure, wrapWidth: 170});
  const abs = absoluteBoxes(layout);
  const lanes = buildScene(view).lanes.map(l => abs.get(l.id));
  lanes.slice(1).forEach((l, i) => assert.ok(lanes[i].x + lanes[i].width <= l.x));
  for (const [id, i] of [['C.web', 0], ['C.api', 1], ['C.svc', 1], ['C.db', 2]]) {
    const b = abs.get(id), l = lanes[i];
    assert.ok(b.x >= l.x && b.x + b.width <= l.x + l.width, id);
  }
});

test('otro campo en `by` reparte distinto; sin `by` el campo es `partition` (actividad)', () => {
  const other = buildScene({...view, layout: {kind: 'partition-lanes', by: 'team'},
    nodes: view.nodes.map((n, i) => ({...n, data: {team: i < 1 ? 'A' : 'B'}}))});
  assert.deepEqual(other.lanes.map(l => l.name), ['A', 'B']);
  const legacy = buildScene({...view, layout: {kind: 'graph'}, nodes: view.nodes.map(n => ({...n, data: {partition: n.data.layer}}))});
  assert.deepEqual(legacy.lanes.map(l => l.name), ['Presentación', 'Lógica', 'Datos']);
});

test('`by: parent`: una columna por caja boundary que contiene (contains), con un ciclo entre carriles', () => {
  const node = (doc, label, shape = 'rounded-box') => ({doc, label, shape, data: {}});
  const contains = (source, target) => ({doc: `R.${source}-contains-${target}`, source, target, relation: 'contains', draw: 'nest', line: 'solid', order: 0});
  const calls = (source, target, order) => ({doc: `R.${source}-${target}`, source, target, relation: 'calls', draw: 'line', line: 'solid', target_end: 'open-arrow', order});
  const byParent = {
    spec: 'SpecDoc:CompZones', notation: 'component', diagram_type: 'component',
    layout: {kind: 'partition-lanes', by: 'parent', direction: 'TB'},
    nodes: [
      node('Z.lugar1', 'Lugar Uno', 'boundary-box'), node('C.a', 'A'), node('C.a2', 'A2'),
      node('Z.lugar2', 'Lugar Dos', 'boundary-box'), node('C.b', 'B'), node('C.b2', 'B2'),
    ],
    links: [
      contains('Z.lugar1', 'C.a'), contains('Z.lugar1', 'C.a2'), contains('Z.lugar2', 'C.b'), contains('Z.lugar2', 'C.b2'),
      // Ciclo entre zonas: A -> B -> A2 -> B2 -> A.
      calls('C.a', 'C.b', 1), calls('C.b', 'C.a2', 2), calls('C.a2', 'C.b2', 3), calls('C.b2', 'C.a', 4),
    ],
  };
  const scene = buildScene(byParent);
  assert.deepEqual(scene.lanes.map(l => l.name), ['Lugar Uno', 'Lugar Dos']);
  assert.ok(usesSwimlanes(scene), scene.notices.join('; '));
  // La caja es la cabecera del carril, no un paso: no queda como nodo de la escena ni como contenedor.
  for (const zoned of ['Z.lugar1', 'Z.lugar2']) assert.equal(scene.nodes.find(n => n.id === zoned), undefined, zoned);
  for (const [id, i] of [['C.a', 0], ['C.a2', 0], ['C.b', 1], ['C.b2', 1]]) {
    const n = scene.nodes.find(x => x.id === id);
    assert.equal(n.lane, scene.lanes[i].id, id);
    assert.equal(n.parent, null, id);
    assert.equal(n.container, false, id);
  }
  const layout = swimlaneLayout(scene, {measure, wrapWidth: 170});
  const abs = absoluteBoxes(layout);
  const columns = scene.lanes.map(l => abs.get(l.id));
  assert.ok(columns[0].x + columns[0].width <= columns[1].x, 'una columna por boundary, lado a lado');
  for (const [id, i] of [['C.a', 0], ['C.a2', 0], ['C.b', 1], ['C.b2', 1]]) {
    const b = abs.get(id), l = columns[i];
    assert.ok(b && b.x >= l.x && b.x + b.width <= l.x + l.width, id);
  }
  // Todas las llamadas del ciclo se rutean, incluida la vuelta (un bucle en el ruteo propio).
  for (const [source, target] of [['C.a', 'C.b'], ['C.b', 'C.a2'], ['C.a2', 'C.b2'], ['C.b2', 'C.a']]) {
    const e = layout.edges.find(x => x.source === source && x.target === target);
    assert.ok(e?.points?.length >= 2, `${source}->${target}`);
  }
  assert.equal(layoutIssues(layout).total, 0, JSON.stringify(layoutIssues(layout)));
});

test('`by: parent` sin contains no inventa carriles: la escena queda para el grafo', () => {
  const scene = buildScene({...view, layout: {kind: 'partition-lanes', by: 'parent', direction: 'TB'}});
  assert.deepEqual(scene.lanes, []);
  assert.ok(!usesSwimlanes(scene));
  assert.equal(scene.nodes.length, view.nodes.length);
});

test('la carpeta notation/ no ramifica por nombre de notación ni por tipo de diagrama de carriles', () => {
  const dir = new URL('../frontends/mindmap/views/specs/notation/', import.meta.url);
  for (const f of readdirSync(dir).filter(f => /\.(mjs|js)$/.test(f))) {
    const src = readFileSync(new URL(f, dir), 'utf8');
    assert.ok(!/(notation|diagramType|diagram_type)\s*(===|!==|==)\s*'activity'/.test(src), f);
    assert.ok(!/'activity'\s*(===|!==)\s*(view|scene)/.test(src), f);
  }
});
