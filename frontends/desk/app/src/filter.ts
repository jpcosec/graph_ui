// Lógica pura del filtro del Board: tags, `owner:<nombre>` y `host:<nombre>`.
// Sin React ni DOM, para probarla con vitest en node.
import type {Card} from './api';

/** Todos los tags distintos de las tarjetas, ordenados (incluye owner:/host:). */
export function tagOptions(cards: Card[]): string[] {
  const values = new Set<string>();
  for (const card of cards) {
    for (const tag of card.tags ?? []) values.add(tag);
    if (card.owner) values.add(`owner:${card.owner}`);
    if (card.host) values.add(`host:${card.host}`);
  }
  return [...values].sort();
}

/** Una tarjeta pasa si cumple TODOS los filtros activos (AND, como `--tag` repetido). */
export function matchesCard(card: Card, active: string[]): boolean {
  const tags = card.tags ?? [];
  return active.every(tag => {
    if (tags.includes(tag)) return true;
    if (tag.startsWith('owner:')) return card.owner === tag.slice('owner:'.length);
    if (tag.startsWith('host:')) return card.host === tag.slice('host:'.length);
    return false;
  });
}

export function filterCards<T extends Card>(cards: T[], active: string[]): T[] {
  return cards.filter(card => matchesCard(card, active));
}
