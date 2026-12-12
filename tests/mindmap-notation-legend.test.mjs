// Leyenda de Specs legible (nota 20261209-170254): cada kind se muestra con
// el label de su style.kinds y un glifo que usan todos los nodos no aparece.
// Spec sintética: nunca specs de MEPU.
import test from 'node:test';
import assert from 'node:assert/strict';
import {visibleLegend} from '../frontends/mindmap/views/specs/notation/notation.mjs';

const COMMON = 'GlyphDoc:synthetic.box';
const legend = {
  glyphs: [
    {glyph: COMMON, title: 'Caja genérica', shape: 'box', style: {}},
    {glyph: 'GlyphDoc:synthetic.database', title: 'Base de datos', shape: 'cylinder', style: {fill: '#e8f4e8'}},
  ],
  links: [{link: 'LinkDoc:synthetic.calls', title: 'Llama', relation: 'calls', color: null}],
  kinds: [
    {kind: 'backend', label: 'Servidor', fill: '#e8f4e8'},
    {kind: 'frontend', label: 'Interfaz de usuario', fill: '#eef6ff'},
    {kind: 'queue', fill: '#fff1c2'},
  ],
};

test('visibleLegend usa el label de cada kind y omite el glifo común a todos los nodos', () => {
  const nodes = [
    {doc: 'api', glyph: COMMON, kind: 'backend'},
    {doc: 'web', glyph: COMMON, kind: 'frontend'},
    {doc: 'jobs', glyph: COMMON, kind: 'queue'},
  ];
  const shown = visibleLegend(legend, nodes);
  assert.deepEqual(shown.kinds.map(k => k.title), ['Servidor', 'Interfaz de usuario', 'queue']);
  assert.deepEqual(shown.kinds.map(k => k.kind), ['backend', 'frontend', 'queue']);
  assert.deepEqual(shown.glyphs.map(g => g.glyph), ['GlyphDoc:synthetic.database']);
  assert.deepEqual(shown.links, legend.links);
});

test('visibleLegend conserva el glifo común si algún nodo usa otro (distingue)', () => {
  const nodes = [{doc: 'api', glyph: COMMON}, {doc: 'db', glyph: 'GlyphDoc:synthetic.database'}];
  assert.deepEqual(visibleLegend(legend, nodes).glyphs.map(g => g.glyph), [COMMON, 'GlyphDoc:synthetic.database']);
});

test('visibleLegend sin nodos no filtra glifos: no hay evidencia de que sean comunes', () => {
  assert.equal(visibleLegend(legend, []).glyphs.length, 2);
  assert.equal(visibleLegend(legend, null).glyphs.length, 2);
  assert.deepEqual(visibleLegend(null, []), {glyphs: [], links: [], kinds: []});
});
