import {createRoot} from 'react-dom/client';
import type {Root} from 'react-dom/client';
import {GraphEditor} from '../components/GraphEditor';
import type {GraphEditorProps} from '../components/GraphEditor';

/**
 * Montaje fino para anfitrionas sin React (contrato de editores, punto 1):
 * una llamada en un contenedor ajeno, igual que el mount de paneles embebidos.
 * El tema lo sigue poniendo la anfitriona (p. ej. envolviendo su árbol en
 * `<Theme>` de Astryx); `mount` solo crea la raíz y dibuja `GraphEditor`
 * con las props dadas. Para re-dibujar con props nuevas, `update(next)`.
 */
export type MountProps = GraphEditorProps;

export interface MountHandle {
  root: Root;
  unmount(): void;
  update(next: GraphEditorProps): void;
}

export function mount(container: HTMLElement, props: GraphEditorProps): MountHandle {
  const root = createRoot(container);
  root.render(<GraphEditor {...props} />);
  return {
    root,
    unmount: () => root.unmount(),
    update: (next: GraphEditorProps) => root.render(<GraphEditor {...next} />),
  };
}

export default mount;
