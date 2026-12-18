/**
 * `/api-doc` de los servidores falsos: el cliente de `@sldb/surface-core` descubre cada ruta
 * en el `hydra:ApiDocumentation` de `sldb serve` antes de pedirla, así que un falso también
 * lo responde, con las rutas que el editor usa.
 */
type FetchLike = (input: string, init?: RequestInit) => Promise<Response>;

const ROUTES: [method: string, path: string][] = [
  ['GET', '/graph'], ['GET', '/notations/view'], ['GET', '/views/projection/evaluate'],
  ['POST', '/changes/propose'], ['POST', '/changes/apply'], ['POST', '/changes/undo'],
];

function apiDoc(): unknown {
  const property = ROUTES.map(([method, path]) => ({
    'hydra:property': {
      '@type': 'hydra:Link',
      'hydra:title': path,
      'hydra:supportedOperation': [{'@type': 'hydra:Operation', 'hydra:method': method}],
    },
  }));
  return {'@type': 'hydra:ApiDocumentation', 'hydra:supportedClass': [{'hydra:supportedProperty': property}]};
}

/** Responde `/api-doc` y deja pasar lo demás al `fetch` falso, que así no ve esa llamada. */
export function withApiDoc(fetchImpl: FetchLike): FetchLike {
  return (input, init) =>
    String(input).endsWith('/api-doc')
      ? Promise.resolve(new Response(JSON.stringify(apiDoc()), {status: 200}))
      : fetchImpl(input, init);
}
