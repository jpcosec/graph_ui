// Lógica pura de las escrituras que serve.py delega a deskops y del dibujo de
// recibos/títulos. Sin React ni DOM, para probarla con vitest en node.
// Contratos: POST /api/desk/advance {id, revision} (revision = ETag de la vista
// task) y POST /api/inbox/{ack,promote} {note, revision} (revision = sha256 de
// los bytes de la nota); ambos responden {ok:false, error} si deskops rechaza.
import type {DrawerItem, Gate, Note, Receipt} from './api';

export type GateLike = Pick<Gate, 'relation_type' | 'target' | 'holds'> & {condition?: string};
export type AdvanceTask = {id: string; gates: GateLike[]; on_board?: boolean};

/** El primer gate que se cumple hoy, o null (el destino del botón Avanzar). */
export function holdingGate(task: AdvanceTask): GateLike | null {
  return task.gates.find(gate => gate.holds) ?? null;
}

/** Por qué no se puede avanzar, o null si el botón debe habilitarse. */
export function advanceBlockReason(task: AdvanceTask): string | null {
  if (task.on_board === false) return 'La tarea no está en el Board; no se avanza desde aquí.';
  if (!task.gates.length) return 'No hay transición que salga de este nodo.';
  if (!holdingGate(task)) {
    return `Ningún gate se cumple: ${task.gates.map(gate => gate.condition || gate.relation_type).join('; ')}`;
  }
  return null;
}

/** Cuerpo exacto de POST /api/desk/advance (serve.py/DeskRoutes exigen esas claves). */
export function advanceBody(id: string, revision: string): {id: string; revision: string} {
  return {id, revision};
}

/** Cuerpo exacto de POST /api/inbox/ack|promote (serve.py exige note+revision). */
export function inboxBody(note: string, revision: string): {note: string; revision: string} {
  return {note, revision};
}

/** Una nota se puede reconocer si no está reconocida y trae su revision (la guarda). */
export function canAck(note: Note): boolean {
  return !note.acknowledged && Boolean(note.revision);
}

export function canPromote(note: Note): boolean {
  return Boolean(note.revision);
}

/** El mensaje de error de deskops tal cual lo sirve serve.py, con el prefijo por estado. */
export function formatActionError(status: number, body: unknown): string {
  const error = (body as {error?: unknown} | null)?.error;
  const message = typeof error === 'string'
    ? error
    : (error as {message?: unknown} | null)?.message;
  const text = typeof message === 'string' && message ? message : `HTTP ${status}`;
  return status === 409 ? `Conflicto: ${text}` : `Error: ${text}`;
}

/** La línea de recibo del contrato: `receipt <id> <kind> <verdict> <anchor_state> <created_at>`. */
export function receiptLine(receipt: Receipt): string {
  return `receipt ${receipt.id} ${receipt.kind} ${receipt.verdict} ${receipt.anchor_state} ${receipt.created_at}`;
}

/** El commit de una corrida como lo muestra Agentes: 12 caracteres o '—' sin commit. */
export function shortCommit(commit?: string | null): string {
  return commit ? commit.slice(0, 12) : '—';
}

/** Título visible de un elemento del drawer: heading del markdown, o su title, o su id. */
export function drawerTitle(item: DrawerItem): string {
  const heading = item.markdown.split('\n').find(line => line.startsWith('# '));
  if (heading) return heading.slice(2);
  return item.title || item.id;
}
