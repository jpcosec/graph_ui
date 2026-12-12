// Punto de entrada embebible genérico: monta cualquier vista registrada
// (shell/registry.js, VIEWS) en cualquier página con una llamada, sin el
// shell de mindmap. Es el camino común del que cuelga embed/notation.js.
//
//   import {mount, unmount} from '<baseUrl>/embed/view.js';
//   mount(container, {view: 'documents/map', baseUrl, theme});
//
// `view` es el id de la vista ('map', 'flow', 'tree', 'diagram',
// 'notation', 'deskops', 'node') o su ruta facet/id ('documents/map',
// 'workspace/node', …), igual que en el registro del shell. EMBED_VIEWS
// lista las rutas aceptadas. Una vista desconocida es un error de la
// anfitriona: mount() lanza en vez de caer en silencio a otra vista.
// El montaje en sí (proveedores, tema por contenedor, hojas, diálogos de
// shell, unmount) vive en embed/mount-core.js, compartido con notation.js.
//
// Lo que pone la página anfitriona (no este módulo), igual que en
// embed/notation.js:
//   1. El importmap que hoy pone index.html de mindmap: react, react-dom
//      (+ react-dom/client), @xyflow/react, htm, elkjs y
//      elkjs/lib/elk-api.js, dagre, lucide y markdown-it (lo usa la vista
//      workspace). Sin ese importmap los bare specifiers no resuelven.
//   2. La hoja de estilos de @xyflow/react (dist/style.css de ese mismo
//      paquete): sin ella React Flow no posiciona nodos ni aristas.
//   3. Un contenedor con tamaño (p. ej. height:100% dentro de un body a
//      pantalla completa): la vista ocupa el 100% de su contenedor.
//   4. Si baseUrl es otro origen, el servidor de graph_ui tiene que permitir
//      esa lectura (CORS): los módulos, las hojas y requests() salen hacia
//      baseUrl. En el mismo origen no hace falta nada de esto.
// Montar una vista inyecta además, una sola vez por URL, las hojas propias
// de graph_ui: skins (tokens), styles/base.css (las primitivas compartidas
// que usan los diálogos y vistas: botones, formularios, .state…) y la hoja
// de la vista. Son estilos globales de esta UI, no están scopeados al
// contenedor: la anfitriona lo asume al embeber (como asume el importmap).
//
// Opciones:
//   view     vista registrada a montar (default 'documents/map').
//   baseUrl  origen/prefijo del servidor de graph_ui ('' = mismo origen).
//   spec     solo notation: SpecDoc/ViewDoc a mostrar al montar (no se llama
//            `view` porque en este módulo `view` es la vista registrada).
//   theme    'light' | 'dark': se aplica como data-skin en el contenedor
//            (los tokens de skin cuelgan de cualquier elemento con
//            data-skin, no solo de <html>) y como colorMode de React Flow;
//            sin él se respeta el data-skin que ya tenga el contenedor o la
//            página. Nunca se toca el <html> de la anfitriona.
//   storageKey  prefijo de las claves de localStorage de esta instancia
//            (default 'kb', las claves de siempre de graph_ui). Dos paneles
//            en la misma página pasan prefijos distintos para no pisarse.
//   navigate callback opcional (ruta destino) => void: solo lo usa la vista
//            draft/tree al convertir («/documents/map»). Por defecto es un
//            no-op: el panel embebido no reescribe la URL de la anfitriona.
//   onModalChange callback opcional (bool) => void: avisa si la vista abrió
//            uno de sus modales propios (lo que en el shell apaga el Ctrl+S).
//
// Sin Shell: no hay topbar, router ni panel de workers. El <html> de la
// anfitriona queda intacto y unmount(container) deja el contenedor limpio.
import {VIEWS} from '../shell/registry.js';
import {mountDescriptor, unmount} from './mount-core.js';

export const EMBED_VIEWS = VIEWS.map(v => `/${v.facet}/${v.id}`);

// Descriptor registrado para `view`: acepta el id ('map'), la ruta con o
// sin barra inicial ('documents/map', '/documents/map').
export function embedViewById(view) {
  if (typeof view !== 'string' || !view.trim()) return null;
  const wanted = view.trim().replace(/^\/+|\/+$/g, '');
  return VIEWS.find(v => v.id === wanted || `${v.facet}/${v.id}` === wanted) || null;
}

export function mount(container, {view = 'documents/map', ...options} = {}) {
  if (!container) throw new Error('mount: falta el contenedor donde montar la vista');
  const descriptor = embedViewById(view);
  if (!descriptor) throw new Error(`mount: vista desconocida "${view}"; vistas embebibles: ${EMBED_VIEWS.join(', ')}`);
  return mountDescriptor(container, descriptor, options);
}

export {unmount};
