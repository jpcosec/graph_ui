import {defineConfig} from 'vite';

export default defineConfig({
  oxc: {jsx: {runtime: 'automatic'}},
  // La demo importa el fixture de tests/ (fuera de la raíz del paquete).
  server: {fs: {allow: ['../..']}},
});
