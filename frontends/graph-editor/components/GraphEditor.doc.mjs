/** @type {import('@astryxdesign/cli/authoring').ComponentDoc} */
export default {
  type: 'component',
  name: 'GraphEditor',
  displayName: 'Graph Editor',
  import: '@graph-ui/graph-editor/components/GraphEditor',
  usage: {
    description:
      'Editor de grafo de graph_ui como paquete de integración de Astryx. Recibe el cliente único de la API, anuncia la selección y acepta un pedido de enfocar un nodo. Esqueleto: todavía sin dibujar.',
  },
  props: [
    {
      name: 'client',
      type: '{ documents(): Promise<{ id: string; model_name: string; payload: Record<string, unknown> }[]>; notationView(spec: string): Promise<unknown>; evaluateView?(ref: string): Promise<unknown> }',
      description: 'Cliente único de la API: el editor no hace fetch propio.',
      required: true,
    },
    {
      name: 'theme',
      type: "'light' | 'dark'",
      description: 'Puente claro/oscuro para el esqueleto; el tema manda por <Theme> de la anfitriona.',
    },
    {
      name: 'onSelectionChange',
      type: '(sel: { nodeId: string; doc: string; refs: string[] } | null) => void',
      description: 'Se llama con la selección del usuario, o null al limpiar.',
    },
    {
      name: 'focusRequest',
      type: '{ nodeId: string; nonce: number } | null',
      description: 'Pedido de enfocar un nodo; nonce distingue pedidos repetidos al mismo nodo.',
    },
  ],
};
