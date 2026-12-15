// Cliente mínimo de las vistas de deskops que sirve graph_ui/frontends/desk/serve.py.
import {useEffect, useState} from 'react';

export type Gate = {relation_type: string; target: string; holds: boolean; condition?: string; findings?: {code: string; what?: string; level?: string; subject?: string}[]};
export type Evidence = {gate: string; state: 'holds' | 'pending' | 'failing'; evidence?: string[]; findings?: {path?: string; message: string}[]};
export type Closeout = {ok: boolean; declared: string[]; found?: string[]; evidence: Evidence[]; alerts?: {message: string}[]};
export type Pill = {id: string; title: string; source: string; what?: string; when?: string; how_not?: string};
export type Atom = {id: string; title: string; question?: string; answer?: string};
export type ViewError = {reference: string; cause: string; task?: string};
export type NextView = {ritual?: string; phase?: string; next_actions: string[]; advance_when: string[]};
export type Card = {
  id: string; title: string; status: string; current_node: string; task_type: string; path: string;
  gates: Gate[]; gates_holding: number; gates_total: number;
  closeout: Closeout;
  pills: Pill[]; atoms: Atom[];
  tags?: string[]; owner?: string | null; host?: string | null;
};
export type Board = {
  columns: {node: string; phase: string; count: number; tasks: Card[]}[];
  counts: {tasks: number; gates_holding: number; gates_total: number};
  phases: {id: string; complete: boolean; tasks: {id: string; title: string; complete: boolean}[]}[];
  errors: {reference: string; cause: string}[];
};
export type Receipt = {id: string; kind: string; verdict: string; anchor_state: string; created_at: string};
export type TaskDetail = Card & {
  why: string; goal: string; scope: string; implementation_path: string; validation: string[]; done_when: string;
  references: string[]; files: string[]; depends_on: string[]; history: string[]; receipts: Receipt[];
  on_board?: boolean; inherits_from?: string[]; from_drawer?: string;
};
/** Sobre de GET /api/view/task: la tarjeta/detalle más la revision (ETag) que guarda advance. */
export type TaskView = {task: TaskDetail; revision: string; next?: NextView; errors?: ViewError[]};
/** Respuesta de GET /api/desks: el registro de desks y cuál es el de `--root`. */
export type Desks = {desks: {id: string; path: string; default?: boolean}[]; default: string | null; registry?: string; errors: ViewError[]};
/** Respuesta de GET /api/config: bases externas (Workbench e Inspect) configurables por entorno. */
export type UiConfig = {workbench_url: string; inspect_url: string};
export type Note = {
  id: string; kind: string; title: string; sender: string; date: string; status: string; acknowledged: boolean; body: string;
  revision?: string; target?: string | null; path?: string; acknowledged_by?: string | null; acknowledged_at?: string | null;
};
export type DrawerItem = {id: string; markdown: string; path?: string; title?: string; status?: string | null; excerpt?: string[]; command?: string};
export type Worker = {pane: string; kind: string; name: string; status: string; cwd: string; title: string};
export type Run = {task_id: string; mode?: string | null; run_dir?: string | null; commit?: string | null; run_id?: string | null; on_board?: boolean};
/** Sobre de GET /api/view/agents: workers vivos de Herdr (null si Herdr no responde) y corridas del índice. */
export type Agents = {
  workers: Worker[] | null; workers_error?: string | null; live_workers: number | null;
  runs: Run[]; runs_total: number; runs_limit: number;
  errors: {reference: string; cause: string}[];
};

export type Loaded<T> = {data?: T; error?: string; loading: boolean; reload: () => void};

/** POST JSON a serve.py; devuelve estado y cuerpo sin lanzar (el error de deskops va en body.error). */
export async function postJson(path: string, body: unknown): Promise<{status: number; body: unknown}> {
  try {
    const response = await fetch(path, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(body),
    });
    return {status: response.status, body: await response.json().catch(() => null)};
  } catch (e) {
    return {status: 0, body: {error: String(e)}};
  }
}

export function useView<T>(path: string | null): Loaded<T> {
  return useApi<T>(path === null ? null : `/api/view/${path}`);
}

export function useApi<T>(path: string | null): Loaded<T> {
  const [nonce, setNonce] = useState(0);
  const reload = () => setNonce(n => n + 1);
  const [state, setState] = useState<Loaded<T>>({loading: path !== null, reload});
  useEffect(() => {
    if (path === null) return;
    let alive = true;
    setState(s => ({...s, loading: true, reload}));
    fetch(path)
      .then(async r => {
        const body = await r.json();
        if (!alive) return;
        if (!r.ok || body.ok === false) setState(s => ({...s, loading: false, error: String(body.error?.message ?? body.error ?? r.status)}));
        else setState(s => ({...s, loading: false, data: body as T}));
      })
      .catch(e => alive && setState(s => ({...s, loading: false, error: String(e)})));
    return () => {
      alive = false;
    };
  }, [path, nonce]);
  return {...state, reload};
}
