// @vitest-environment node
import {describe, expect, it} from 'vitest';
import {filterCards, matchesCard, tagOptions} from '../src/filter';
import type {Card} from '../src/api';

const card = (over: Partial<Card>): Card => ({
  id: 'task-x', title: 'X', status: 'draft', current_node: 'ritual-execution', task_type: 'code',
  path: 'desk/tasks/task-x.md', gates: [], gates_holding: 0, gates_total: 0,
  closeout: {ok: false, declared: [], evidence: []}, pills: [], atoms: [], ...over,
});

const cx = card({id: 'task-cx', title: 'De Cx', tags: ['owner:x', 'host:local', 'urgente'], owner: 'x', host: 'local'});
const cy = card({id: 'task-cy', title: 'De Cy', tags: ['owner:y', 'host:server'], owner: 'y', host: 'server'});
const sinTags = card({id: 'task-sin', title: 'Sin tags', tags: [], owner: null, host: null});

describe('filtro del Board (tags, owner:<n>, host:<n>)', () => {
  it('filtra por tag genérico y por owner:/host: con AND entre filtros', () => {
    expect(filterCards([cx, cy, sinTags], ['owner:x'])).toEqual([cx]);
    expect(filterCards([cx, cy, sinTags], ['owner:y'])).toEqual([cy]);
    expect(filterCards([cx, cy, sinTags], ['host:local'])).toEqual([cx]);
    expect(filterCards([cx, cy, sinTags], ['urgente'])).toEqual([cx]);
    expect(filterCards([cx, cy, sinTags], ['owner:x', 'host:local'])).toEqual([cx]);
    expect(filterCards([cx, cy, sinTags], ['owner:x', 'host:server'])).toEqual([]);
    expect(filterCards([cx, cy, sinTags], [])).toEqual([cx, cy, sinTags]);
  });

  it('owner:/host: también matchean por los campos owner/host aunque falte el tag', () => {
    const soloCampo = card({id: 'task-campo', tags: [], owner: 'x', host: 'local'});
    expect(matchesCard(soloCampo, ['owner:x'])).toBe(true);
    expect(matchesCard(soloCampo, ['host:local'])).toBe(true);
    expect(matchesCard(soloCampo, ['owner:y'])).toBe(false);
    expect(matchesCard(sinTags, ['owner:x'])).toBe(false);
  });

  it('las opciones del FilterBar son todos los tags distintos, owner/host incluidos', () => {
    expect(tagOptions([cx, cy, sinTags])).toEqual(['host:local', 'host:server', 'owner:x', 'owner:y', 'urgente']);
    expect(tagOptions([card({tags: [], owner: 'x', host: null})])).toEqual(['owner:x']);
    expect(tagOptions([])).toEqual([]);
  });
});
