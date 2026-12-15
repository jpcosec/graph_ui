/** @type {import('@astryxdesign/cli/authoring').ComponentDoc} */
export default {
  type: 'component',
  name: 'GraphEditor',
  displayName: 'Graph Editor',
  import: '@graph-ui/graph-editor/components/GraphEditor',
  usage: {
    description:
      'Editor de grafo de graph_ui como paquete de integración de Astryx. Recibe el cliente único de la API, anuncia la selección y acepta un pedido de enfocar un nodo. El tema lo pone la anfitriona con <Theme> de Astryx. Las anclas pedidas por prop se marcan junto a su glifo sin tocar el contenido ni el SVG exportado.',
  },
  props: [
    {
      name: 'client',
      type: '{ documents(): Promise<{ id: string; model_name: string; payload: Record<string, unknown> }[]>; notationView(spec: string): Promise<unknown>; evaluateView?(ref: string): Promise<unknown> }',
      description: 'Cliente único de la API: el editor no hace fetch propio.',
      required: true,
    },
    {
      name: 'spec',
      type: 'string',
      description: 'Spec inicial a dibujar (SpecDoc:/ViewDoc:); el lienzo también la resuelve de la vista controlada.',
    },
    {
      name: 'view',
      type: 'unknown',
      description: 'Vista resuelta y controlada: dibuja sin pedirla al cliente (tests/demo).',
    },
    {
      name: 'storageKey',
      type: 'string',
      description: 'Aísla las claves de localStorage por instancia (spec elegida, minimapa).',
    },
    {
      name: 'onSelectionChange',
      type: '(sel: { nodeId: string; doc: string; refs: string[] } | null) => void',
      description: 'Se llama con la selección del usuario en un glifo, o null al limpiar.',
    },
    {
      name: 'anchors',
      type: '(string | { ref: string; status?: "intact" | "changed" | "lost" })[]',
      description: "Anclas de grafo a marcar junto a su glifo sin tocar el contenido: refs '<ruta del doc>#node/<id>' o '#edge/<id>', cada una con estado opcional.",
    },
    {
      name: 'focusRequest',
      type: '{ nodeId: string; nonce?: number } | null',
      description: 'Pedido de enfocar un nodo: el lienzo lo centra una vez por nonce.',
    },
  ],
};
