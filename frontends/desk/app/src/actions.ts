// Lógica pura de las escrituras que serve.py delega a deskops y del dibujo de
// recibos/títulos. Sin React ni DOM, para probarla con vitest en node.
// Contratos: POST /api/desk/advance {id, revision} (revision = ETag de la vista
// task) y POST /api/inbox/{ack,promote} {note, revision} (revision = sha256 de
// los bytes de la nota); ambos responden {ok:false, error} si deskops rechaza.
import type {Agents, Board, Card, DrawerItem, Gate, Note, Receipt, TaskDetail, UiConfig} from './api';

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

/** `?desk=<id>` para GET/POST de serve.py ('' si es el desk por defecto del servidor). */
export function deskQuery(desk?: string | null): string {
  return desk ? `?desk=${encodeURIComponent(desk)}` : '';
}

/** Sufijo tras `/api/view/` con desk, params extra (id) y refresco manual (`_r`). */
export function viewSuffix(view: string, opts: {desk?: string | null; id?: string; refresh?: number} = {}): string {
  const search = new URLSearchParams();
  if (opts.desk) search.set('desk', opts.desk);
  if (opts.id) search.set('id', opts.id);
  if (opts.refresh) search.set('_r', String(opts.refresh));
  const text = search.toString();
  return text ? `${view}?${text}` : view;
}

/** Ruta de un POST de escritura con el desk activo (`?desk=`), como hacía el shell vanilla. */
export function postPath(path: string, desk?: string | null): string {
  return `${path}${deskQuery(desk)}`;
}

function externalBase(url?: string | null): string {
  return url ? (url.endsWith('/') ? url : `${url}/`) : '';
}

/** Enlace a Inspect (`<base>?id=TaskDoc:<id>`; sin id, la base tal cual), como el vanilla. */
export function inspectHref(config: UiConfig | null | undefined, id?: string | null): string {
  const base = externalBase(config?.inspect_url);
  return id ? `${base}?id=${encodeURIComponent(`TaskDoc:${id}`)}` : base;
}

/** Enlace a Workbench (`<base>#/workbench?doc=TaskDoc:<id>&lens=fierros`), como el vanilla. */
export function workbenchHref(config: UiConfig | null | undefined, id: string): string {
  return `${externalBase(config?.workbench_url)}#/workbench?doc=${encodeURIComponent(`TaskDoc:${id}`)}&lens=fierros`;
}

/** Los 12 primeros caracteres de una revisión, como muestran los diálogos del vanilla. */
export function shortRevision(revision: string): string {
  return revision.slice(0, 12);
}

/** Cuerpo del diálogo de confirmación de Avanzar (espejo del texto del shell vanilla). */
export function advanceConfirmBody(task: {id: string; current_node: string; gates: GateLike[]}, revision: string): string {
  const gate = task.gates.find(g => g.holds);
  return `Se avanzará ${task.id} de ${task.current_node} a ${gate ? gate.target : '—'} con deskops (guarda de revisión ${shortRevision(revision)}).`;
}

/** Cuerpo del diálogo de confirmación del Inbox (ack/promote), espejo del vanilla. */
export function inboxConfirmBody(action: 'ack' | 'promote', note: Pick<Note, 'id' | 'revision'>): string {
  const guard = shortRevision(note.revision ?? '');
  return action === 'ack'
    ? `Se marcará ${note.id} como reconocida con deskops message ack (guarda ${guard}).`
    : `Se creará una tarea diferida en desk/drawer/tasks desde ${note.id} y la nota saldrá del inbox, como hace deskops promote inbox-to-drawer-task (guarda ${guard}).`;
}

export type InboxFilter = 'all' | 'open' | 'acked';

/** Notas visibles según Abiertas/Todas/Reconocidas, como los filtros del vanilla. */
export function filterNotes(notes: Note[], filter: InboxFilter): Note[] {
  if (filter === 'open') return notes.filter(n => !n.acknowledged);
  if (filter === 'acked') return notes.filter(n => n.acknowledged);
  return notes;
}

/** Ruta completa de una nota: `sender → target`, con `¿?` si falta un extremo. */
export function noteRoute(note: Pick<Note, 'sender' | 'target'>): string {
  return `${note.sender || '¿?'} → ${note.target || '¿?'}`;
}

/** Líneas del frontmatter de la tarea, como las dibujaba el documento del vanilla. */
export function frontmatterLines(task: TaskDetail): string[] {
  const lines = ['---', `id: ${task.id || '—'}`, `status: ${task.status || '—'}`, `current_node: ${task.current_node || '—'}`, `task_type: ${task.task_type || '—'}`];
  if (task.closeout) lines.push(`closeout_evidence: [${task.closeout.declared.join(', ')}]`);
  if (task.from_drawer) lines.push(`from_drawer: ${task.from_drawer}`);
  lines.push(`path: ${task.path || '—'}`, '---');
  return lines;
}

/** Evidencia de cierre que se cumple y total (`[holds, total]`), como en el vanilla. */
export function evidenceCount(task: Pick<Card, 'closeout'>): [number, number] {
  const evidence = task.closeout?.evidence ?? [];
  return [evidence.filter(item => item.state === 'holds').length, evidence.length];
}

const FINDING_LEVEL_LABELS: Record<string, string> = {error: 'error', warning: 'aviso', info: 'info'};

/** Etiqueta visible del nivel de un finding de gate; el desconocido se muestra tal cual. */
export function findingLabel(level?: string): string {
  return (level && FINDING_LEVEL_LABELS[level]) || String(level ?? '');
}

/** El sujeto de un finding es `<Modelo>:<id>` (puede llevar `doc:` y `@sha256:...`); es la tarea si su id coincide. */
export function findingSubjectIsTask(subject: string | undefined, taskId: string): boolean {
  if (!subject) return true;
  return subject.split('@')[0].split(':').pop() === taskId;
}

/** Contadores de la navegación ('' cuando la vista aún no cargó), como los chips del vanilla. */
export function navCounts(parts: {board?: Board | null; drawer?: {count: number} | null; inbox?: {open: number} | null; agents?: Agents | null}): {tasks: string; drawer: string; inbox: string; workers: string} {
  return {
    tasks: parts.board ? String(parts.board.counts.tasks) : '',
    drawer: parts.drawer ? String(parts.drawer.count) : '',
    inbox: parts.inbox ? String(parts.inbox.open) : '',
    workers: parts.agents && parts.agents.live_workers !== null ? String(parts.agents.live_workers) : '',
  };
}

/** Título visible de un elemento del drawer: heading del markdown, o su title, o su id. */
export function drawerTitle(item: DrawerItem): string {
  const heading = item.markdown.split('\n').find(line => line.startsWith('# '));
  if (heading) return heading.slice(2);
  return item.title || item.id;
}
