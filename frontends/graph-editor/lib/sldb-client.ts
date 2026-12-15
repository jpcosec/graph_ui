/**
 * Cliente runtime del editor sobre `@sldb/surface-core`: envuelve su
 * `createHttpClient` (contra un `sldb serve`) en el subconjunto que pide
 * el editor. Vive separado de `./client` porque ese módulo se importa
 * desde Node sin bundler y solo debe cargar tipos de surface-core.
 */
import {createHttpClient} from '@sldb/surface-core';
import type {ChangeVerdict as SldbChangeVerdict, ProposedChange, SldbClient} from '@sldb/surface-core';
import type {GraphEditorClient} from './client';
import type {ChangeVerdict, ChangesPort} from './saveFlow';

type FetchLike = (input: string, init?: RequestInit) => Promise<Response>;

/**
 * Crea el cliente del editor contra un `sldb serve` en `baseUrl`
 * (p. ej. `http://127.0.0.1:8085`). `fetchImpl` es inyectable para tests
 * y para demos sin servidor. Reexporta también el `SldbClient` completo
 * vía `createHttpClient` para anfitrionas que necesiten el resto.
 */
export function createSldbGraphClient(
  baseUrl: string,
  fetchImpl: FetchLike = (input, init) => fetch(input, init),
): GraphEditorClient {
  const client = createHttpClient(baseUrl, fetchImpl);
  return {
    documents: () => client.documents(),
    notationView: (spec) => client.notationView(spec),
    evaluateView: (ref) => client.evaluateView(ref),
  };
}

/** Subconjunto de `SldbClient` que el puerto de cambios necesita. */
export type SldbChangesClient = Pick<SldbClient, 'propose' | 'apply' | 'undo'>;

interface PendingProposal {
  plan?: ProposedChange[];
  version?: string | null;
}

/**
 * `ChangesPort` de `saveFlow` sobre el cliente de surface-core
 * (`POST /changes/propose|apply|undo` de `sldb serve`, veredicto común
 * `{status, reason, version}`). La máquina solo conoce el puerto; este
 * adaptador traduce entre los dos contratos:
 *
 * - `propose(changes)`: acepta un cambio suelto o una lista y devuelve el
 *   veredicto con `proposalId` = el `batch` que responde el servidor.
 *   Recuerda el `plan` y la `version` (huella del store) de esa propuesta.
 * - `apply(proposalId)`: reaplica el `plan` recordado pasando su `version`
 *   como `expectedStoreHash`; si el store cambió desde la propuesta,
 *   el servidor responde `conflict` (versión vieja). Un id no propuesto
 *   por este puerto se pasa tal cual, como `batch`.
 * - `undo(id)`: deshace con el `batch` que devolvió el `apply` aceptado
 *   (el del journal, no el de la propuesta); si no se aplicó por este
 *   puerto, `id` se pasa como `batch`.
 *
 * Un rechazo o conflicto del servidor llega como veredicto, no como
 * excepción (eso ya lo hace `createHttpClient`). Para usarlo desde el
 * navegador, el `sldb serve` debe admitir el origen de la demo:
 * `sldb serve --cors-origin <origen>` (repetible) o `cors_origins` en el
 * `store.yaml` del store.
 *
 * `source` es la base URL de un `sldb serve` (con `fetchImpl` inyectable)
 * o un cliente ya creado (`Pick<SldbClient, 'propose'|'apply'|'undo'>`,
 * p. ej. el de `createHttpClient`) para compartir conexión/estado.
 */
export function createSldbChangesPort(
  source: string | SldbChangesClient,
  fetchImpl: FetchLike = (input, init) => fetch(input, init),
): ChangesPort {
  const client: SldbChangesClient = typeof source === 'string' ? createHttpClient(source, fetchImpl) : source;
  const pending = new Map<string, PendingProposal>();
  const appliedBatch = new Map<string, string>();

  const toVerdict = (verdict: SldbChangeVerdict, proposalId?: string): ChangeVerdict => ({
    status: verdict.status,
    ...(verdict.reason ? {reason: verdict.reason} : {}),
    ...(verdict.version ? {version: verdict.version} : {}),
    ...(proposalId ? {proposalId} : {}),
  });

  return {
    async propose(changes) {
      const list = Array.isArray(changes)
        ? changes
        : changes && typeof changes === 'object'
          ? [changes]
          : changes;
      const verdict = await client.propose(list as ProposedChange[]);
      // proposalId: el batch de la propuesta; sin batch, la máquina usa la
      // versión como id, así que se recuerda el plan bajo ambas claves.
      const proposalId = verdict.batch ?? verdict.version ?? undefined;
      if (proposalId) pending.set(proposalId, {plan: verdict.plan, version: verdict.version});
      return toVerdict(verdict, proposalId);
    },
    async apply(proposalId) {
      const known = pending.get(proposalId);
      const verdict = known?.plan
        ? await client.apply(known.plan, known.version ?? undefined)
        : await client.apply(proposalId, known?.version ?? undefined);
      if (verdict.status === 'accepted' && verdict.batch) appliedBatch.set(proposalId, verdict.batch);
      return toVerdict(verdict);
    },
    async undo(id) {
      const batch = appliedBatch.get(id) ?? (id || undefined);
      const verdict = batch ? await client.undo({batch}) : await client.undo({steps: 1});
      if (verdict.status === 'accepted') appliedBatch.delete(id);
      return toVerdict(verdict);
    },
  };
}

export {createHttpClient};
