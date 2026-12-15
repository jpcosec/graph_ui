// @vitest-environment node
import {createActor, waitFor} from 'xstate';
import {describe, expect, it, vi} from 'vitest';
import {saveFlow} from '../lib/saveFlow';
import type {ChangeVerdict, ChangesPort} from '../lib/saveFlow';

/** Puerto falso: devuelve los veredictos en orden y registra las llamadas. */
function fakePort(verdicts: {
  propose?: ChangeVerdict[];
  apply?: ChangeVerdict[];
  undo?: ChangeVerdict[];
}): {port: ChangesPort; calls: {propose: unknown[]; apply: string[]; undo: string[]}} {
  const next = (list: ChangeVerdict[] | undefined) => () => {
    const verdict = list?.shift() ?? {status: 'accepted'} as ChangeVerdict;
    return Promise.resolve(verdict);
  };
  const calls = {propose: [] as unknown[], apply: [] as string[], undo: [] as string[]};
  const propose = next(verdicts.propose);
  const apply = next(verdicts.apply);
  const undo = next(verdicts.undo);
  const port: ChangesPort = {
    propose: (changes) => {
      calls.propose.push(changes);
      return propose();
    },
    apply: (proposalId) => {
      calls.apply.push(proposalId);
      return apply();
    },
    undo: (id) => {
      calls.undo.push(id);
      return undo();
    },
  };
  return {port, calls};
}

const start = (port: ChangesPort) => {
  const actor = createActor(saveFlow, {input: {changesPort: port}});
  actor.start();
  return actor;
};

const applied = async (port: ChangesPort, changes: unknown) => {
  const actor = start(port);
  actor.send({type: 'CHANGE', changes});
  actor.send({type: 'PROPOSE'});
  await waitFor(actor, (s) => s.value === 'propuesto');
  actor.send({type: 'APPLY'});
  await waitFor(actor, (s) => s.value === 'aplicado');
  return actor;
};

