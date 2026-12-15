// @vitest-environment node
import {describe, expect, it} from 'vitest';
import {
  advanceBlockReason,
  advanceBody,
  canAck,
  canPromote,
  drawerTitle,
  formatActionError,
  holdingGate,
  inboxBody,
  receiptLine,
  shortCommit,
  type AdvanceTask,
} from '../src/actions';
import type {Note, Receipt} from '../src/api';

const gate = (over: Partial<AdvanceTask['gates'][number]> = {}) => ({
  relation_type: 'task_hands_to_testing', target: 'ritual-testing', holds: true, ...over,
});
const task = (over: Partial<AdvanceTask> = {}): AdvanceTask => ({
  id: 'task-x', on_board: true, gates: [gate()], ...over,
});
const note = (over: Partial<Note> = {}): Note => ({
  id: '20261201-120000-suggestion-nota', kind: 'suggestion', title: 'Nota', sender: 'sldb', date: '2026-12-01T12:00:00',
  status: 'open', acknowledged: false, body: 'Cuerpo', revision: 'abc123', ...over,
});
const receipt = (over: Partial<Receipt> = {}): Receipt => ({
  id: 'review-task-x-reproduction-1', kind: 'reproduction', verdict: 'pending',
  anchor_state: 'intact', created_at: '2026-11-17T14:00:00+00:00', ...over,
});

describe('advance (POST /api/desk/advance)', () => {
  it('sin transición, sin gate que se cumple, o fuera del Board: bloqueado con motivo', () => {
    expect(advanceBlockReason(task({gates: []}))).toContain('No hay transición');
    expect(advanceBlockReason(task({gates: [gate({holds: false, condition: 'tests verdes'})]}))).toContain('Ningún gate se cumple: tests verdes');
    expect(advanceBlockReason(task({on_board: false}))).toContain('no está en el Board');
  });

  it('con un gate que se cumple: habilitado y el destino es ese gate', () => {
    const t = task({gates: [gate({holds: false}), gate({relation_type: 'otra', target: 'ritual-closeout'})]});
    expect(advanceBlockReason(t)).toBeNull();
    expect(holdingGate(t)?.target).toBe('ritual-closeout');
    expect(holdingGate(task({gates: [gate({holds: false})]}))).toBeNull();
  });

  it('el cuerpo es exactamente {id, revision} (la guarda de serve.py)', () => {
    expect(advanceBody('task-x', 'rev-1')).toEqual({id: 'task-x', revision: 'rev-1'});
  });
});

describe('inbox (POST /api/inbox/ack|promote)', () => {
  it('el cuerpo es exactamente {note, revision}', () => {
    expect(inboxBody('nota-1', 'sha-1')).toEqual({note: 'nota-1', revision: 'sha-1'});
  });

  it('ack solo sin reconocer y con revision; promote solo con revision', () => {
    expect(canAck(note())).toBe(true);
    expect(canAck(note({acknowledged: true}))).toBe(false);
    expect(canAck(note({revision: undefined}))).toBe(false);
    expect(canPromote(note())).toBe(true);
    expect(canPromote(note({acknowledged: true}))).toBe(true);
    expect(canPromote(note({revision: undefined}))).toBe(false);
  });
});

describe('agentes (corridas)', () => {
  it('shortCommit recorta a 12 caracteres y sin commit muestra —', () => {
    expect(shortCommit('abcdef0123456789')).toBe('abcdef012345');
    expect(shortCommit(null)).toBe('—');
    expect(shortCommit(undefined)).toBe('—');
    expect(shortCommit('')).toBe('—');
  });
});

describe('errores de deskops y recibos', () => {
  it('formatActionError muestra el error de deskops (409 = Conflicto)', () => {
    expect(formatActionError(409, {ok: false, error: 'La nota cambió desde que se leyó.'}))
      .toBe('Conflicto: La nota cambió desde que se leyó.');
    expect(formatActionError(400, {error: {message: 'Se requiere un id de tarea.'}}))
      .toBe('Error: Se requiere un id de tarea.');
    expect(formatActionError(503, null)).toBe('Error: HTTP 503');
  });

  it('receiptLine sigue el contrato: receipt <id> <kind> <verdict> <anchor_state> <created_at>', () => {
    expect(receiptLine(receipt())).toBe(
      'receipt review-task-x-reproduction-1 reproduction pending intact 2026-11-17T14:00:00+00:00');
    expect(receiptLine(receipt({verdict: 'accepted', anchor_state: 'changed'})))
      .toContain('accepted changed');
  });

  it('drawerTitle: heading del markdown, luego title, luego id', () => {
    expect(drawerTitle({id: 'task-a', markdown: '---\nid: x\n---\n# Título visible\ncuerpo'})).toBe('Título visible');
    expect(drawerTitle({id: 'task-a', markdown: 'sin heading', title: 'Del contrato'})).toBe('Del contrato');
    expect(drawerTitle({id: 'task-a', markdown: 'sin heading'})).toBe('task-a');
  });
});
