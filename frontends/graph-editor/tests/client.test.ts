// @vitest-environment node
import {describe, expect, it, vi} from 'vitest';
declare const process: {env: Record<string, string | undefined>};
import {createSldbGraphClient} from '../lib/sldb-client';
import {withApiDoc} from './api-doc';
import type {EvaluatedView, GraphEditorClient} from '../lib/client';

const documents = [{id: 'spec1', model_name: 'SpecDoc', path: 'docs/spec1.md', payload: {title: 'Spec 1'}}];
const notationView = {spec: 'SpecDoc:spec1', title: 'Spec 1', nodes: [{doc: 'SpecNodeDoc:spec1.n1'}], links: [], legend: {glyphs: [], links: [], kinds: []}};
const evaluated: EvaluatedView = {
  view: {title: 'Main'},
  nodes: [{id: 'st/AtomDoc/a1', model: 'AtomDoc', name: 'a1', title: 'A1', payload: {}}],
  edges: [],
  layout: {},
  spec: {id: 'main', title: 'Main', type: 'component', version: '1', metadata: {description: ''}, data: {nodes: {}, edges: []}},
  gaps: [],
};

/** El cliente del editor es el de surface-core contra un fetch falso que registra las rutas. */
describe('createSldbGraphClient (@sldb/surface-core)', () => {
  it('documents/notationView/evaluateView salen de /graph, /notations/view y /views/projection/evaluate', async () => {
    const seen: string[] = [];
    const fetchImpl = vi.fn(async (input: string) => {
      seen.push(String(input));
      const body = String(input).startsWith('http://sldb/graph')
        ? {documents}
        : String(input).includes('/notations/view')
          ? notationView
          : evaluated;
      return new Response(JSON.stringify(body), {status: 200, headers: {'Content-Type': 'application/json'}});
    });
    const client: GraphEditorClient = createSldbGraphClient('http://sldb', withApiDoc(fetchImpl) as typeof fetch);

    await expect(client.documents()).resolves.toEqual(documents);
    await expect(client.notationView('SpecDoc:spec1')).resolves.toMatchObject({spec: 'SpecDoc:spec1'});
    await expect(client.evaluateView('ViewDoc:main')).resolves.toEqual(evaluated);
    // surface-core quita el prefijo SpecDoc: en notationView.
    expect(seen).toEqual([
      'http://sldb/graph',
      'http://sldb/notations/view?spec=spec1',
      'http://sldb/views/projection/evaluate?view=ViewDoc%3Amain',
    ]);
  });

  it.runIf(Boolean(process.env.SLDB_GRAPH_EDITOR_URL))(
    'contra un sldb serve real (fixture): catálogo, vista de notación y vista evaluada',
    async () => {
      const base = process.env.SLDB_GRAPH_EDITOR_URL as string;
      const spec = process.env.SLDB_GRAPH_EDITOR_SPEC ?? 'SpecDoc:spec1';
      const view = process.env.SLDB_GRAPH_EDITOR_VIEW ?? 'ViewDoc:main';
      const client = createSldbGraphClient(base);

      const docs = await client.documents();
      expect(docs.some((d) => d.model_name === 'SpecDoc')).toBe(true);

      const resolved = await client.notationView(spec);
      expect(Array.isArray(resolved.nodes)).toBe(true);

      const evaluatedView = await client.evaluateView(view);
      expect(Array.isArray(evaluatedView.nodes)).toBe(true);
      expect(Array.isArray(evaluatedView.edges)).toBe(true);
    },
  );
});
