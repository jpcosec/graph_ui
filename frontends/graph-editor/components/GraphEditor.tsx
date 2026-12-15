import '@xyflow/react/dist/style.css';
import './GraphEditor.css';
import {ReactFlowProvider} from '@xyflow/react';
import type {ComponentType} from 'react';
import type {GraphEditorClient} from '../lib/client';

/** Cliente único de datos del editor: vive en `lib/client.ts` y se reexporta aquí. */
export type {GraphEditorClient} from '../lib/client';

import {anchorMarkers} from '../lib/anchors';
import type {GraphAnchorInput} from '../lib/anchors';

/** Anclas pedidas por prop: viven en `lib/anchors.ts` y se reexportan aquí. */
export type {AnchorStatus, GraphAnchorInput} from '../lib/anchors';

// El lienzo interno es NotationCanvas (el motor de la vista de notación de
// mindmap, que acepta sus datos por props desde la tarea de la costura de
// cliente): dibuja con él sin cambiar nada de mindmap. Sin tipos propios:
// se consume tal cual por props.
// @ts-ignore -- módulo .js (htm) de mindmap, sin tipos
import {NotationCanvas as NotationCanvasImpl} from '../../mindmap/views/specs/notation/notation-view.js';

const NotationCanvas = NotationCanvasImpl as unknown as ComponentType<Record<string, unknown>>;

/** Selección anunciada a la anfitriona. */
export interface GraphSelection {
  nodeId: string;
  doc: string;
  refs: string[];
}

/** Pedido de enfocar un nodo, de la anfitriona al editor. */
export interface FocusRequest {
  nodeId: string;
  /** Distingue pedidos repetidos al mismo nodo; opcional. */
  nonce?: number;
}

export interface GraphEditorProps {
  /** Cliente único de la API: el editor no hace fetch propio. */
  client: GraphEditorClient;
  /** Spec inicial a dibujar (`SpecDoc:`/`ViewDoc:`); el lienzo también la resuelve de la vista controlada. */
  spec?: string;
  /** Vista resuelta y controlada: dibuja sin pedirla al cliente (tests/demo). */
  view?: unknown;
  /** Aísla las claves de localStorage por instancia (spec elegida, minimapa). */
  storageKey?: string;
  /** Se llama con la selección del usuario en un glifo, o null al limpiar. */
  onSelectionChange?: (sel: GraphSelection | null) => void;
  /** Pedido de enfocar un nodo: el lienzo lo centra una vez por nonce. */
  focusRequest?: FocusRequest | null;
  /**
   * Anclas de grafo a marcar junto a su glifo (contrato punto 5), sin tocar
   * el contenido: refs `'<ruta del doc>#node/<id>'` o `'#edge/<id>'`, cada
   * una con estado opcional intact/changed/lost. Las que no se entienden
   * no se dibujan. No salen en el SVG exportado.
   */
  anchors?: GraphAnchorInput[];
}

/**
 * Editor de grafo de graph_ui como paquete de integración de Astryx.
 *
 * El tema no es prop: lo da la anfitriona con `<Theme>` de Astryx y este
 * componente solo consume sus tokens (`GraphEditor.css`, sin temas
 * propios). Recibe los datos por el cliente único, anuncia la
 * selección con `onSelectionChange` y centra el nodo de `focusRequest`.
 */
export function GraphEditor({
  client,
  spec,
  view,
  storageKey,
  onSelectionChange,
  focusRequest,
  anchors,
}: GraphEditorProps) {
  const anchorMarks = anchorMarkers(anchors);
  return (
    <div
      className="graph-editor"
      data-testid="graph-editor"
      data-focus-node={focusRequest?.nodeId}
      data-focus-nonce={focusRequest?.nonce}
      data-anchor-count={anchorMarks.length || undefined}
    >
      <ReactFlowProvider>
        <NotationCanvas
          client={client}
          initialSpec={spec}
          view={view}
          storageKey={storageKey}
          onSelectionChange={onSelectionChange}
          focusRequest={focusRequest}
          anchors={anchorMarks.length ? anchorMarks : undefined}
        />
      </ReactFlowProvider>
    </div>
  );
}