describe('saveFlow', () => {
  it('corre en node sin navegador y arranca en idle', () => {
    expect(typeof (globalThis as {window?: unknown}).window).toBe('undefined');
    const {port} = fakePort({});
    const s = start(port).getSnapshot();
    expect(s.value).toBe('idle');
    expect(s.context.changes).toBeNull();
    expect(s.context.reason).toBeNull();
  });

  it('aceptado: propone, aplica con el proposalId y queda aplicado', async () => {
    const {port, calls} = fakePort({
      propose: [{status: 'accepted', proposalId: 'p-1', version: 'v2'}],
      apply: [{status: 'accepted', version: 'v2'}],
    });
    const changes = [{op: 'set', path: 'a', value: 1}];
    const actor = await applied(port, changes);
    const s = actor.getSnapshot();
    expect(calls.propose).toEqual([changes]);
    expect(calls.apply).toEqual(['p-1']);
    expect(s.context.appliedChanges).toEqual(changes);
    expect(s.context.savedChanges).toEqual(changes);
    expect(s.context.version).toBe('v2');
    expect(s.context.reason).toBeNull();
  });

  it('rechazado: queda rechazado con motivo y conserva el borrador', async () => {
    const {port} = fakePort({
      propose: [{status: 'rejected', reason: 'campo requerido'}],
    });
    const actor = start(port);
    actor.send({type: 'CHANGE', changes: 'dos'});
    actor.send({type: 'PROPOSE'});
    await waitFor(actor, (s) => s.value === 'rechazado');
    const s = actor.getSnapshot();
    expect(s.context.reason).toBe('campo requerido');
    expect(s.context.changes).toBe('dos');
    expect(s.context.draft).toBe('dos');
    expect(s.context.appliedChanges).toBeNull();
  });

  it('conflicto: queda en conflicto con motivo y versión del veredicto', async () => {
    const {port} = fakePort({
      propose: [{status: 'conflict', reason: 'la versión cambió', version: 'v9'}],
    });
    const actor = start(port);
    actor.send({type: 'CHANGE', changes: 'dos'});
    actor.send({type: 'PROPOSE'});
    await waitFor(actor, (s) => s.value === 'conflicto');
    const s = actor.getSnapshot();
    expect(s.context.reason).toBe('la versión cambió');
    expect(s.context.version).toBe('v9');
    expect(s.context.changes).toBe('dos');
  });

  it('deshacer: desde aplicado vuelve a idle y deshace lo aplicado', async () => {
    const {port, calls} = fakePort({
      propose: [{status: 'accepted', proposalId: 'p-7'}],
      apply: [{status: 'accepted', version: 'v3'}],
      undo: [{status: 'accepted', version: 'v4'}],
    });
    const actor = await applied(port, 'dos');
    actor.send({type: 'UNDO'});
    await waitFor(actor, (s) => s.value === 'idle');
    const s = actor.getSnapshot();
    expect(calls.undo).toEqual(['p-7']);
    expect(s.context.changes).toBeNull();
    expect(s.context.appliedChanges).toBeNull();
    expect(s.context.version).toBe('v4');
  });

  it('reintento tras conflicto: vuelve a proponer y puede aplicar', async () => {
    const {port, calls} = fakePort({
      propose: [
        {status: 'conflict', reason: 'versión vieja'},
        {status: 'accepted', proposalId: 'p-2', version: 'v10'},
      ],
      apply: [{status: 'accepted', version: 'v10'}],
    });
    const actor = start(port);
    actor.send({type: 'CHANGE', changes: 'dos'});
    actor.send({type: 'PROPOSE'});
    await waitFor(actor, (s) => s.value === 'conflicto');
    actor.send({type: 'RETRY'});
    await waitFor(actor, (s) => s.value === 'propuesto');
    actor.send({type: 'APPLY'});
    await waitFor(actor, (s) => s.value === 'aplicado');
    expect(calls.propose).toEqual(['dos', 'dos']);
    expect(actor.getSnapshot().context.reason).toBeNull();
  });

  it('cancelar borrador: vuelve a idle y descarta los cambios', () => {
    const {port, calls} = fakePort({});
    const actor = start(port);
    actor.send({type: 'CHANGE', changes: 'dos'});
    expect(actor.getSnapshot().value).toBe('borrador');
    actor.send({type: 'CANCEL'});
    const s = actor.getSnapshot();
    expect(s.value).toBe('idle');
    expect(s.context.changes).toBeNull();
    expect(s.context.draft).toBeNull();
    expect(calls.propose).toEqual([]);
  });

  it('rechazo al aplicar: queda rechazado y conserva el borrador', async () => {
    const {port} = fakePort({
      propose: [{status: 'accepted', proposalId: 'p-1'}],
      apply: [{status: 'rejected', reason: 'sin permiso'}],
    });
    const actor = start(port);
    actor.send({type: 'CHANGE', changes: 'dos'});
    actor.send({type: 'PROPOSE'});
    await waitFor(actor, (s) => s.value === 'propuesto');
    actor.send({type: 'APPLY'});
    await waitFor(actor, (s) => s.value === 'rechazado');
    const s = actor.getSnapshot();
    expect(s.context.reason).toBe('sin permiso');
    expect(s.context.changes).toBe('dos');
    expect(s.context.appliedChanges).toBeNull();
  });

  it('un puerto que falla deja el borrador rechazado con el error', async () => {
    const accepted = {status: 'accepted'} as const;
    const port: ChangesPort = {
      propose: () => Promise.reject(new Error('red caída')),
      apply: vi.fn(async () => accepted),
      undo: vi.fn(async () => accepted),
    };
    const actor = start(port);
    actor.send({type: 'CHANGE', changes: 'dos'});
    actor.send({type: 'PROPOSE'});
    await waitFor(actor, (s) => s.value === 'rechazado');
    expect(actor.getSnapshot().context.reason).toBe('red caída');
    expect(actor.getSnapshot().context.changes).toBe('dos');
  });

  it('tras aplicado, un CHANGE nuevo abre otro borrador', async () => {
    const {port} = fakePort({
      propose: [{status: 'accepted', proposalId: 'p-1'}],
      apply: [{status: 'accepted'}],
    });
    const actor = await applied(port, 'dos');
    actor.send({type: 'CHANGE', changes: 'tres'});
    const s = actor.getSnapshot();
    expect(s.value).toBe('borrador');
    expect(s.context.changes).toBe('tres');
    expect(s.context.appliedChanges).toBe('dos');
  });
});
