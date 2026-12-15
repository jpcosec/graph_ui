/**
 * Cliente runtime del editor sobre `@sldb/surface-core`: envuelve su
 * `createHttpClient` (contra un `sldb serve`) en el subconjunto que pide
 * el editor. Vive separado de `./client` porque ese módulo se importa
 * desde Node sin bundler y solo debe cargar tipos de surface-core.
 */
import {createHttpClient} from '@sldb/surface-core';
import type {GraphEditorClient} from './client';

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

export {createHttpClient};
