// La vista Specs abre la spec que nombra la dirección: /specs/notation?spec=<id>
// (y cambiar la selección actualiza esa dirección). Store sintético: dos specs
// inventadas, nunca specs de mepu.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {specCatalog, specFromRoute, resolveSpecId, urlWithSpec, isNotationRoute} from '../frontends/mindmap/views/specs/notation/notation.mjs';

const docs = [
  {id: 'sint.alfa', model_name: 'SpecDoc', payload: {title: 'Alfa', diagram_type: 'class', notation: 'NotationDoc:uml'}},
  {id: 'sint.beta', model_name: 'SpecDoc', payload: {title: 'Beta', diagram_type: 'statechart', notation: 'NotationDoc:state'}},
];
const ids = specCatalog(docs).flatMap(g => g.specs.map(s => s.id));
assert.deepEqual(ids.sort(), ['sint.alfa', 'sint.beta']);

test('dos direcciones con dos specs distintas abren cada una la suya', () => {
  for (const id of ['sint.alfa', 'sint.beta']) {
    const fromRoute = specFromRoute('/specs/notation', `?spec=${id}`);
    assert.equal(resolveSpecId(ids, [fromRoute]), id, fromRoute);
  }
});

test('la dirección manda sobre la spec guardada y sobre la inicial de embed', () => {
  assert.equal(resolveSpecId(ids, [specFromRoute('/specs/notation', '?spec=sint.beta'), 'sint.alfa', 'sint.alfa']), 'sint.beta');
});

test('fuera de la ruta de la vista (panel embebido) manda initialSpec y luego lo guardado', () => {
  assert.equal(specFromRoute('/pagina-anfitriona', '?spec=sint.beta'), null);
  assert.equal(resolveSpecId(ids, [specFromRoute('/pagina-anfitriona', '?spec=sint.beta'), 'sint.beta', 'sint.alfa']), 'sint.beta');
  assert.equal(resolveSpecId(ids, [specFromRoute('/specs/notation', ''), null, 'sint.alfa']), 'sint.alfa');
});

test('una spec nombrada que no existe cae a la siguiente válida y luego a la primera', () => {
  assert.equal(resolveSpecId(ids, [specFromRoute('/specs/notation', '?spec=sint.inexistente'), 'sint.beta']), 'sint.beta');
  assert.equal(resolveSpecId(ids, ['sint.inexistente']), 'sint.alfa');
  assert.equal(resolveSpecId(ids, []), 'sint.alfa');
  assert.equal(resolveSpecId([], ['sint.alfa']), null);
});

test('cambiar la selección actualiza la dirección (y esa dirección reabre la spec)', () => {
  const path = urlWithSpec('http://kb.test/specs/notation?spec=sint.alfa&otra=1#frag', 'sint.beta');
  assert.equal(path, '/specs/notation?spec=sint.beta&otra=1#frag');
  assert.equal(specFromRoute('/specs/notation', path.split('#')[0].split('?')[1].replace(/^/, '?')), 'sint.beta');
  assert.equal(isNotationRoute('/specs/notation'), true);
  assert.equal(isNotationRoute('/documents/map'), false);
  assert.equal(isNotationRoute('/pagina-anfitriona'), false);
});
