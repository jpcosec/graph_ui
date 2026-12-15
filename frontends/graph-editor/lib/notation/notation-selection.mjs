// Selección y foco del lienzo de notación, hacia afuera (diseño G-A §4
// tarea 4): lo que el canvas deriva de sus nodos de React Flow para avisar a
// la anfitriona y para centrar un nodo pedido. Lógica pura, sin DOM: el
// canvas la alimenta con el estado de selección que ya tenía (el nodo
// `selected` de React Flow) y con el pedido de foco recibido por prop.

// La selección anunciada: el nodo elegido y los documentos que enlaza
// (refs/atoms de la vista resuelta), o null si no hay ninguno elegido.
// `nodeId` es el id del nodo de flujo; en este lienzo coincide con `doc`.
function addUniqueRef(refs, seen, ref) {
  if (typeof ref !== 'string' || !ref || seen.has(ref)) return;
  seen.add(ref); refs.push(ref);
}

function atomRefOf(a) {
  if (typeof a === 'string' && !a.includes(':')) return `AtomDoc:${a}`;
  return a?.ref || a?.id || a?.doc || a;
}

function selectionRefsFor(node) {
  const refs = [];
  const seen = new Set();
  for (const r of node?.refs || []) {
    if (!seen.has(r)) { seen.add(r); refs.push(r); }
  }
  for (const a of node?.atom_refs || node?.atoms || []) addUniqueRef(refs, seen, atomRefOf(a));
  return refs;
}

export function selectionFromFlowNodes(flowNodes, viewNodes) {
  const chosen = (flowNodes || []).find(n => n.selected);
  if (!chosen) return null;
  const node = (viewNodes || []).find(n => n.doc === chosen.id) || null;
  return {nodeId: chosen.id, doc: node?.doc || chosen.id, refs: selectionRefsFor(node)};
}

// Centro absoluto del nodo pedido (sumando los padres), para centrarlo
// con setCenter. Null si el nodo todavía no está
// en el lienzo (el layout sigue en curso) o si el pedido no trae nodo.
export function focusCenterFor(flowNodes, focusRequest) {
  const nodeId = focusRequest?.nodeId;
  if (!nodeId) return null;
  const byId = new Map((flowNodes || []).map(n => [n.id, n]));
  const node = byId.get(nodeId);
  if (!node) return null;
  let x = node.position?.x || 0, y = node.position?.y || 0, parent = node.parentId;
  const guard = new Set([nodeId]);
  while (parent && byId.has(parent) && !guard.has(parent)) {
    guard.add(parent);
    const p = byId.get(parent);
    x += p.position?.x || 0; y += p.position?.y || 0;
    parent = p.parentId;
  }
  const width = node.style?.width ?? node.data?.width ?? 0;
  const height = node.style?.height ?? node.data?.height ?? 0;
  return {nodeId, x: x + width / 2, y: y + height / 2};
}

// Clave de un pedido de foco: el nonce distingue pedidos repetidos al mismo
// nodo; sin nonce, cada nodo es su propio pedido.
export function focusRequestKey(focusRequest) {
  if (!focusRequest?.nodeId) return null;
  return `${focusRequest.nodeId}\u0000${focusRequest.nonce ?? ''}`;
}
