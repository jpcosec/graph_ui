// Punto de entrada embebible de la vista de notación (Specs): la monta en
// cualquier página con una llamada, sin el shell de mindmap.
//
//   import {mount, unmount} from '<baseUrl>/embed/notation.js';
//   mount(container, {baseUrl, spec, theme});
//
// Comparte el camino común de embed/view.js (request/baseUrl, tema por
// contenedor, storageKey por instancia, hojas inyectadas, diálogos de
// shell) vía embed/mount-core.js, pero importa solo el descriptor de
// notación: este panel no arrastra las demás vistas (p. ej. markdown-it
// del workspace) ni sus dependencias. Aquí solo queda la opción propia de
// la vista, `spec` (alias histórico: `view`, un ViewDoc a dibujar al
// montar). Lo que pone la página anfitriona (importmap, hoja de
// @xyflow/react, contenedor con tamaño, CORS si baseUrl es otro origen)
// está documentado en embed/view.js.
//
// La vista es de solo lectura (nodesConnectable=false, sin diálogos de
// edición): montar no abre ninguna superficie de escritura.
import {notationView} from '../views/specs/notation/notation-view.js';
import {mountDescriptor, unmount} from './mount-core.js';

export function mount(container, {baseUrl = '', spec, view, theme, storageKey = 'kb'} = {}) {
  return mountDescriptor(container, notationView, {baseUrl, spec: view || spec, theme, storageKey});
}

export {unmount};
