// @vitest-environment node
// Brechas que la app Astryx recuperó del shell vanilla (ver README): selector de desks
// (?desk=, refresco manual), enlaces a Workbench/Inspect, confirmaciones previas,
// filtro Reconocidas y ruta completa del Inbox, herencia/átomos/referencias/frontmatter
// en Tarea, y contadores de la navegación. Lógica pura: la prueba es de vitest.
import {describe, expect, it} from 'vitest';
import {
  advanceConfirmBody,
  deskQuery,
  evidenceCount,
  filterNotes,
  findingLabel,
  findingSubjectIsTask,
  frontmatterLines,
  inboxConfirmBody,
  inspectHref,
  navCounts,
  noteRoute,
  postPath,
  shortRevision,
  viewSuffix,
  workbenchHref,
} from '../src/actions';
import type {Board, Note, TaskDetail} from '../src/api';

const config = {workbench_url: 'http://127.0.0.1:5174', inspect_url: 'http://127.0.0.1:8090/'};
const note = (over: Partial<Note> = {}): Note => ({
  id: '20261201-120000-suggestion-nota', kind: 'suggestion', title: 'Nota', sender: 'sldb', date: '2026-12-01T12:00:00',
  status: 'open', acknowledged: false, body: 'Cuerpo', revision: '0123456789abcdef', target: 'graph_ui', ...over,
});
const task = (over: Partial<TaskDetail> = {}): TaskDetail => ({
  id: 'task-x', title: 'X', status: 'draft', current_node: 'ritual-execution', task_type: 'code',
  path: 'desk/tasks/task-x.md', gates: [{relation_type: 'task_hands_to_testing', target: 'ritual-testing', holds: true}],
  gates_holding: 1, gates_total: 1,
  closeout: {ok: false, declared: ['pytest'], evidence: [{gate: 'g1', state: 'holds'}]},
  pills: [], atoms: [], why: 'w', goal: 'g', scope: 's', implementation_path: 'i', validation: [], done_when: 'd',
  references: ['desk/board.md'], files: ['a.py'], depends_on: ['task-dep'], history: [], receipts: [],
  inherits_from: ['task-padre'], ...over,
});

describe('selector de desks y refresco manual (?desk= / _r)', () => {
  it('deskQuery y postPath llevan el desk activo, y nada si no hay', () => {
    expect(deskQuery('repo-otro')).toBe('?desk=repo-otro');
    expect(deskQuery('')).toBe('');
    expect(deskQuery(undefined)).toBe('');
    expect(postPath('/api/desk/advance', 'repo-otro')).toBe('/api/desk/advance?desk=repo-otro');
    expect(postPath('/api/inbox/ack')).toBe('/api/inbox/ack');
  });

  it('viewSuffix arma la ruta de la vista con desk, id y refresco (y sin sobrar parámetros)', () => {
    expect(viewSuffix('board', {desk: 'repo-otro'})).toBe('board?desk=repo-otro');
    expect(viewSuffix('task', {desk: 'repo-otro', id: 'task-x'})).toBe('task?desk=repo-otro&id=task-x');
    expect(viewSuffix('board', {refresh: 3})).toBe('board?_r=3');
    expect(viewSuffix('board', {})).toBe('board');
  });
});

describe('enlaces a Workbench e Inspect (/api/config)', () => {
  it('inspectHref: base normalizada con / y ?id=TaskDoc:<id>; sin id, la base', () => {
    expect(inspectHref(config, 'task-x')).toBe('http://127.0.0.1:8090/?id=TaskDoc%3Atask-x');
    expect(inspectHref(config)).toBe('http://127.0.0.1:8090/');
    expect(inspectHref(null, 'task-x')).toBe('?id=TaskDoc%3Atask-x');
  });

  it('workbenchHref: <base>#/workbench?doc=TaskDoc:<id>&lens=fierros', () => {
    expect(workbenchHref(config, 'task-x')).toBe('http://127.0.0.1:5174/#/workbench?doc=TaskDoc%3Atask-x&lens=fierros');
  });
});

