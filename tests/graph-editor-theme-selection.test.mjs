// Tema Astryx y selección/foco hacia afuera del editor de grafo (diseño
// G-A §4 tarea 4): GraphEditor.css mapea tokens sin literales de color, el
// componente no tiene colorMode ni skins propios (claro/oscuro salen de
// <Theme> de la anfitriona), el lienzo interno avisa el clic en un glifo por
// onSelectionChange y centra el nodo de un focusRequest. Los tests actuales
// del repo son node:test sin DOM: la derivación selección/foco que usa el
// canvas montado se prueba acá como lógica pura, alimentada con el mismo
// estado de nodos que React Flow le da al lienzo.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {selectionFromFlowNodes, focusCenterFor, focusRequestKey} from '../frontends/graph-editor/lib/notation/notation-selection.mjs';

const read = rel => readFileSync(new URL(rel, import.meta.url), 'utf8');
const css = read('../frontends/graph-editor/components/GraphEditor.css');
const editor = read('../frontends/graph-editor/components/GraphEditor.tsx');
const canvas = read('../frontends/mindmap/views/specs/notation/notation-view.js');

test('GraphEditor.css no tiene literales de color y mapea tokens de Astryx', () => {
  assert.doesNotMatch(css, /#[0-9a-fA-F]{3,8}\b/, 'sin hex');
  assert.doesNotMatch(css, /\b(?:rgb|rgba|hsl|hsla)\s*\(/, 'sin rgb()/hsl()');
  assert.doesNotMatch(css, /\b(?:white|black|red|blue|green|gray|grey|transparent)\b/, 'sin colores con nombre');
  // Acotado al componente y con el mapa de tokens de la prueba Astryx.
  assert.match(css, /\.graph-editor\s*\{/);
  assert.match(css, /--xy-node-background-color:\s*var\(--color-background-card\)/);
  assert.match(css, /--xy-controls-button-border-color-props:\s*var\(--color-border\)/);
  assert.match(css, /--surface-panel:\s*var\(--color-background-card\)/);
  assert.match(css, /--accent:\s*var\(--color-accent\)/);
});

test('GraphEditor no tiene colorMode ni skins propios y reenvía selección/foco al lienzo', () => {
  assert.doesNotMatch(editor, /colorMode/);
  assert.doesNotMatch(editor, /\btheme\?\s*:/, 'sin prop theme propia: el tema es <Theme> de la anfitriona');
  assert.doesNotMatch(editor, /data-skin/);
  assert.match(editor, /onSelectionChange=\{onSelectionChange\}/);
  assert.match(editor, /focusRequest=\{focusRequest\}/);
  assert.match(editor, /<NotationCanvas/);
  assert.match(editor, /GraphEditor\.css/);
});

test('el canvas interno avisa la selección, centra el nodo pedido y solo pasa colorMode con skin (mindmap)', () => {
  assert.match(canvas, /onSelectionChange/);
  assert.match(canvas, /selectionFromFlowNodes\(flowNodes, state\.view\?\.nodes\)/);
  assert.match(canvas, /onSelectionChange\?\.\(sel\)/);
  assert.match(canvas, /focusCenterFor\(flowNodes, focusRequest\)/);
  assert.match(canvas, /setCenter\(target\.x, target\.y/);
  // mindmap pasa skin y conserva su colorMode; sin skin (GraphEditor) no se pasa.
  assert.match(canvas, /colorMode=\$\{skin \|\| undefined\}/);
  assert.match(read('../frontends/mindmap/shell/shell.js'), /skin=\$\{skin\}/);
});

const viewNodes = [
  {doc: 'ModelDoc:A', refs: ['SpecDoc:x', 'SpecDoc:x']},
  {doc: 'ModelDoc:B', refs: [], atoms: ['a1']},
];
const flowNodes = (selectedId) => [
  {id: 'ModelDoc:A', selected: selectedId === 'ModelDoc:A', position: {x: 0, y: 0}, parentId: undefined, style: {width: 100, height: 40}},
  {id: 'ModelDoc:B', selected: selectedId === 'ModelDoc:B', position: {x: 10, y: 20}, parentId: 'ModelDoc:A', style: {width: 50, height: 20}},
];

test('clic en un glifo: el canvas montado deriva la selección anunciada (y null al limpiar)', () => {
  assert.deepEqual(selectionFromFlowNodes(flowNodes('ModelDoc:A'), viewNodes),
    {nodeId: 'ModelDoc:A', doc: 'ModelDoc:A', refs: ['SpecDoc:x']});
  assert.deepEqual(selectionFromFlowNodes(flowNodes('ModelDoc:B'), viewNodes),
    {nodeId: 'ModelDoc:B', doc: 'ModelDoc:B', refs: ['AtomDoc:a1']});
  assert.equal(selectionFromFlowNodes(flowNodes(null), viewNodes), null);
  assert.equal(selectionFromFlowNodes([], viewNodes), null);
});

test('focusRequest centra el nodo pedido, sumando el padre; null si aún no está en el lienzo', () => {
  // Hijo en (10,20) dentro del padre, 50x20: centro absoluto (35, 30).
  assert.deepEqual(focusCenterFor(flowNodes(null), {nodeId: 'ModelDoc:B'}),
    {nodeId: 'ModelDoc:B', x: 35, y: 30});
  assert.deepEqual(focusCenterFor(flowNodes(null), {nodeId: 'ModelDoc:A', nonce: 2}),
    {nodeId: 'ModelDoc:A', x: 50, y: 20});
  assert.equal(focusCenterFor(flowNodes(null), {nodeId: 'ModelDoc:ZZ'}), null);
  assert.equal(focusCenterFor(flowNodes(null), null), null);
  assert.equal(focusCenterFor([], {nodeId: 'ModelDoc:A'}), null);
  // El nonce distingue pedidos repetidos al mismo nodo; sin él, la clave es el nodo.
  assert.notEqual(focusRequestKey({nodeId: 'ModelDoc:A', nonce: 1}), focusRequestKey({nodeId: 'ModelDoc:A', nonce: 2}));
  assert.equal(focusRequestKey({nodeId: 'ModelDoc:A'}), focusRequestKey({nodeId: 'ModelDoc:A'}));
  assert.equal(focusRequestKey(null), null);
});
