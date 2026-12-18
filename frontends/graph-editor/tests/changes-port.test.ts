// @vitest-environment node
import {createActor, waitFor} from 'xstate';
import {describe, expect, it, vi} from 'vitest';
declare const process: {env: Record<string, string | undefined>};
import {createHttpClient, createSldbChangesPort} from '../lib/sldb-client';
import {saveFlow} from '../lib/saveFlow';
import type {ChangesPort} from '../lib/saveFlow';
import {withApiDoc} from './api-doc';

type Body = Record<string, unknown>;

/**
 * Servidor falso con la forma exacta de `POST /changes/*` de `sldb serve`:
 * veredicto `{status, reason, version}` más `plan`/`batch`. `version` es la
 * huella del store: `apply` con `expected_store_hash` vieja → 409 conflict.
 */
function fakeServe() {
  const seen: {url: string; body: Body}[] = [];
  const store = {version: 'v1', appliedBatch: null as string | null};
  const json = (body: unknown, status = 200) =>
    new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});
  const fetchImpl = vi.fn(async (input: string, init?: RequestInit) => {
    const url = String(input);
    const body = JSON.parse(String(init?.body ?? '{}')) as Body;
    seen.push({url, body});
    if (url.endsWith('/changes/propose')) {
      const changes = body.changes as Body[];
      if (changes.some((c) => !c.payload || Object.keys(c.payload as object).length === 0)) {
        return json(
          {ok: false, status: 'rejected', reason: 'payload vacío: falta title', version: store.version, plan: changes, batch: 'plan-bad', rejections: [{message: 'falta title'}]},
          422,
        );
      }
      return json({ok: true, status: 'accepted', reason: 'planned; nothing written', version: store.version, plan: changes, batch: `plan-${store.version}`, rejections: []});
    }
    if (url.endsWith('/changes/apply')) {
      if (body.expected_store_hash !== undefined && body.expected_store_hash !== store.version) {
        return json({ok: false, status: 'conflict', reason: 'el store cambió desde la propuesta', version: store.version}, 409);
      }
      store.version = `v${Number(store.version.slice(1)) + 1}`;
      store.appliedBatch = `applied-${store.version}`;
      return json({ok: true, status: 'accepted', reason: 'applied', version: store.version, batch: store.appliedBatch, applied: ['doc1']});
    }
    if (url.endsWith('/changes/undo')) {
      if (body.batch !== store.appliedBatch) {
        return json({ok: false, status: 'rejected', reason: 'batch no es el último aplicado', version: store.version, remaining: 1}, 422);
      }
      store.appliedBatch = null;
      return json({ok: true, status: 'accepted', reason: 'undone', version: store.version, undone: [body.batch as string], remaining: 0});
    }
    throw new Error(`ruta inesperada: ${url}`);
  });
  return {fetchImpl: withApiDoc(fetchImpl) as typeof fetch, seen, store};
}

const start = (port: ChangesPort) => {
  const actor = createActor(saveFlow, {input: {changesPort: port}});
  actor.start();
  return actor;
};

const change = {action: 'update', model: 'SpecDoc', name: 'spec1', payload: {title: 'Nuevo'}};

