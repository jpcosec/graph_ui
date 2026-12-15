import {defineConfig} from 'vitest/config';
import {fileURLToPath} from 'node:url';

// El lienzo interno (NotationCanvas) vive en mindmap y resuelve sus paquetes
// por el importmap de aquella; en esta demo los mismos paquetes salen de
// node_modules del paquete, no de la raíz del repo.
const pkg = (name: string) => fileURLToPath(new URL(`./node_modules/${name}`, import.meta.url));

export default defineConfig({
  oxc: {jsx: {runtime: 'automatic'}},
  resolve: {
    alias: [
      {find: 'react-dom', replacement: pkg('react-dom')},
      {find: 'react', replacement: pkg('react')},
      {find: '@xyflow/react', replacement: pkg('@xyflow/react')},
      {find: 'htm', replacement: pkg('htm')},
      {find: 'lucide', replacement: pkg('lucide')},
      // El entry de elkjs pide `web-worker` (resuelve webpack); el lienzo
      // usa elk-api.js, que es el mismo constructor sin ese entry.
      {find: /^elkjs$/, replacement: pkg('elkjs/lib/elk-api.js')},
      {find: 'elkjs/lib/elk-api.js', replacement: pkg('elkjs/lib/elk-api.js')},
    ],
  },
  // La demo importa el fixture de tests/ (fuera de la raíz del paquete).
  server: {fs: {allow: ['../..']}},
  // La máquina de guardado se prueba en node, sin navegador.
  test: {environment: 'node', include: ['tests/**/*.test.ts']},
});
