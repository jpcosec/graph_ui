/**
 * Anclas de grafo pedidas por la anfitriona (diseño G-A §4 tarea 6, contrato
 * de editores punto 5): marcas junto a un nodo o una arista sin tocar el
 * contenido de la vista. La forma de la ref es la que adopta sldb (t237):
 *
 *   '<ruta del doc>#node/<id>'   o   '#edge/<id>'
 *
 * con estado opcional (`intact` | `changed` | `lost`). Este módulo solo
 * parsea la ref y la traduce a la marca que el lienzo dibuja reutilizando
 * el render de `markers` de notation-view.js (la misma `<span
 * class="glyph-marker marker-…">`): no toca `sceneFor` ni el exportador, y
 * el SVG exportado no cambia (las anclas son de la superficie, no del spec).
 */

export type AnchorStatus = 'intact' | 'changed' | 'lost';

/** Una ancla pedida: la ref sola, o la ref con su estado. */
export type GraphAnchorInput = string | {ref: string; status?: AnchorStatus};

export interface ParsedGraphAnchor {
  /** Ref tal como llegó (doc + fragmento), útil como título/clave estable. */
  ref: string;
  /** Ruta/ref del documento dueño antes del `#` (vacío si la ref empieza ahí). */
  doc: string;
  kind: 'node' | 'edge';
  /** Id del elemento tras `#node/` o `#edge/` (decodificado si venía escapado). */
  id: string;
  status?: AnchorStatus;
}

/** Marca lista para el render de markers del lienzo: mismo `id`/`shape`. */
export interface AnchorMarker {
  id: string;
  shape: string;
  kind: 'node' | 'edge';
  /** Id del elemento al que marcar (nodo de flujo o arista de la escena). */
  targetId: string;
  /** Documento dueño de la ref, por si el id viaja ahí (ver `parseGraphAnchor`). */
  doc: string;
  ref: string;
  status: AnchorStatus | '';
}

const STATUSES: readonly string[] = ['intact', 'changed', 'lost'];

const decode = (value: string): string => {
  try {
    return decodeURIComponent(value);
  } catch {
    return value;
  }
};

/**
 * Parsea una ref de ancla de grafo. Devuelve null si la ref no tiene la
 * forma `#node/<id>` / `#edge/<id>` con id no vacío (una ancla que no se
 * entiende no se dibuja, pero tampoco rompe la vista) o si el estado no es
 * uno de los conocidos.
 */
export function parseGraphAnchor(input: GraphAnchorInput): ParsedGraphAnchor | null {
  const ref = typeof input === 'string' ? input : input?.ref;
  const status = typeof input === 'string' ? undefined : input?.status;
  if (typeof ref !== 'string' || !ref) return null;
  if (status !== undefined && !STATUSES.includes(status)) return null;
  const hash = ref.lastIndexOf('#');
  if (hash < 0) return null;
  const fragment = ref.slice(hash + 1);
  const match = /^(node|edge)\/(.+)$/.exec(fragment);
  if (!match) return null;
  const id = decode(match[2]);
  if (!id) return null;
  return {
    ref,
    doc: decode(ref.slice(0, hash)),
    kind: match[1] as ParsedGraphAnchor['kind'],
    id,
    ...(status ? {status} : {}),
  };
}

/** Parsea una lista de anclas descartando las que no se entienden. */
export function parseGraphAnchors(inputs?: readonly GraphAnchorInput[] | null): ParsedGraphAnchor[] {
  const parsed: ParsedGraphAnchor[] = [];
  const seen = new Set<string>();
  for (const input of inputs || []) {
    const anchor = parseGraphAnchor(input);
    if (!anchor) continue;
    const key = `${anchor.ref}\u0000${anchor.status || ''}`;
    if (seen.has(key)) continue;
    seen.add(key);
    parsed.push(anchor);
  }
  return parsed;
}

/**
 * Traduce una ancla parseada a la marca del render de markers: el `id` es
 * la ref completa (título y `data-marker` del glifo) y el `shape` distingue
 * el estado con las clases que pinta `GraphEditor.css` (intacta = círculo
 * lleno, cambiada = diana, perdida = hueco).
 */
export function markerForAnchor(anchor: ParsedGraphAnchor): AnchorMarker {
  return {
    id: anchor.ref,
    shape: anchor.status === 'changed' ? 'anchor-changed' : anchor.status === 'lost' ? 'anchor-lost' : 'anchor',
    kind: anchor.kind,
    targetId: anchor.id,
    doc: anchor.doc,
    ref: anchor.ref,
    status: anchor.status || '',
  };
}

/** Atajo: de la lista pedida por prop a las marcas listas para el lienzo. */
export function anchorMarkers(inputs?: readonly GraphAnchorInput[] | null): AnchorMarker[] {
  return parseGraphAnchors(inputs).map(markerForAnchor);
}
