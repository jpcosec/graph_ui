/** Cliente único de datos del editor: única vía por la que lee/escribe (tarea siguiente). */
export interface GraphEditorClient {
  documents(): Promise<{id: string; model_name: string; payload: Record<string, unknown>}[]>;
  notationView(spec: string): Promise<unknown>;
  evaluateView(ref: string): Promise<unknown>;
}

/** Selección anunciada a la anfitriona. */
export interface GraphSelection {
  nodeId: string;
  doc: string;
  refs: string[];
}

/** Pedido de enfocar un nodo, de la anfitriona al editor. */
export interface FocusRequest {
  nodeId: string;
  nonce: number;
}

export interface GraphEditorProps {
  /** Cliente único de la API: el editor no hace fetch propio. */
  client: GraphEditorClient;
  /** Puente claro/oscuro para el esqueleto; el tema manda por <Theme> de la anfitriona. */
  theme?: 'light' | 'dark';
  /** Se llama con la selección del usuario, o null al limpiar. */
  onSelectionChange?: (sel: GraphSelection | null) => void;
  /** Pedido de enfocar un nodo; nonce distingue pedidos repetidos al mismo nodo. */
  focusRequest?: FocusRequest | null;
}

/**
 * Editor de grafo de graph_ui (esqueleto): todavía sin dibujar nada.
 * Solo fija la superficie de props y un contenedor tokenizado.
 */
export function GraphEditor({theme, focusRequest}: GraphEditorProps) {
  return (
    <div
      className="graph-editor"
      data-testid="graph-editor"
      data-theme={theme}
      data-focus-node={focusRequest?.nodeId}
      data-focus-nonce={focusRequest?.nonce}
      style={{
        backgroundColor: 'var(--color-background-card)',
        color: 'var(--color-text-primary)',
        border: '1px solid var(--color-border)',
        borderRadius: 'var(--radius-md, 6px)',
        minHeight: 240,
        height: '100%',
        padding: 16,
      }}
    >
      GraphEditor (esqueleto): sin dibujo todavía.
    </div>
  );
}
