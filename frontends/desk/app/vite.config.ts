import {defineConfig} from 'vite';

// Los datos salen de graph_ui/frontends/desk/serve.py (contrato: deskops/docs/deskops-ui.md).
export default defineConfig({
  oxc: {jsx: {runtime: 'automatic'}},
  server: {proxy: {'/api': 'http://127.0.0.1:8091'}},
});