describe('confirmaciones previas a escribir', () => {
  it('advanceConfirmBody nombra tarea, origen, destino y guarda recortada a 12', () => {
    expect(advanceConfirmBody(task(), '0123456789abcdef-revision')).toBe(
      'Se avanzará task-x de ritual-execution a ritual-testing con deskops (guarda de revisión 0123456789ab).');
    expect(shortRevision('0123456789abcdef')).toBe('0123456789ab');
  });

  it('inboxConfirmBody: reconocer y pasar al drawer, con la guarda de la nota', () => {
    expect(inboxConfirmBody('ack', note())).toContain('como reconocida con deskops message ack (guarda 0123456789ab)');
    expect(inboxConfirmBody('promote', note())).toContain('deskops promote inbox-to-drawer-task (guarda 0123456789ab)');
  });
});

describe('inbox: filtro Reconocidas y ruta sender → target', () => {
  it('filterNotes: todas, sin reconocer y reconocidas', () => {
    const notes = [note({id: 'a'}), note({id: 'b', acknowledged: true})];
    expect(filterNotes(notes, 'all').map(n => n.id)).toEqual(['a', 'b']);
    expect(filterNotes(notes, 'open').map(n => n.id)).toEqual(['a']);
    expect(filterNotes(notes, 'acked').map(n => n.id)).toEqual(['b']);
  });

  it('noteRoute muestra la ruta completa y ¿? cuando falta un extremo', () => {
    expect(noteRoute(note())).toBe('sldb → graph_ui');
    expect(noteRoute(note({target: null}))).toBe('sldb → ¿?');
    expect(noteRoute(note({sender: ''}))).toBe('¿? → graph_ui');
  });
});

describe('tarea: frontmatter, evidencia y findings', () => {
  it('frontmatterLines trae id/status/nodo/tipo, evidencia declarada, from_drawer y path', () => {
    expect(frontmatterLines(task())).toEqual([
      '---', 'id: task-x', 'status: draft', 'current_node: ritual-execution', 'task_type: code',
      'closeout_evidence: [pytest]', 'path: desk/tasks/task-x.md', '---',
    ]);
    expect(frontmatterLines(task({from_drawer: 'task-drawer'}))).toContain('from_drawer: task-drawer');
  });

  it('evidenceCount cuenta estados holds sobre el total', () => {
    const t = task({closeout: {ok: false, declared: [], evidence: [
      {gate: 'a', state: 'holds'}, {gate: 'b', state: 'pending'}, {gate: 'c', state: 'holds'},
    ]}});
    expect(evidenceCount(t)).toEqual([2, 3]);
  });

  it('findingLabel traduce niveles y findingSubjectIsTask reconoce el sujeto propio', () => {
    expect(findingLabel('error')).toBe('error');
    expect(findingLabel('warning')).toBe('aviso');
    expect(findingLabel('raro')).toBe('raro');
    expect(findingSubjectIsTask('TaskDoc:task-x@sha256:abc', 'task-x')).toBe(true);
    expect(findingSubjectIsTask('doc:task-y', 'task-x')).toBe(false);
    expect(findingSubjectIsTask(undefined, 'task-x')).toBe(true);
  });
});

describe('contadores de la navegación', () => {
  it('navCounts: tareas del Board, drawer, inbox abiertas y workers vivos; vacío sin cargar', () => {
    const board = {counts: {tasks: 7, gates_holding: 0, gates_total: 0}} as Board;
    expect(navCounts({
      board, drawer: {count: 3}, inbox: {open: 2},
      agents: {live_workers: 5} as never,
    })).toEqual({tasks: '7', drawer: '3', inbox: '2', workers: '5'});
    expect(navCounts({agents: {live_workers: null} as never})).toEqual({tasks: '', drawer: '', inbox: '', workers: ''});
    expect(navCounts({})).toEqual({tasks: '', drawer: '', inbox: '', workers: ''});
  });
});
