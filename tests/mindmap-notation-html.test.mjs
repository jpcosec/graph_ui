// HTML autocontenido del modo lector (notation-html.mjs): el SVG inline, sin
// referencias externas (nada que pedirle a un servidor al abrirlo como file://).
import test from 'node:test';
import assert from 'node:assert/strict';
import {exportHtml} from '../frontends/mindmap/views/specs/notation/notation-html.mjs';

const svg = '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" viewBox="0 0 10 10"><text>a&lt;b</text></svg>';

test('el HTML lleva el SVG inline, título escapado y zoom/arrastre inline', () => {
  const page = exportHtml(svg, {title: 'a<b & "c"', spec: 'SpecDoc:x'});
  assert.ok(page.startsWith('<!doctype html>'));
  assert.ok(page.includes(svg), 'el SVG va inline, no como <img> ni enlace');
  assert.ok(page.includes('<title>a&lt;b &amp; &quot;c&quot;</title>'));
  assert.ok(page.includes('<h1>a&lt;b &amp; &quot;c&quot;</h1>'));
  assert.ok(page.includes('SpecDoc:x'));
  for (const zoom of ['wheel', 'pointerdown', 'dblclick', 'data-action="reset"']) assert.ok(page.includes(zoom), zoom);
});

test('sin fetch, importmap ni referencias externas', () => {
  const page = exportHtml(svg, {title: 'X'});
  assert.ok(!/<script[^>]+src=|<link\b|importmap|fetch\(|@import|url\(\s*['"]?https?:/i.test(page), page);
  assert.ok(!/<img\b/i.test(page));
});
