// Núcleo común del montaje embebido: mount/unmount sobre un descriptor de
// vista ya resuelto. Lo usan embed/view.js (resuelve el descriptor en el
// registro del shell) y embed/notation.js (el descriptor de notación,
// importado directamente para que ese panel no cargue las demás vistas).
// Lo que pone la anfitriona y las opciones están documentados en view.js.
import {createRoot} from 'react-dom/client';
import {html} from '../shared/html.js';
import {ViewContext, createViewContext, useViewContext} from '../shell/view-context.js';
import {SourceProvider, useSource} from '../source/source.js';
import {ShellDialogsProvider, useShellDialogs} from '../shell/dialogs.js';
import {SKINS} from '../shell/skin.js';
import {ConflictDialog} from '../dialogs/conflict-dialog.js';
import {ClassDialog} from '../dialogs/class-dialog.js';
import {CompilerDialog} from '../dialogs/compiler-dialog.js';

const linked = new Set();
function ensureStyles(viewContext, descriptor) {
  // Misma cascada que el shell (skins -> base -> vista), resuelta contra
  // baseUrl, una sola vez por URL aunque se monten varios paneles.
  const hrefs = [...SKINS.map(skin => `/skins/${skin}.css`), '/styles/base.css', ...(descriptor.styles || [])];
  for (const href of hrefs) {
    const url = viewContext.resolveUrl(href);
    if (linked.has(url) || document.querySelector(`link[data-embed-view][href="${url}"]`)) continue;
    linked.add(url);
    const link = document.createElement('link');
    link.rel = 'stylesheet';
    link.href = url;
    link.dataset.embedView = '';
    document.head.appendChild(link);
  }
}

// Los diálogos de shell, con la misma precedencia que shell.js
// (conflictos > importador > clases): sin esto, botones como «Importar»
// del mapa o «Editar» de Schema abrirían un diálogo que nadie renderiza.
function EmbedDialogs() {
  const kb = useSource();
  const dialogs = useShellDialogs();
  const {request} = useViewContext();
  const documents = kb.documents;
  if (documents.conflicts) return html`<${ConflictDialog} conflicts=${documents.conflicts} documents=${documents.working.documents} onClose=${() => documents.resolveConflicts('keep')} onReload=${() => documents.resolveConflicts('reload')}/>`;
  if (dialogs.current?.kind === 'compiler') return html`<${CompilerDialog} request=${request} onClose=${dialogs.close} onRefresh=${kb.reload}/>`;
  if (dialogs.current?.kind === 'classes') return html`<${ClassDialog} models=${kb.models.models} request=${request} initialModel=${dialogs.current.model} onClose=${dialogs.close} onRefresh=${kb.reload}/>`;
  return null;
}

const roots = new WeakMap();

function resolveSkin(theme, container) {
  return [theme, container.dataset.skin, document.documentElement.dataset.skin].find(skin => SKINS.includes(skin)) || 'light';
}
function storagePrefix(storageKey) {
  return typeof storageKey === 'string' && storageKey ? storageKey : 'kb';
}
function applyFlexColumn(container) {
  const prevDisplay = container.style.display, prevFlexDirection = container.style.flexDirection;
  if (getComputedStyle(container).display !== 'flex') { container.style.display = 'flex'; container.style.flexDirection = 'column'; }
  return {prevDisplay, prevFlexDirection};
}
export function mountDescriptor(container, descriptor, {baseUrl = '', spec, theme, storageKey = 'kb', navigate, onModalChange} = {}) {
  if (!container) throw new Error('mount: falta el contenedor donde montar la vista');
  if (!descriptor) throw new Error('mount: falta el descriptor de la vista a montar');
  if (roots.has(container)) unmount(container);
  const prefix = storagePrefix(storageKey);
  const skin = resolveSkin(theme, container);
  // Los tokens cuelgan de [data-skin]: alcanza con ponerlo en el contenedor y
  // se heredan a todo el panel; el <html> de la anfitriona queda intacto.
  const prevSkin = container.dataset.skin;
  container.dataset.skin = skin;
  const viewContext = createViewContext(baseUrl || '');
  ensureStyles(viewContext, descriptor);
  container.textContent = '';
  // Varias vistas llenan su contenedor como flex item (flex:1, igual que en
  // .view-outlet del shell): si el anfitrión pasa un div bloque con alto,
  // sin esto el lienzo quedaría colapsado.
  const {prevDisplay, prevFlexDirection} = applyFlexColumn(container);
  const root = createRoot(container);
  roots.set(container, {root, prevDisplay, prevFlexDirection, prevSkin});
  const View = descriptor.component;
  const nav = typeof navigate === 'function' ? navigate : () => {};
  root.render(
    html`<${ViewContext.Provider} value=${viewContext}><${SourceProvider} request=${viewContext.request} storageKey=${prefix}><${ShellDialogsProvider}><${View} skin=${skin} storageKey=${prefix} initialSpec=${spec || undefined} navigate=${nav} onModalChange=${onModalChange}/><${EmbedDialogs}/></${ShellDialogsProvider}></${SourceProvider}></${ViewContext.Provider}>`
  );
  return {unmount: () => unmount(container), view: descriptor};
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
