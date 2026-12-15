// Anclas por prop del editor de grafo (diseño G-A §4 tarea 6): la anfitriona
// pide marcas con refs '<ruta del doc>#node/<id>' o '#edge/<id>' (estado
// opcional intact/changed/lost) y el lienzo las dibuja junto a cada glifo o
// arista reutilizando el render de markers, sin tocar sceneFor ni el
// exportador (el SVG de los fixtures sigue igual: lo cubre la batería de
// export, acá se guarda que scene/export no conocen las anclas).
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {parseGraphAnchor, parseGraphAnchors, markerForAnchor, anchorMarkers} from '../frontends/graph-editor/lib/anchors.ts';

const read = rel => readFileSync(new URL(rel, import.meta.url), 'utf8');
const editor = read('../frontends/graph-editor/components/GraphEditor.tsx');
const doc = read('../frontends/graph-editor/components/GraphEditor.doc.mjs');
const css = read('../frontends/graph-editor/components/GraphEditor.css');
const canvas = read('../frontends/mindmap/views/specs/notation/notation-view.js');
const app = read('../frontends/graph-editor/src/App.tsx');

test('parsea refs de nodo y de arista, con y sin ruta de documento', () => {
  assert.deepEqual(parseGraphAnchor('docs/spec.sldb#node/SpecNodeDoc:x'),
    {ref: 'docs/spec.sldb#node/SpecNodeDoc:x', doc: 'docs/spec.sldb', kind: 'node', id: 'SpecNodeDoc:x'});
  assert.deepEqual(parseGraphAnchor('#edge/RelationDoc:y'),
    {ref: '#edge/RelationDoc:y', doc: '', kind: 'edge', id: 'RelationDoc:y'});
  assert.deepEqual(parseGraphAnchor({ref: '#node/ModelDoc:A', status: 'lost'}),
    {ref: '#node/ModelDoc:A', doc: '', kind: 'node', id: 'ModelDoc:A', status: 'lost'});
  // El id puede traer la ruta escapada (una arista sintetizada lleva '#<n>').
  assert.equal(parseGraphAnchor('#edge/ModelDoc%3AA-%3EModelDoc%3AB%230')?.id, 'ModelDoc:A->ModelDoc:B#0');
});

test('una ref que no se entiende no se dibuja, pero no rompe la lista', () => {
  for (const bad of ['', 'sin-fragmento', '#node/', '#edge/', '#foo/x', 'doc#', null, undefined, 42, {}]) {
    assert.equal(parseGraphAnchor(bad), null, String(bad));
  }
  assert.equal(parseGraphAnchor({ref: '#node/A', status: 'roto'}), null, 'estado desconocido');
  assert.deepEqual(parseGraphAnchors(['#node/A', 'basura', {ref: '#edge/B', status: 'changed'}, '#node/A']),
    [
      {ref: '#node/A', doc: '', kind: 'node', id: 'A'},
      {ref: '#edge/B', doc: '', kind: 'edge', id: 'B', status: 'changed'},
    ], 'descarta inválidas y duplicadas, conserva orden');
  assert.deepEqual(parseGraphAnchors(), []);
  assert.deepEqual(parseGraphAnchors(null), []);
});

test('cada estado tiene su marca, con la ref como id/título del marker', () => {
  assert.deepEqual(markerForAnchor(parseGraphAnchor('#node/A')),
    {id: '#node/A', shape: 'anchor', kind: 'node', targetId: 'A', doc: '', ref: '#node/A', status: ''});
  assert.equal(markerForAnchor(parseGraphAnchor({ref: '#node/A', status: 'intact'})).shape, 'anchor');
  assert.equal(markerForAnchor(parseGraphAnchor({ref: '#node/A', status: 'changed'})).shape, 'anchor-changed');
  assert.equal(markerForAnchor(parseGraphAnchor({ref: '#node/A', status: 'lost'})).shape, 'anchor-lost');
  assert.deepEqual(anchorMarkers(['#edge/E1', {ref: 'd.sldb#node/N1', status: 'changed'}]).map(m => [m.kind, m.targetId, m.doc]),
    [['edge', 'E1', ''], ['node', 'N1', 'd.sldb']]);
});

test('GraphEditor recibe anchors por prop, los parsea y los pasa al lienzo; la demo los muestra', () => {
  assert.match(editor, /anchors\?: GraphAnchorInput\[\]/);
  assert.match(editor, /anchorMarkers\(anchors\)/);
  assert.match(editor, /anchors=\{anchorMarks\.length \? anchorMarks : undefined\}/);
  assert.match(editor, /from '\.\.\/lib\/anchors'/);
  assert.match(doc, /name: 'anchors'/);
  assert.match(doc, /#node\/<id>/);
  assert.match(app, /anchors=\{\[/);
  assert.match(app, /#node\/\$\{fixture\.nodes\[0\]\.doc\}/);
  assert.match(app, /#edge\/\$\{fixture\.links\[0\]\.doc\}/);
  assert.match(app, /status: 'lost'/);
  assert.match(app, /status: 'changed'/);
});

test('el lienzo dibuja las anclas con el render de markers: nodos en el glifo y aristas junto al rótulo', () => {
  // Nodo: la marca entra como marker más del glifo y sale por el mismo span.
  assert.match(canvas, /anchorMarksForNode\(anchors, n\.id\)/);
  assert.match(canvas, /markers: \[\.\.\.\(n\.data\.glyph\?\.markers \|\| \[\]\), \.\.\.marks\]/);
  assert.match(canvas, /'glyph-marker marker-' \+ m\.shape/);
  assert.match(canvas, /data-anchor=/);
  assert.match(canvas, /data-anchor-status=/);
  // Arista: la marca viaja en la data de la arista y se pinta junto a su rótulo.
  assert.match(canvas, /anchorMarksForEdge\(anchors, e\)/);
  assert.match(canvas, /notation-anchor-marker/);
  assert.match(canvas, /anchors=\{anchorMarks\.length \? anchorMarks : undefined\}|anchors,?\s*\}\)/);
  // Sin anclas (mindmap) el camino es el de siempre: el prop es opcional.
  assert.match(canvas, /focusRequest, anchors\}\)/);
});

test('las anclas son superficie: ni sceneFor ni el exportador las conocen', () => {
  const scene = read('../frontends/graph-editor/lib/notation/notation.mjs');
  const svg = read('../frontends/graph-editor/lib/notation/notation-svg.mjs');
  const htmlExport = read('../frontends/graph-editor/lib/notation/notation-html.mjs');
  const anchorWiring = /anchorMarkers|anchorMarks|GraphAnchor|data-anchor|anchorRef|anchorStatus/;
  assert.doesNotMatch(scene, anchorWiring, 'sceneFor no cambia');
  assert.doesNotMatch(svg, anchorWiring, 'el SVG exportado no cambia');
  assert.doesNotMatch(htmlExport, anchorWiring, 'el HTML exportado no cambia');
  assert.match(canvas, /exportSvg\(view,/);
});

test('GraphEditor.css pinta cada estado solo con tokens, acotado al componente', () => {
  assert.doesNotMatch(css, /#[0-9a-fA-F]{3,8}\b/, 'sin hex');
  assert.doesNotMatch(css, /\b(?:rgb|rgba|hsl|hsla)\s*\(/, 'sin rgb()/hsl()');
  assert.match(css, /\.graph-editor \.glyph-marker\.marker-anchor \{/);
  assert.match(css, /marker-anchor-changed/);
  assert.match(css, /var\(--color-accent\)/);
  assert.match(css, /marker-anchor-lost/);
  assert.match(css, /dashed var\(--color-border-emphasized\)/);
});
