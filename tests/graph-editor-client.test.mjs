// Costura de cliente del editor de grafo (diseño G-A §4 tarea 2): un cliente
// falso carga el catálogo y una vista real de fixture, y el adaptador local
// habla las rutas /api/* que hoy usa mindmap. Sin navegador ni React: el
// lienzo (NotationCanvas) consume exactamente esta forma.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createLocalGraphClient} from '../frontends/graph-editor/lib/client.ts';
import {specCatalog, sceneFor, viewAsNotation} from '../frontends/mindmap/views/specs/notation/notation.mjs';

const fixture = JSON.parse(readFileSync(new URL('./fixtures/notation-view-class.json', import.meta.url)));
const catalogDocuments = [
  {id: fixture.spec, model_name: 'SpecDoc', payload: {title: fixture.title, diagram_type: fixture.diagram_type}},
  {id: 'v1', model_name: 'ViewDoc', payload: {name: 'herencia', title: 'Herencia', notation: 'NotationDoc:uml-class'}},
  {id: 'otro', model_name: 'AtomDoc', payload: {}},
];

const evaluatedFixture = {
  view: {title: 'Herencia mínima'},
  layout: {kind: 'graph'},
  nodes: [{id: 'sldb://document/ModelDoc:A', name: 'A', title: 'A', model: 'ModelDoc', payload: {}}],
  edges: [],
  notation: {
    notation: 'NotationDoc:uml-class',
    nodes: {'sldb://document/ModelDoc:A': {glyph: 'GlyphDoc:uml-class.class', shape: 'class-box', function: 'class', label: 'A'}},
    edges: [],
  },
};

function fakeClient() {
  return {
    documents: async () => catalogDocuments,
    notationView: async (spec) => {
      assert.equal(spec, fixture.spec);
      return fixture;
    },
    evaluateView: async (ref) => {
      assert.equal(ref, 'ViewDoc:herencia');
      return evaluatedFixture;
    },
  };
}

test('cliente falso: el catálogo sale de documents() y la vista de notationView(spec)', async () => {
  const client = fakeClient();
  const catalog = specCatalog(await client.documents());
  const ids = catalog.flatMap(group => group.specs.map(spec => spec.id));
  assert.ok(ids.includes(fixture.spec), ids.join(','));
  assert.ok(ids.includes('ViewDoc:herencia'), 'el ViewDoc con notación entra al catálogo');
  assert.ok(!ids.includes('otro'), 'los demás modelos no son specs');

  const view = await client.notationView(fixture.spec);
  assert.deepEqual(view, fixture);
  const scene = sceneFor(view);
  assert.equal(scene.kind, 'graph');
  assert.ok(scene.nodes.length > 0);
});

test('cliente falso: evaluateView(ref) crudo se adapta a la vista con viewAsNotation', async () => {
  const client = fakeClient();
  const view = viewAsNotation(await client.evaluateView('ViewDoc:herencia'), 'ViewDoc:herencia');
  assert.equal(view.spec, 'ViewDoc:herencia');
  assert.deepEqual(view.nodes.map(node => node.doc), ['ModelDoc:A']);
});

test('adaptador local sobre request(): /api/graph, /api/notation/view y /api/views/evaluate', async () => {
  const seen = [];
  const request = async (path) => {
    seen.push(path);
    if (path === '/api/graph') return {documents: catalogDocuments};
    if (path.startsWith('/api/notation/view?')) return fixture;
    if (path.startsWith('/api/views/evaluate?')) return evaluatedFixture;
    throw new Error(`ruta inesperada: ${path}`);
  };
  const client = createLocalGraphClient(request);
  assert.deepEqual(await client.documents(), catalogDocuments);
  assert.deepEqual(await client.notationView(fixture.spec), fixture);
  assert.deepEqual(await client.evaluateView('ViewDoc:herencia'), evaluatedFixture);
  assert.deepEqual(seen, [
    '/api/graph',
    `/api/notation/view?spec=${encodeURIComponent(fixture.spec)}`,
    `/api/views/evaluate?view=${encodeURIComponent('ViewDoc:herencia')}`,
  ]);
});

test('adaptador local sobre baseUrl+fetch: une la base y conserva el error del servidor', async () => {
  const urls = [];
  const client = createLocalGraphClient('http://host/base/', async (url) => {
    urls.push(url);
    return {ok: true, status: 200, json: async () => ({documents: catalogDocuments})};
  });
  assert.deepEqual(await client.documents(), catalogDocuments);
  assert.deepEqual(urls, ['http://host/base/api/graph']);

  const failing = createLocalGraphClient('http://host', async () => ({
    ok: false, status: 500, json: async () => ({error: 'boom'}),
  }));
  await assert.rejects(() => failing.notationView(fixture.spec), error => {
    assert.equal(error.message, 'boom');
    assert.deepEqual(error.body, {error: 'boom'});
    return true;
  });
});
