// Envoltorio del shell sobre el lienzo de notación del paquete del editor
// (frontends/graph-editor/lib/notation/notation-view.js, servido bajo
// /graph-editor/): el lienzo vive en el paquete y acepta sus datos por
// props; aquí solo se le pasan el `request`/`resolveUrl` del contexto de
// la vista y la faceta de documentos de la fuente, como hasta ahora.
import {ReactFlowProvider} from '@xyflow/react';
import {html} from '../../../shared/html.js';
import {useViewContext} from '../../../shell/view-context.js';
import {useSource} from '../../../source/source.js';
import {NotationCanvas} from '../../../../graph-editor/lib/notation/notation-view.js';

function NotationView(props) {
  const {request, resolveUrl} = useViewContext();
  const kb = useSource();
  return html`<${ReactFlowProvider}><${NotationCanvas} request=${request} resolveUrl=${resolveUrl} documents=${kb?.documents} ...${props}/></${ReactFlowProvider}>`;
}

export const notationView = {id: 'notation', facet: 'specs', label: '🧩 Specs', component: NotationView, shell: {primary: false, workers: 'collapsed'}, styles: ['/views/specs/notation/notation.css']};
