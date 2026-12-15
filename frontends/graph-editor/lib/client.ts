/**
 * Cliente de datos del editor de grafo: la única vía por la que lee.
 *
 * El tipo contrato es el de `@sldb/surface-core` (sldb, `surface/src/core`):
 * `GraphEditorClient` es el subconjunto `documents`/`notationView`/
 * `evaluateView` de su `SldbClient`, con los tipos `GraphDocument`,
 * `ResolvedNotationView` y `EvaluatedView` de ese paquete. Una anfitriona
 * pasa el `createHttpClient` de surface-core (o el wrapper
 * `createSldbGraphClient` de `./sldb-client`) sin que el editor sepa cuál.
 *
 * Los imports de surface-core son solo de tipos (`import type`): este módulo
 * se carga también desde Node sin bundler (tests del área),
 * donde el paquete puede no estar instalado; el cliente runtime se crea en
 * `./sldb-client`, que sí importa el valor.
 *
 * Dependencia: `file:../../../../sldb/surface/packages/surface-core` en
 * `package.json` — el checkout hermano `sldb` junto a `UIs/graph_ui`, el
 * mismo layout relativo que ya usa CI para deskops. El paquete apunta a su
 * `dist/`, que no está versionado en sldb: hay que construirlo una vez con
 * `npm run build:core` en `sldb/surface` (probado contra sldb `f42382aaf`).
 * La CI de graph_ui no instala este paquete (solo otras superficies);
 * un job futuro que lo instale debe checkear sldb al lado y correr ese build.
 *
 * `createLocalGraphClient` queda como adaptador legado sobre las rutas
 * `/api/*` de graph_ui para anfitrionas que aún no tengan surface-core a
 * mano; la vía nueva es `createSldbGraphClient`.
 */
import type {EvaluatedView, GraphDocument, ResolvedNotationView, SldbClient} from '@sldb/surface-core';

/** Tipos del contrato de surface-core, reexportados para las anfitrionas. */
export type {EvaluatedView, GraphDocument, ResolvedNotationView};

/**
 * Cliente único del editor: el subconjunto de datos de `SldbClient`.
 * `evaluateView` ya no es opcional: surface-core lo expone
 * (`GET /views/projection/evaluate`, con `EvaluatedView`).
 */
export type GraphEditorClient = Pick<SldbClient, 'documents' | 'notationView' | 'evaluateView'>;

/** Alias histórico del mismo contrato. */
export type GraphDataClient = GraphEditorClient;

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
 * Adaptador local sobre las rutas `/api/*` de graph_ui:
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
): GraphEditorClient {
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
    documents: async () => (await request('/api/graph')).documents as GraphDocument[],
    notationView: (spec) => request(`/api/notation/view?spec=${encodeURIComponent(spec)}`) as Promise<ResolvedNotationView>,
    evaluateView: (ref) => request(`/api/views/evaluate?view=${encodeURIComponent(ref)}`) as Promise<EvaluatedView>,
  };
}
