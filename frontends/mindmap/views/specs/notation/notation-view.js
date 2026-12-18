// Envoltorio del shell sobre el lienzo de notación del paquete del editor
// (frontends/graph-editor/lib/notation/notation-view.js, servido bajo
// /graph-editor/): el lienzo vive en el paquete y acepta sus datos por
// props; aquí solo se le pasan el `request`/`resolveUrl` del contexto de
// la vista y la faceta de documentos de la fuente, como hasta ahora.
import {useMemo} from 'react';
import {ReactFlowProvider} from '@xyflow/react';
import {html} from '../../../shared/html.js';
import {useViewContext} from '../../../shell/view-context.js';
import {useSource} from '../../../source/source.js';
import {NotationCanvas} from '../../../../graph-editor/lib/notation/notation-view.js';

// Edición del documento de un nodo, desde el lienzo: la misma ruta que la edición de campos del
// workspace (POST /api/workspace/field, que escribe por sldb.api.apply_batch con guarda de
// versión); la revisión es la `file_revision` con que se abrió el documento (GET /api/workspace/node, `context.file_revision`).
const JSON_POST = {method: 'POST', headers: {'Content-Type': 'application/json'}};
const documentEditor = request => ({
  revision: async doc => (await request(`/api/workspace/node?id=${encodeURIComponent(doc)}`)).context.file_revision,
  save: async (doc, fieldPath, value, revision) => {
    const result = await request('/api/workspace/field', {...JSON_POST, body: JSON.stringify({id: doc, field_path: fieldPath, value, revision})});
    return {revision: result.revision || result.content_hash || ''};
  },
});

// Anotaciones: las rutas del workspace que llaman a sldb.api.create_annotation / list_annotations.
const annotationsOf = request => ({
  list: async target => (await request(`/api/workspace/annotations?target=${encodeURIComponent(target)}`)).annotations,
  create: (target, body) => request('/api/workspace/annotation', {...JSON_POST, body: JSON.stringify({target, body})}),
});

function NotationView(props) {
  const {request, resolveUrl} = useViewContext();
  const kb = useSource();
  const editor = useMemo(() => documentEditor(request), [request]);
  const annotator = useMemo(() => annotationsOf(request), [request]);
  return html`<${ReactFlowProvider}><${NotationCanvas} request=${request} resolveUrl=${resolveUrl} documents=${kb?.documents} editor=${editor} annotator=${annotator} ...${props}/></${ReactFlowProvider}>`;
}

export const notationView = {id: 'notation', facet: 'specs', label: '🧩 Specs', component: NotationView, shell: {primary: false, workers: 'collapsed'}, styles: ['/views/specs/notation/notation.css']};
