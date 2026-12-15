/**
 * Cliente de datos del editor de grafo: la única vía por la que lee.
 *
 * Forma compatible con `SldbClient` de sldb (`surface/src/core/client.ts`):
 * las tres formas ya coinciden con `GraphDocument`/`ResolvedNotationView`
 * de su contrato, así que una anfitriona puede pasar su cliente de sldb
 * (con `evaluateView` añadido, que sldb todavía no expone) o el adaptador
 * local de abajo, sin que el editor sepa cuál. Este módulo no importa el
 * paquete de sldb: la interfaz es estructural.
 */

/** Documento del store, tal como lo devuelve `GET /graph` de sldb. */
export interface GraphDocument {
  id: string;
  model_name: string;
  payload: Record<string, unknown>;
}

export interface GraphDataClient {
  /** Catálogo completo de documentos (`SpecDoc`/`ViewDoc` incluidos). */
  documents(): Promise<GraphDocument[]>;
  /** Vista de notación resuelta para un spec (`ResolvedNotationView`). */
  notationView(spec: string): Promise<unknown>;
  /**
   * Vista evaluada en crudo para una ref `ViewDoc:`; el lienzo la adapta a
   * la forma de `notationView` (`viewAsNotation`). Opcional porque el
   * `SldbClient` de sldb todavía no la ofrece (§5.1 del diseño G-A).
   */
  evaluateView?(ref: string): Promise<unknown>;
}

/** Nombre con el que el esqueleto de `GraphEditor` ya exponía esta interfaz. */
export type GraphEditorClient = GraphDataClient;

/** Función `request(path, init?)` ya resuelta de graph_ui (`shell/api.js`). */
export type GraphRequest = (path: string, init?: RequestInit) => Promise<any>;

type FetchLike = (input: string, init?: RequestInit) => Promise<Response>;

function errorMessage(body: unknown, status: number): string {
  if (body && typeof body === 'object' && 'error' in body && typeof body.error === 'string') {
    return body.error;
  }
  return `SLDB respondió ${status}`;
}

/**
 * Adaptador local sobre las rutas `/api/*` que hoy usa mindmap:
 * `GET /api/graph` (documentos), `GET /api/notation/view?spec=` (vista) y
 * `GET /api/views/evaluate?view=` (ViewDoc evaluada, en crudo).
 *
 * Acepta el `request` de graph_ui (`createRequest(baseUrl)`, que ya trae
 * timeout y adjunta `error.body`) o una base URL —con `fetch` inyectable
 * para tests—, igual que `createHttpClient` de sldb.
 */
export function createLocalGraphClient(
  requestOrBase?: GraphRequest | string,
  fetchImpl: FetchLike = (input, init) => fetch(input, init),
): GraphDataClient {
  const request: GraphRequest =
    typeof requestOrBase === 'function'
      ? requestOrBase
      : async (path: string, init?: RequestInit) => {
          const base = (typeof requestOrBase === 'string' ? requestOrBase : '').replace(/\/+$/, '');
          const response = await fetchImpl(`${base}${path}`, init);
          const body: unknown = await response.json().catch(() => null);
          if (!response.ok) {
            const error = new Error(errorMessage(body, response.status)) as Error & {body?: unknown};
            error.body = body;
            throw error;
          }
          return body;
        };

  return {
    documents: async () => (await request('/api/graph')).documents,
    notationView: (spec) => request(`/api/notation/view?spec=${encodeURIComponent(spec)}`),
    evaluateView: (ref) => request(`/api/views/evaluate?view=${encodeURIComponent(ref)}`),
  };
}
