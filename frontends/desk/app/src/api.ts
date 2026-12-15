// Cliente mínimo de las vistas de deskops que sirve graph_ui/frontends/desk/serve.py.
import {useEffect, useState} from 'react';

export type Gate = {relation_type: string; target: string; holds: boolean; findings?: {code: string; what?: string}[]};
export type Evidence = {gate: string; state: 'holds' | 'pending' | 'failing'};
export type Card = {
  id: string; title: string; status: string; current_node: string; task_type: string; path: string;
  gates: Gate[]; gates_holding: number; gates_total: number;
  closeout: {ok: boolean; declared: string[]; evidence: Evidence[]};
  pills: {id: string; title: string; source: string}[]; atoms: {id: string; title: string}[];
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
};
export type Note = {id: string; kind: string; title: string; sender: string; date: string; status: string; acknowledged: boolean; body: string};
export type DrawerItem = {id: string; markdown: string; path?: string; title?: string};

export type Loaded<T> = {data?: T; error?: string; loading: boolean};

export function useView<T>(path: string | null): Loaded<T> {
  const [state, setState] = useState<Loaded<T>>({loading: path !== null});
  useEffect(() => {
    if (path === null) return;
    let alive = true;
    setState({loading: true});
    fetch(`/api/view/${path}`)
      .then(async r => {
        const body = await r.json();
        if (!alive) return;
        if (!r.ok || body.ok === false) setState({loading: false, error: String(body.error?.message ?? body.error ?? r.status)});
        else setState({loading: false, data: body as T});
      })
      .catch(e => alive && setState({loading: false, error: String(e)}));
    return () => {
      alive = false;
    };
  }, [path]);
  return state;
}
