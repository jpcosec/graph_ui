// El nodo seleccionado lista sus refs y atoms ya resueltos por la vista
// (`refs` de node_view en sldb: refs del elemento + atom_refs como
// `AtomDoc:<atom>`) y cada enlace abre su documento en el workspace.
// Spec sintética: un ref a una TaskDoc y un atom, nunca documentos reales.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {buildScene, nodeDocumentLinks, documentHref, viewAsNotation} from '../frontends/mindmap/views/specs/notation/notation.mjs';

const REF = 'TaskDoc:task-sint-algo';
const ATOM = 'AtomDoc:atom-sint-clave';

const view = {
  layout: {kind: 'graph'},
  nodes: [
    {doc: 'SpecNodeDoc:sint.nodo', element: 'nodo', title: 'Nodo sintético', kind: 'core', collection: 'components',
     glyph: 'GlyphDoc:sint.box', shape: 'box', function: '', label: 'Nodo sintético', label_style: '', keyword: '',
     style: {}, compartments: [], markers: [], refs: [REF, ATOM]},
    {doc: 'SpecNodeDoc:sint.otro', element: 'otro', title: 'Otro', kind: 'core', collection: 'components',
     glyph: 'GlyphDoc:sint.box', shape: 'box', function: '', label: 'Otro', label_style: '', keyword: '',
     style: {}, compartments: [], markers: [], refs: []},
  ],
  links: [], skipped: [],
};

test('el nodo muestra su ref y su atom, distinguidos, sin duplicar', () => {
  const scene = buildScene(view);
  const glyph = scene.nodes.find(n => n.id === 'SpecNodeDoc:sint.nodo')?.glyph;
  assert.deepEqual(nodeDocumentLinks(glyph), [
    {ref: REF, kind: 'ref', label: 'task-sint-algo'},
    {ref: ATOM, kind: 'atom', label: 'atom-sint-clave'},
  ]);
  // atoms/atom_refs sueltos (payload del SpecNodeDoc) entran como AtomDoc y no duplican.
  assert.deepEqual(nodeDocumentLinks({refs: [REF], atom_refs: [ATOM], atoms: ['atom-sint-clave']}),
    nodeDocumentLinks(glyph));
  assert.deepEqual(nodeDocumentLinks({atoms: ['atom-sint-suelto']}),
    [{ref: 'AtomDoc:atom-sint-suelto', kind: 'atom', label: 'atom-sint-suelto'}]);
  assert.deepEqual(nodeDocumentLinks(view.nodes[1]), []);
  assert.deepEqual(nodeDocumentLinks(null), []);
});

test('cada enlace abre su documento en el workspace (?id= de workspace/node)', () => {
  assert.equal(documentHref(REF), '/workspace/node?id=TaskDoc%3Atask-sint-algo');
  assert.equal(documentHref(ATOM), `/workspace/node?id=${encodeURIComponent(ATOM)}`);
  assert.equal(new URLSearchParams(documentHref(ATOM).split('?')[1]).get('id'), ATOM);
});

test('una vista evaluada conserva los refs/atom_refs del payload en vez de perderlos', () => {
  const notation = viewAsNotation({
    notation: {notation: 'NotationDoc:sint', nodes: {'sldb://document/TaskDoc:task-sint-algo': {shape: 'box', glyph: 'GlyphDoc:sint.box'}},
      edges: [], legend: {glyphs: [], links: [], kinds: []}, skipped: []},
    nodes: [{id: 'sldb://document/TaskDoc:task-sint-algo', name: 'task-sint-algo', title: 'Algo', model: 'TaskDoc',
      payload: {refs: [REF], atom_refs: [ATOM]}}],
    edges: [], layout: {kind: 'graph'}, view: {title: 'Sintética'},
  }, 'ViewDoc:sint');
  assert.deepEqual(notation.nodes[0].refs, [REF, ATOM]);
  assert.deepEqual(nodeDocumentLinks(notation.nodes[0]).map(l => l.kind), ['ref', 'atom']);
});
