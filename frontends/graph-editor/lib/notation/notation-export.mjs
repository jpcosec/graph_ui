// CLI del exportador (lo invoca serve.py en GET /api/notation/export): lee por
// stdin el payload de GET /api/notation/view y escribe por stdout el SVG, o el
// HTML autocontenido que lo envuelve (--format html). Sin ELK en el servidor los
// diagramas de grafo saldrían vacíos, así que ELK se busca en el elkjs vendorizado
// (vendor/elk.bundled.js, la misma versión 0.11.1 del worker y del importmap) y,
// si no, en un node_modules/elkjs; las secuencias, matrices y actividades con
// carriles no lo necesitan. La medida es la aproximada de notation-layout.mjs,
// la misma con la que se compara en las pruebas de node (sin canvas en el servidor).
import {readFileSync, existsSync} from 'node:fs';
import {pathToFileURL, fileURLToPath} from 'node:url';
import {exportSvg} from './notation-svg.mjs';
import {exportHtml} from './notation-html.mjs';

async function loadElk() {
  const dir = fileURLToPath(new URL('.', import.meta.url));
  const roots = [process.env.NOTATION_ELK_JS, new URL('../../../mindmap/vendor/elk.bundled.js', import.meta.url).href,
    `${dir}node_modules/elkjs/lib/elk.bundled.js`,
    `${dir}../../../../node_modules/elkjs/lib/elk.bundled.js`,
    `${dir}../../../../../../apps/review-workbench/node_modules/elkjs/lib/elk.bundled.js`]
    .filter(Boolean)
    .map(p => p.startsWith('file:') ? p : pathToFileURL(p).href);
  for (const href of roots) {
    if (!existsSync(fileURLToPath(href))) continue;
    const m = await import(href);
    return new (m.default?.default || m.default || m.ELK)();
  }
  return null;
}

const arg = name => { const i = process.argv.indexOf(name); return i >= 0 ? process.argv[i + 1] : null; };
const format = arg('--format') || 'svg';
if (!['svg', 'html'].includes(format)) { console.error(`formato desconocido: ${format} (svg|html)`); process.exit(2); }
const view = JSON.parse(readFileSync(0, 'utf8'));
const svg = await exportSvg(view, {elk: await loadElk(), skin: arg('--skin') || 'light',
  title: arg('--title') || undefined});
process.stdout.write(format === 'html'
  ? exportHtml(svg, {title: arg('--title') || view.title || null, spec: arg('--spec') || view.spec || null})
  : svg);