describe('createSldbChangesPort (@sldb/surface-core)', () => {
  it('aceptado: la máquina propone, aplica con la versión de la propuesta y deshace con el batch aplicado', async () => {
    const {fetchImpl, seen} = fakeServe();
    const port = createSldbChangesPort('http://sldb', fetchImpl);
    const actor = start(port);

    // Un cambio suelto (no lista): el puerto lo envuelve como lo espera serve.
    actor.send({type: 'CHANGE', changes: change});
    actor.send({type: 'PROPOSE'});
    await waitFor(actor, (s) => s.value === 'propuesto');
    expect(actor.getSnapshot().context.proposalId).toBe('plan-v1');
    expect(actor.getSnapshot().context.version).toBe('v1');

    actor.send({type: 'APPLY'});
    await waitFor(actor, (s) => s.value === 'aplicado');
    expect(actor.getSnapshot().context.version).toBe('v2');

    actor.send({type: 'UNDO'});
    await waitFor(actor, (s) => s.value === 'idle');
    expect(actor.getSnapshot().context.version).toBe('v2');

    expect(seen.map((s) => [s.url, s.body])).toEqual([
      ['http://sldb/changes/propose', {changes: [change]}],
      // El plan recordado + la huella de la propuesta como expected_store_hash.
      ['http://sldb/changes/apply', {plan: [change], expected_store_hash: 'v1'}],
      // Deshace el batch del journal que devolvió apply, no el de la propuesta.
      ['http://sldb/changes/undo', {batch: 'applied-v2'}],
    ]);
  });

  it('rechazado: el 422 de serve llega como veredicto con motivo a la máquina', async () => {
    const {fetchImpl} = fakeServe();
    const port = createSldbChangesPort('http://sldb', fetchImpl);
    const actor = start(port);

    actor.send({type: 'CHANGE', changes: [{action: 'create', model: 'SpecDoc', name: 'bad', payload: {}}]});
    actor.send({type: 'PROPOSE'});
    await waitFor(actor, (s) => s.value === 'rechazado');
    const s = actor.getSnapshot();
    expect(s.context.reason).toContain('falta title');
    expect(s.context.changes).toEqual([{action: 'create', model: 'SpecDoc', name: 'bad', payload: {}}]);
  });

  it('conflicto: aplicar con la versión vieja (el store cambió tras la propuesta) deja la máquina en conflicto', async () => {
    const {fetchImpl, seen} = fakeServe();
    const port = createSldbChangesPort('http://sldb', fetchImpl);
    const actor = start(port);
    actor.send({type: 'CHANGE', changes: [change]});
    actor.send({type: 'PROPOSE'});
    await waitFor(actor, (s) => s.value === 'propuesto');

    // Otro actor aplica entre la propuesta y el apply: la huella se mueve a v2.
    const interloper = createSldbChangesPort('http://sldb', fetchImpl);
    const other = await interloper.propose([{...change, payload: {title: 'Otro'}}]);
    expect(other.status).toBe('accepted');
    await interloper.apply(other.proposalId as string);

    actor.send({type: 'APPLY'});
    await waitFor(actor, (s) => s.value === 'conflicto');
    const s = actor.getSnapshot();
    expect(s.context.reason).toContain('cambió');
    expect(s.context.version).toBe('v2');
    // La máquina aplicó con la huella vieja (v1), que es lo que serve rechaza.
    expect(seen.at(-1)?.body).toEqual({plan: [change], expected_store_hash: 'v1'});
  });

  it('apply de un id no propuesto por este puerto pasa el batch tal cual, sin expected', async () => {
    const {fetchImpl, seen} = fakeServe();
    const port = createSldbChangesPort('http://sldb', fetchImpl);
    await expect(port.apply('plan-v1')).resolves.toMatchObject({status: 'accepted', version: 'v2'});
    expect(seen.at(-1)?.body).toEqual({batch: 'plan-v1'});
  });

  it('acepta un cliente ya creado de surface-core en vez de una base URL', async () => {
    const {fetchImpl, seen} = fakeServe();
    const client = createHttpClient('http://sldb', fetchImpl);
    const port = createSldbChangesPort(client);
    await expect(port.propose([change])).resolves.toMatchObject({status: 'accepted', proposalId: 'plan-v1', version: 'v1'});
    expect(seen.at(-1)?.url).toBe('http://sldb/changes/propose');
  });

  it.runIf(Boolean(process.env.SLDB_GRAPH_EDITOR_URL))(
    'contra un sldb serve real: rechazado con motivo, conflicto por versión vieja, aceptado y deshacer',
    async () => {
      const base = process.env.SLDB_GRAPH_EDITOR_URL as string;
      const http = createHttpClient(base);
      const portFor = () => createSldbChangesPort(base);
      const actorFor = (port: ChangesPort) => start(port);

      const docs = await http.documents();
      const target = docs.find((d) => d.model_name === 'SpecDoc') ?? docs[0];
      expect(target, 'el store sintético necesita al menos un documento (SpecDoc)').toBeTruthy();
      const field =
        typeof target.payload.title === 'string' ? 'title' : Object.keys(target.payload).find((k) => typeof target.payload[k] === 'string');
      expect(field, 'el documento necesita un campo string para actualizar').toBeTruthy();
      const update = (value: string, payload: Record<string, unknown>) => ({
        action: 'update',
        model: target.model_name,
        name: target.id,
        payload: {...payload, [field as string]: value},
      });
      const freshPayload = async () => {
        const now = (await http.documents()).find((d) => d.id === target.id) ?? target;
        return now.payload;
      };

      // Rechazado con motivo: un create sin los campos que el modelo exige.
      const rejected = actorFor(portFor());
      rejected.send({type: 'CHANGE', changes: [{action: 'create', model: target.model_name, name: 'e8-bad', payload: {}}]});
      rejected.send({type: 'PROPOSE'});
      await waitFor(rejected, (s) => s.value === 'rechazado');
      expect(rejected.getSnapshot().context.reason).toBeTruthy();
      rejected.stop();

      // Conflicto: se propone, otro actor aplica en el medio y el apply
      // de la máquina va con la huella vieja.
      const conflicted = actorFor(portFor());
      conflicted.send({type: 'CHANGE', changes: [update('e8 en conflicto', await freshPayload())]});
      conflicted.send({type: 'PROPOSE'});
      await waitFor(conflicted, (s) => s.value === 'propuesto');
      const interloper = portFor();
      const other = await interloper.propose([update('e8 interloper', await freshPayload())]);
      expect(other.status).toBe('accepted');
      await expect(interloper.apply(other.proposalId as string)).resolves.toMatchObject({status: 'accepted'});
      conflicted.send({type: 'APPLY'});
      await waitFor(conflicted, (s) => s.value === 'conflicto');
      expect(conflicted.getSnapshot().context.reason).toBeTruthy();
      conflicted.stop();

      // Aceptado y deshacer por la máquina, verificando el store real.
      const before = (await freshPayload())[field as string];
      const actor = actorFor(portFor());
      actor.send({type: 'CHANGE', changes: [update('e8 aplicado', await freshPayload())]});
      actor.send({type: 'PROPOSE'});
      await waitFor(actor, (s) => s.value === 'propuesto');
      actor.send({type: 'APPLY'});
      await waitFor(actor, (s) => s.value === 'aplicado');
      expect((await freshPayload())[field as string]).toBe('e8 aplicado');

      actor.send({type: 'UNDO'});
      await waitFor(actor, (s) => s.value === 'idle');
      expect((await freshPayload())[field as string]).toBe(before);
      actor.stop();
    },
    30_000,
  );
});
