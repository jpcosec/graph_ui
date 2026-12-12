// Punto de entrada embebible de la vista de notación (Specs): la monta en
// cualquier página con una llamada, sin el shell de mindmap.
//
//   import {mount, unmount} from '<baseUrl>/embed/notation.js';
//   mount(container, {baseUrl, spec, theme});
//
// Lo que pone la página anfitriona (no este módulo):
//   1. El importmap que hoy pone index.html de mindmap: react, react-dom
//      (+ react-dom/client), @xyflow/react, htm, elkjs y
//      elkjs/lib/elk-api.js, y lucide (lo carga notation-style.js al vuelo).
//      Sin ese importmap los bare specifiers de la vista no resuelven.
//   2. La hoja de estilos de @xyflow/react (dist/style.css de ese mismo
//      paquete): sin ella React Flow no posiciona nodos ni aristas. Como
//      index.html, se enlaza en el <head> de la página.
//   3. Un contenedor con tamaño (p. ej. height:100% dentro de un body a
//      pantalla completa): la vista ocupa el 100% de su contenedor.
//   4. Si baseUrl es otro origen, el servidor de graph_ui tiene que permitir
//      esa lectura (CORS): los módulos, las hojas y requests() salen hacia
//      baseUrl. En el mismo origen no hace falta nada de esto.
//
// mount inyecta las hojas propias de la vista (tokens de skin y notation.css)
// resueltas contra baseUrl, monta SourceProvider + la vista con
// request(baseUrl) — sin Shell, sin router y sin diálogos de shell — y deja
// el contenedor limpio con unmount(container) (o handle.unmount()).
//
// Opciones:
//   baseUrl  origen/prefijo del servidor de graph_ui ('' = mismo origen).
//   spec     SpecDoc (o ViewDoc) a mostrar al montar; sin él manda lo último
//            elegido en este navegador, como en el shell.
//   view     alias de spec: un ViewDoc a dibujar al montar.
//   theme    'light' | 'dark': se aplica como data-skin en el contenedor (los
//            tokens de skin cuelgan de cualquier elemento con data-skin, no
//            solo de <html>) y como colorMode de React Flow; sin él se respeta
//            el data-skin que ya tenga el contenedor o la página. Nunca se
//            toca el <html> de la anfitriona.
//   storageKey  prefijo de las claves de localStorage de esta instancia
//            (default 'kb', las claves de siempre de graph_ui:
//            kb-notation-spec, kb-notation-minimap, kb-projection…). Dos
//            paneles en la misma página pasan prefijos distintos para no
//            pisarse el spec elegido ni las demás preferencias.
//
// La vista es de solo lectura (nodesConnectable=false, sin diálogos de
// edición): montar no abre ninguna superficie de escritura.
import {createRoot} from 'react-dom/client';
import {html} from '../shared/html.js';
import {ViewContext, createViewContext} from '../shell/view-context.js';
import {SourceProvider} from '../source/source.js';
import {SKINS} from '../shell/skin.js';
import {notationView} from '../views/specs/notation/notation-view.js';

const linked = new Set();
function ensureStyles(viewContext) {
  // Mismas hojas que enlaza el shell: skins (tokens) y la propia de la vista,
  // resueltas contra baseUrl, una sola vez por URL aunque se monte dos veces.
  const hrefs = [...SKINS.map(skin => `/skins/${skin}.css`), ...(notationView.styles || [])];
  for (const href of hrefs) {
    const url = viewContext.resolveUrl(href);
    if (linked.has(url) || document.querySelector(`link[data-embed-notation][href="${url}"]`)) continue;
    linked.add(url);
    const link = document.createElement('link');
    link.rel = 'stylesheet';
    link.href = url;
    link.dataset.embedNotation = '';
    document.head.appendChild(link);
  }
}

const roots = new WeakMap();

export function mount(container, {baseUrl = '', spec, view, theme, storageKey = 'kb'} = {}) {
  if (!container) throw new Error('mount: falta el contenedor donde montar la vista de notación');
  if (roots.has(container)) unmount(container);
  const prefix = typeof storageKey === 'string' && storageKey ? storageKey : 'kb';
  const skin = SKINS.includes(theme) ? theme
    : (SKINS.includes(container.dataset.skin) ? container.dataset.skin
    : (SKINS.includes(document.documentElement.dataset.skin) ? document.documentElement.dataset.skin : 'light'));
  // Los tokens cuelgan de [data-skin]: alcanza con ponerlo en el contenedor y
  // se heredan a todo el panel; el <html> de la anfitriona queda intacto.
  const prevSkin = container.dataset.skin;
  container.dataset.skin = skin;
  const viewContext = createViewContext(baseUrl || '');
  ensureStyles(viewContext);
  container.textContent = '';
  // .notation llena su contenedor como flex item (flex:1, igual que en
  // .view-outlet del shell): si el anfitrión pasa un div bloque con alto,
  // sin esto el lienzo quedaría colapsado.
  const prevDisplay = container.style.display, prevFlexDirection = container.style.flexDirection;
  if (getComputedStyle(container).display !== 'flex') { container.style.display = 'flex'; container.style.flexDirection = 'column'; }
  const root = createRoot(container);
  roots.set(container, {root, prevDisplay, prevFlexDirection, prevSkin});
  root.render(
    html`<${ViewContext.Provider} value=${viewContext}><${SourceProvider} request=${viewContext.request} storageKey=${prefix}><${notationView.component} skin=${skin} storageKey=${prefix} initialSpec=${view || spec || undefined}/></${SourceProvider}></${ViewContext.Provider}>`
  );
  return {unmount: () => unmount(container)};
}

export function unmount(container) {
  const entry = container && roots.get(container);
  if (!entry) return;
  roots.delete(container);
  entry.root.unmount();
  container.textContent = '';
  container.style.display = entry.prevDisplay;
  container.style.flexDirection = entry.prevFlexDirection;
  if (entry.prevSkin === undefined) delete container.dataset.skin; else container.dataset.skin = entry.prevSkin;
}
