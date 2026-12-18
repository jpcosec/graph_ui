import {useState, useEffect, useMemo, useRef} from 'react';
import {ReactFlow, Controls, MiniMap, Handle, Position, ViewportPortal, useReactFlow, useNodesInitialized, applyNodeChanges, BaseEdge, EdgeLabelRenderer, getSmoothStepPath} from '@xyflow/react';
import {html} from './html.js';
import {specCatalog, isViewRef, viewAsNotation, sceneFor, compartmentLine, LANE, TERMINALS, laneFitScale, specFromRoute, isNotationRoute, resolveSpecId, urlWithSpec, nodeDocumentLinks, documentHref} from './notation.mjs';
import {TERMINAL_MARKERS, laneHeads, laneDrawing, gridModel} from './notation-draw.mjs';
import {bestLayout, pathOf, POINT_SHAPES} from './notation-layout.mjs';
import {glyphVars, paletteInk, themed, innerVars, containerOutline} from './notation-style.mjs';
import {selectionFromFlowNodes, focusCenterFor, focusRequestKey} from './notation-selection.mjs';
import {GlyphIcon, ShapeOutline, NotationLegend, useIcons} from './notation-glyphs.js';
import {exportSvg} from './notation-svg.mjs';
import {exportHtml} from './notation-html.mjs';

// Vista genérica de notación: dibuja un spec del store tal como lo resuelve
// GET /api/notation/view (resolve_view de sldb.api.notations). Nada aquí distingue UML,
// statechart o secuencia: la forma viene del glifo y el trazo del link. El
// layout lo calcula ELK (notation-layout.mjs, jerárquico), nunca coordenadas del
// store: posiciones y plegado son estado de la superficie (contrato §7).
// Claves por instancia: el prefijo es `kb` en graph_ui (las claves de
// siempre) y el que pasa mount() en un panel embebido (storageKey), para que
// dos paneles en la misma página no se pisen el spec ni el minimapa.
const specKeyFor = prefix => `${prefix}-notation-spec`;
const minimapKeyFor = prefix => `${prefix}-notation-minimap`;
// MiniMap de React Flow: 200x150 abajo a la derecha, a 15 px del borde.
const MINIMAP = {width: 200, height: 150, margin: 15};
const FIT_PADDING = 0.03, FIT_MARGIN = 16;
const HANDLES = {TB: [Position.Top, Position.Bottom], BT: [Position.Bottom, Position.Top],
  LR: [Position.Left, Position.Right], RL: [Position.Right, Position.Left]};

let elkInstance = null;
// ELK en un worker (la página no se congela mientras calcula). El worker es un archivo vendorizado de graph_ui
// (vendor/elk-worker.min.js, elkjs 0.11.1), no del CDN; si no carga, ELK corre en el hilo principal.
const ELK_WORKER_URL = new URL('../../../vendor/elk-worker.min.js', import.meta.url).href;
async function mainThreadElk() { return new ((await import('elkjs')).default)(); }
const ELK_PROBE_MS = 4000;
async function workerElk() {
  const ELK = (await import('elkjs/lib/elk-api.js')).default;
  let fail; const failed = new Promise((_, reject) => { fail = reject; });
  const elk = new ELK({workerFactory: () => {
    const worker = new Worker(ELK_WORKER_URL);
    worker.addEventListener('error', (event) => fail(new Error(`elk worker: ${event.message || 'no carga'}`)));
    return worker;
  }});
  let timer;
  const timeout = new Promise((_, reject) => { timer = setTimeout(() => reject(new Error('elk worker: sin respuesta')), ELK_PROBE_MS); });
  try { // falla si el worker no carga (404, red abortada) o no responde: el llamador cae al hilo principal
    await Promise.race([elk.layout({id: 'probe', children: [{id: 'a', width: 1, height: 1}]}), failed, timeout]);
  } catch (error) { try { elk.terminateWorker(); } catch { /* ya caído */ } throw error; }
  finally { clearTimeout(timer); }
  return elk;
}
const elkReady = () => (elkInstance ||= (typeof Worker === 'undefined' ? mainThreadElk() : workerElk().catch(mainThreadElk)));

// Medida real del texto con la misma fuente que el lienzo: la caja crece con su rótulo (G4).
function canvasMeasure(element, weight = 600) {
  const ctx = document.createElement('canvas').getContext('2d');
  const family = getComputedStyle(element || document.body).fontFamily;
  const cache = new Map();
  return (text, size) => {
    const key = size + '\u0000' + text;
    if (!cache.has(key)) { ctx.font = `${weight} ${size}px ${family}`; cache.set(key, ctx.measureText(text || '').width); }
    return cache.get(key);
  };
}

// Layout ELK (notation-layout.mjs): el candidato que mejor cabe en el lienzo, en nodos y aristas de React Flow.
async function layoutGraph(scene, element) {
  // Se mide con la fuente real: si la web font aún no cargó, measureText daría el ancho de la de reemplazo.
  if (document.fonts?.ready) await document.fonts.ready;
  const box = element.getBoundingClientRect();
  const best = await bestLayout(await elkReady(), scene, {measure: canvasMeasure(element), canvas: {width: box.width, height: box.height}});
  if (!best) return {nodes: [], edges: []};
  const nodes = [...best.nodes].sort((a, b) => a.depth - b.depth).map(n => ({
    id: n.id, type: 'glyph', parentId: n.parent || undefined, zIndex: n.container ? 0 : 1,
    position: {x: n.x, y: n.y}, style: {width: n.width, height: n.height},
    data: {glyph: n.glyph, container: n.container, lines: n.lines, header: n.header, outside: n.outside, direction: best.direction, width: n.width, height: n.height}}));
  return {nodes, edges: best.edges, zoom: best.zoom, width: best.width, height: best.height, rings: best.rings || null, engine: best.engine || 'elk'};
}

// Cuerpo del glifo, sin handles: lo usan los nodos de React Flow y las
// cabeceras de carril (que no viven dentro de React Flow).
const lineList = lines => lines.map((line, i) => html`<span key=${i} className="glyph-line">${line}</span>`);

function glyphContent({g, point, text, label, compartments, container, header, outside, icons}) {
  if (point) return outside ? html`<span className="glyph-point-label" style=${{left: outside.x + 'px', top: outside.y + 'px', width: outside.width + 'px'}}>${lineList(outside.lines)}</span>` : '';
  if (g.shape === 'diamond') return html`<span className="glyph-diamond-label">${text}</span>`;
  return html`<header className="glyph-head" style=${container && header && header.x != null ? {position: 'absolute', left: header.x + 'px', top: header.y + 'px', width: header.width + 'px', height: header.height + 'px'} : undefined}>${g.keyword ? html`<small className="glyph-keyword">${g.keyword}</small>` : ''}<span className="glyph-title-row">${g.style?.icon ? html`<${GlyphIcon} icons=${icons} name=${g.style.icon}/>` : ''}${label}</span></header>
    ${compartments.map(c => html`<ul key=${c.path} className="glyph-compartment" data-path=${c.path}>${c.items.map((item, i) => html`<li key=${i}>${compartmentLine(item)}</li>`)}</ul>`)}`;
}

function glyphChrome({g, container, selected, header, size, skin, ink}) {
  // Estilo resuelto por sldb (§13): relleno, trazo, texto e ícono; sin estilo, el de siempre.
  const vars = {...glyphVars({...g.style, stroke_style: g.stroke_style || g.style?.stroke_style}, skin, ink), ...innerVars(g.shape)};
  // Un contenedor con forma de contorno (paquete UML) lo dibuja alrededor de toda su caja, con la pestaña
  // en la cabecera que le reservó el layout (containerOutline); estirar el contorno de 0..100 no sirve ahí.
  const frame = container && header && size ? containerOutline(g.shape, {width: size.width, height: size.height, header}) : null;
  return {vars, frame,
    className: 'glyph shape-' + g.shape + (container ? ' is-container' : '') + (selected ? ' selected' : '') + (g.style?.fill || g.style?.stroke ? ' is-styled' : ''),
    fn: g.function || '', fill: themed(g.style?.fill, skin) || '', stroke: themed(g.style?.stroke, skin) || '', icon: g.style?.icon || ''};
}

function glyphFrameView({frame, g}) {
  return frame ? html`<svg className="glyph-outline is-container-outline" viewBox=${frame.viewBox} preserveAspectRatio="none" aria-hidden="true"
      data-tab-width=${frame.tab.width} data-tab-height=${frame.tab.height}><path d=${frame.d} vectorEffect="non-scaling-stroke"/></svg>`
    : html`<${ShapeOutline} shape=${g.shape}/>`;
}

function Glyph({glyph: g, container, selected, children, style, lines, outside, header, size, skin, ink, icons}) {
  const point = POINT_SHAPES.includes(g.shape);
  const text = lines && lines.length ? lineList(lines) : g.label;
  const label = html`<span className=${'glyph-label' + (g.label_style ? ' is-' + g.label_style : '')}>${text}</span>`;
  const compartments = (g.compartments || []).filter(c => c.items && c.items.length);
  const chrome = glyphChrome({g, container, selected, header, size, skin, ink});
  return html`<div className=${chrome.className}
      style=${{...style, ...chrome.vars}} data-doc=${g.doc} data-glyph=${g.glyph} data-function=${chrome.fn} title=${g.doc}
      data-fill=${chrome.fill} data-stroke=${chrome.stroke} data-icon=${chrome.icon}>
    ${glyphFrameView({frame: chrome.frame, g})}
    ${children}
    ${(g.markers || []).map(m => html`<span key=${m.id} className=${'glyph-marker marker-' + m.shape} title=${m.id} data-marker=${m.id} data-anchor=${m.anchorRef || m.ref || undefined} data-anchor-status=${m.anchorStatus || m.status || undefined}></span>`)}
    ${glyphContent({g, point, text, label, compartments, container, header, outside, icons})}
  </div>`;
}
function GlyphNode({data, selected}) {
  const [inPos, outPos] = HANDLES[data.direction] || HANDLES.TB;
  const icons = useIcons([data.glyph.style?.icon]);
  return html`<${Glyph} glyph=${data.glyph} container=${data.container} selected=${selected} skin=${data.skin} ink=${data.ink} icons=${icons}
      lines=${data.container ? data.header?.lines : data.lines} outside=${data.outside} header=${data.container ? data.header : null}
      size=${data.width && data.height ? {width: data.width, height: data.height} : null}>
    <${Handle} type="target" position=${inPos}/><${Handle} type="source" position=${outPos}/>
  </${Glyph}>`;
}
const nodeTypes = {glyph: GlyphNode};

// Carriles: cabecera = glifo del participante, línea de vida vertical, un
// mensaje por fila en orden de `order`. Una autollamada es un bucle.
function LanesDiagram({scene, scale = 1}) {
  const {lanes, head, lifelineTop, width, height} = scene;
  const draw = laneDrawing(scene);
  const icons = useIcons(lanes.map(l => l.glyph.style?.icon));
  const heads = laneHeads(scene).map(l => html`<div key=${l.id} className="lane-head" data-lane=${l.id}
      style=${{left: l.left + 'px', top: l.top + 'px', width: l.width + 'px', height: l.height + 'px'}}>
    <${Glyph} glyph=${l.glyph} lines=${l.lines} icons=${icons}/></div>`);
  const band = (LANE.top + head + 6) * scale;
  // R11: «Ver todo» escala el diagrama al lienzo; la caja exterior ocupa lo que se ve escalado. Los
  // participantes van en una banda fija arriba: si los mensajes siguen con scroll, siguen a la vista.
  return html`<div className="notation-lanes-fit" data-scale=${scale} style=${{width: width * scale + 'px', height: height * scale + 'px'}}>
  <div className="lane-heads-band" style=${{height: band + 'px', marginBottom: -band + 'px', width: width * scale + 'px'}}>
    <div className="notation-lanes" style=${{width: width + 'px', height: (LANE.top + head + 6) + 'px', transform: `scale(${scale})`, transformOrigin: '0 0'}}>${heads}</div>
  </div>
  <div className="notation-lanes" style=${{width: width + 'px', height: height + 'px', transform: `scale(${scale})`, transformOrigin: '0 0'}}>
    <svg className="lanes-svg" width=${width} height=${height} aria-label="Mensajes">
      ${draw.lifelines.map(l => html`<line key=${l.id} className="lifeline" data-lifeline=${l.id} x1=${l.x} x2=${l.x} y1=${l.y1} y2=${l.y2}/>`)}
      ${draw.frames.map(f => html`<g key=${f.id} className="lane-frame" data-fragment=${f.id} data-orders=${f.orders.join(',')}>
        <rect x=${f.x} y=${f.y} width=${f.width} height=${f.height} className="frame-box"/>
        <path d=${f.tab} className="frame-tab"/>
        <text x=${f.title.x} y=${f.title.y} className="frame-label" data-operator=${f.operator}>${f.title.text}</text>
        ${f.guard ? html`<text x=${f.guard.x} y=${f.guard.y} className="frame-guard">${f.guard.text}</text>` : ''}
      </g>`)}
      ${draw.messages.map(m => html`<g key=${m.id} className="lane-message" data-link=${m.link} data-message=${m.id} data-order=${m.order} data-from=${m.from} data-to=${m.to} data-y=${m.y}>
          <path d=${m.path} className="message-line" strokeDasharray=${m.dash} markerEnd=${m.targetEnd ? `url(#nv-${m.targetEnd})` : undefined} markerStart=${m.sourceEnd ? `url(#nv-${m.sourceEnd})` : undefined}/>
          <text textAnchor=${m.anchor} className="message-label">${m.lines.map((t, i) => html`<tspan key=${i} x=${t.x} y=${t.y}>${t.text}</tspan>`)}</text>
        </g>`)}
    </svg>
  </div></div>`;
}

// Grilla: una tabla por vista; columnas = stages, filas = components
// (indentadas por anidado), celda marcada con su label. Una fila sin
// celdas en una vista se dibuja vacía, no se omite. El modelo es el de notation-draw.mjs.
function GridDiagram({scene}) {
  return html`<div className="notation-grids">${gridModel(scene).map(grid => html`<table key=${grid.view} className="notation-grid" data-view=${grid.view}>
    <caption>${grid.label}</caption>
    <thead><tr><th scope="col"></th>${grid.columns.map(c => html`<th key=${c.id} scope="col" data-col=${c.id}>${c.label}</th>`)}</tr></thead>
    <tbody>${grid.rows.map(r => html`<tr key=${r.id} data-row=${r.id}>
      <th scope="row" style=${{paddingLeft: (10 + r.depth * 16) + 'px'}} data-depth=${r.depth}>${r.label}</th>
      ${r.cells.map(c => html`<td key=${c.col} data-cell=${r.id + '|' + c.col} className=${c.filled ? 'is-filled' : ''} title=${c.title}>${c.filled ? html`<span className="cell-mark" aria-label=${c.title}>●</span>` : ''}</td>`)}
    </tr>`)}</tbody>
  </table>`)}</div>`;
}

// Terminales como <marker> SVG propios: React Flow solo trae flechas.
// orient=auto-start-reverse sirve el mismo marker para el origen.
const markerShape = m => (m.circle ? html`<circle ...${m.circle} className=${m.cls}/>`
  : html`<path d=${m.d} fill=${m.cls ? undefined : 'none'} className=${m.cls || undefined}/>`);
function TerminalDefs() {
  return html`<svg className="notation-defs" aria-hidden="true" width="0" height="0"><defs>
    ${TERMINALS.map(t => html`<marker key=${t} id=${'nv-' + t} className="notation-terminal" viewBox="0 0 12 12" refX="11" refY="6"
      markerWidth="14" markerHeight="14" markerUnits="userSpaceOnUse" orient="auto-start-reverse">${markerShape(TERMINAL_MARKERS[t])}</marker>`)}
  </defs></svg>`;
}

// Rótulo de extremo: junto al puerto, desplazado hacia fuera del nodo según
// el lado por el que sale la arista, para que no tape la punta.
const END_OFFSET = {[Position.Bottom]: [12, 14], [Position.Top]: [12, -14], [Position.Right]: [16, -10], [Position.Left]: [-16, -10]};
function endLabel(text, x, y, position, end, box, edge) {
  if (!text) return '';
  // R9: con la caja que le dio el layout (junto al extremo real, fuera del nodo); sin ella, el desvío de antes.
  if (box) return html`<div className="notation-end-label nodrag nopan" data-end=${end} data-edge=${edge}
    style=${{transform: `translate(${box.x}px, ${box.y}px)`, width: box.width + 'px', height: box.height + 'px'}}>${text}</div>`;
  const [dx, dy] = END_OFFSET[position] || [12, 14];
  return html`<div className="notation-end-label nodrag nopan" data-end=${end}
    style=${{transform: `translate(-50%, -50%) translate(${x + dx}px, ${y + dy}px)`}}>${text}</div>`;
}

// La arista sigue el recorrido ortogonal de ELK y su rótulo va en la caja que ELK le reservó (G5);
// sin recorrido (no debería pasar) cae a un escalón entre los puertos.
// Anclas pedidas por prop (contrato punto 5): marcas ya parseadas por la
// anfitriona (`lib/anchors.ts` de graph-editor vía GraphEditor), con la
// misma forma que un marker de la vista. Una de nodo cuelga de su glifo; una
// de arista va junto a su rótulo, sobre el mismo recorrido ya dibujado.
// Nada de esto entra a `sceneFor` ni al exportador: es superficie.
const anchorMarksForNode = (anchors, nodeId) => (anchors || []).filter(a => a.kind === 'node'
  && (a.targetId === nodeId || a.doc === nodeId));
const anchorMarksForEdge = (anchors, edge) => (anchors || []).filter(a => a.kind === 'edge'
  && (a.targetId === edge.id || a.doc === edge.id || a.targetId === edge.link || a.doc === edge.link));
function NotationEdge({id, source, target, sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition, style, markerEnd, markerStart, data}) {
  const routed = data?.points && data.points.length > 1;
  const [fallback] = routed ? [null] : getSmoothStepPath({sourceX, sourceY, sourcePosition, targetX, targetY, targetPosition});
  const ends = routed ? [data.points[0], data.points[data.points.length - 1]] : [{x: sourceX, y: sourceY}, {x: targetX, y: targetY}];
  return html`<g className="notation-edge-ends" data-source=${source} data-target=${target} data-link=${data?.link || ''}></g>
    <${BaseEdge} id=${id} path=${routed ? pathOf(data.points) : fallback} style=${style} markerEnd=${markerEnd} markerStart=${markerStart}/>
    <${EdgeLabelRenderer}>
      ${data?.labelBox ? html`<div className=${'notation-edge-label nodrag nopan' + (data.hovered ? ' is-hovered' : '')} data-edge=${id}
          onMouseEnter=${() => data.onHover?.(id)} onMouseLeave=${() => data.onHover?.(null)}
          style=${{transform: `translate(${data.labelBox.x}px, ${data.labelBox.y}px)`, width: data.labelBox.width + 'px'}}>${lineList(data.labelBox.lines)}</div>` : ''}
      ${(data?.anchorMarkers || []).map((m, i) => { const at = data?.labelBox || {x: (ends[0].x + ends[1].x) / 2, y: (ends[0].y + ends[1].y) / 2};
        return html`<div key=${m.id} className="notation-anchor-marker" data-anchor=${m.ref} style=${{transform: `translate(${at.x + i * 18}px, ${at.y}px)`}}><span className=${'glyph-marker marker-' + m.shape} title=${m.id} data-marker=${m.id} data-anchor=${m.ref} data-anchor-status=${m.status || undefined}></span></div>`; })}
      ${endLabel(data?.sourceLabel, ends[0].x, ends[0].y, sourcePosition, 'source', data?.sourceLabelBox, id)}
      ${endLabel(data?.targetLabel, ends[1].x, ends[1].y, targetPosition, 'target', data?.targetLabelBox, id)}
    </${EdgeLabelRenderer}>`;
}
const edgeTypes = {notation: NotationEdge};

// R7: pasar el mouse por una arista o por su rótulo la resalta y atenúa las demás, para seguir una
// línea dentro de un haz de paralelas (p. ej. varias «Service Connect»). Sin hover, manda la selección.
function edgesOf(edges, selected, hovered, setHovered, skin = 'light', anchors) {
  return edges.map(e => {
    const focus = hovered || null;
    const active = focus ? e.id === focus : selected && (e.source === selected || e.target === selected);
    const dimmed = focus ? e.id !== focus : selected && !active;
    return {id: e.id, source: e.source, target: e.target, type: 'notation',
      data: {relation: e.relation, link: e.link, sourceLabelBox: e.sourceLabelBox, targetLabelBox: e.targetLabelBox, sourceLabel: e.sourceLabel, targetLabel: e.targetLabel, points: e.points, labelBox: e.labelBox,
        anchorMarkers: anchorMarksForEdge(anchors, e),
        hovered: focus === e.id, onHover: setHovered}, className: 'notation-edge' + (focus === e.id ? ' is-hovered' : ''),
      markerEnd: e.targetEnd ? 'nv-' + e.targetEnd : undefined, markerStart: e.sourceEnd ? 'nv-' + e.sourceEnd : undefined,
      style: {stroke: focus === e.id ? 'var(--accent)' : themed(e.color, skin) || 'var(--edge)', strokeWidth: focus === e.id ? 2.8 : active ? 2.2 : 1.4, strokeDasharray: e.dash, opacity: dimmed ? .2 : 1}};
  });
}

// Panel del nodo seleccionado: lista los documentos que la vista resuelta trae en sus
// refs/atoms (cada uno abre su documento en el workspace; sin enlazados lo dice, no
// inventa ninguno) y, si la anfitriona pasa `editor`, deja editar ahí mismo el título y la
// descripción del documento del nodo. `editor.revision(doc)` da la revisión con que se
// abrió el documento y `editor.save(doc, campo, valor, revisión)` lo guarda en el store;
// un conflicto (409) o un rechazo se muestran en el panel y no se pierde lo escrito.
const EDITABLE_FIELDS = [['title', 'Título', 'notation-edit-title'], ['description', 'Descripción', 'notation-edit-description']];
function useNodeEditor(node, editor, onSaved) {
  const doc = node?.doc || '';
  const stored = {title: node?.title ?? node?.label ?? '', description: node?.description ?? node?.data?.description ?? ''};
  const [draft, setDraft] = useState(stored);
  const [revision, setRevision] = useState('');
  const [status, setStatus] = useState({kind: 'idle', message: ''});
  useEffect(() => {
    setDraft({title: node?.title ?? node?.label ?? '', description: node?.description ?? node?.data?.description ?? ''});
    setStatus({kind: 'idle', message: ''}); setRevision('');
    if (!editor || !doc) return undefined;
    let cancelled = false;
    editor.revision(doc).then(r => { if (!cancelled) setRevision(r); })
      .catch(e => { if (!cancelled) setStatus({kind: 'error', message: errorMessageOf(e, 'No se pudo abrir el documento para editar')}); });
    return () => { cancelled = true; };
  }, [doc, editor]);
  const save = async (field, value) => {
    setStatus({kind: 'saving', message: ''});
    try {
      const result = await editor.save(doc, field, value, revision);
      setRevision(result.revision || revision);
      setStatus({kind: 'saved', message: 'Guardado'});
      onSaved && onSaved(doc);
    } catch (e) {
      setStatus({kind: e.body?.estado === 'revision_obsoleta' ? 'conflict' : 'error', message: errorMessageOf(e, 'No se pudo guardar')});
    }
  };
  return {draft, setDraft, stored, revision, status, save};
}
// Anotaciones de un documento (el diagrama es su SpecDoc, un nodo su SpecNodeDoc): la lista que el
// store ya tiene y un campo para añadir otra. `annotator.list(target)` y
// `annotator.create(target, body)` los pone la anfitriona; sin `annotator` no se pinta nada.
function AnnotationsSection({target, annotator, testid}) {
  const [items, setItems] = useState(null);
  const [draft, setDraft] = useState('');
  const [status, setStatus] = useState({kind: 'idle', message: ''});
  useEffect(() => {
    setItems(null); setDraft(''); setStatus({kind: 'idle', message: ''});
    if (!annotator || !target) return undefined;
    let cancelled = false;
    annotator.list(target).then(list => { if (!cancelled) setItems(list); })
      .catch(e => { if (!cancelled) { setItems([]); setStatus({kind: 'error', message: errorMessageOf(e, 'No se pudieron leer las anotaciones')}); } });
    return () => { cancelled = true; };
  }, [target, annotator]);
  if (!annotator || !target) return '';
  const add = async e => {
    e.preventDefault();
    setStatus({kind: 'saving', message: ''});
    try {
      await annotator.create(target, draft);
      setItems(await annotator.list(target)); setDraft('');
      setStatus({kind: 'saved', message: 'Anotación guardada'});
    } catch (err) {
      setStatus({kind: 'error', message: errorMessageOf(err, 'No se pudo guardar la anotación')});
    }
  };
  return html`<section className="notation-annotations" data-testid=${testid} data-target=${target} data-count=${items ? items.length : ''}>
    <h4>Anotaciones${items ? ` (${items.length})` : ''}</h4>
    ${items && items.length ? html`<ul>${items.map(a => html`<li key=${a.id} data-testid="notation-annotation" data-annotation=${a.id}><span>${a.body}</span> <small>${a.creator}</small></li>`)}</ul>`
      : html`<p className="notation-annotations-empty">${items ? 'Sin anotaciones.' : 'Cargando…'}</p>`}
    <form className="notation-annotation-form" onSubmit=${add}>
      <textarea data-testid=${testid + '-text'} rows="2" aria-label="Nueva anotación" value=${draft} onInput=${e => setDraft(e.target.value)}></textarea>
      <button type="submit" data-testid=${testid + '-add'} disabled=${!draft.trim() || status.kind === 'saving'}>Anotar</button>
    </form>
    <span className="notation-annotation-status" role="status" data-testid=${testid + '-status'} data-status=${status.kind}>${status.message}</span>
  </section>`;
}

// Anotaciones del diagrama entero (su SpecDoc), desde un botón de la barra.
function DiagramAnnotations({current, annotator}) {
  const [open, setOpen] = useState(false);
  if (!annotator || !current) return '';
  return html`<div className="notation-diagram-annotations">
    <button type="button" data-testid="notation-diagram-annotations-toggle" aria-expanded=${open ? 'true' : 'false'} onClick=${() => setOpen(!open)}>Anotar el diagrama</button>
    ${open ? html`<${AnnotationsSection} target=${'SpecDoc:' + current} annotator=${annotator} testid="notation-diagram-annotations"/>` : ''}
  </div>`;
}

function NodeLinksPanel({node, resolveUrl, editor, onSaved, annotator}) {
  const state = useNodeEditor(node, editor, onSaved);
  if (!node) return '';
  const links = nodeDocumentLinks(node);
  const href = ref => resolveUrl ? resolveUrl(documentHref(ref)) : documentHref(ref);
  const {draft, setDraft, stored, revision, status, save} = state;
  const field = ([key, label, testid]) => html`<form key=${key} className="notation-edit-field" onSubmit=${e => { e.preventDefault(); save(key, draft[key]); }}>
      <label>${label} <input data-testid=${testid} data-field=${key} value=${draft[key]} disabled=${!revision}
        onInput=${e => setDraft({...draft, [key]: e.target.value})}/></label>
      <button type="submit" data-testid=${testid + '-save'} disabled=${!revision || status.kind === 'saving' || draft[key] === stored[key]}>Guardar</button>
    </form>`;
  return html`<aside className="notation-node-panel" aria-label="Documentos del nodo seleccionado" data-node=${node.doc || ''}>
    <strong>${node.label || node.title || node.doc}</strong>
    ${editor ? html`<div className="notation-edit" data-testid="notation-edit">${EDITABLE_FIELDS.map(field)}
      <span className="notation-edit-status" role="status" data-testid="notation-edit-status" data-status=${status.kind}>${status.message}</span></div>` : ''}
    ${links.length ? html`<ul>${links.map(l => html`<li key=${l.ref}><a href=${href(l.ref)} data-testid=${'notation-node-link-' + l.ref.replace(/[^A-Za-z0-9]+/g, '-').toLowerCase()} data-ref=${l.ref} data-kind=${l.kind}>${l.label}</a> <small>${l.kind === 'atom' ? 'atom' : 'ref'}</small></li>`)}</ul>`
      : html`<p>Sin refs ni atoms.</p>`}
    <${AnnotationsSection} target=${node.doc} annotator=${annotator} testid="notation-node-annotations"/>
  </aside>`;
}

function drawnBounds(el, base) {
  // Lo dibujado no es solo la caja del nodo: un glifo puede pintar fuera de ella (el marcador de un
  // estado va 26 px de flujo por arriba y a la izquierda de su caja). getNodesBounds solo mira las
  // cajas, así que el encuadre dejaba esos trazos pegados al borde; se unen también las cajas de
  // `.glyph` y sus hijos directos, pasadas a coordenadas de flujo con el transform vigente.
  const box = {x: base.x, y: base.y, right: base.x + base.width, bottom: base.y + base.height};
  const vp = el.querySelector('.react-flow__viewport'), canvas = el.getBoundingClientRect();
  const m = /translate\((-?[\d.]+)px,\s*(-?[\d.]+)px\) scale\((-?[\d.]+)\)/.exec(vp?.style.transform || '');
  if (!m) return {x: box.x, y: box.y, width: box.right - box.x, height: box.bottom - box.y};
  const [tx, ty, zoom] = m.slice(1).map(Number);
  if (!(zoom > 0)) return {x: box.x, y: box.y, width: box.right - box.x, height: box.bottom - box.y};
  for (const part of el.querySelectorAll('.react-flow__node .glyph, .react-flow__node .glyph > *')) {
    const r = part.getBoundingClientRect();
    const x = (r.left - canvas.left - tx) / zoom, y = (r.top - canvas.top - ty) / zoom;
    box.x = Math.min(box.x, x); box.y = Math.min(box.y, y);
    box.right = Math.max(box.right, x + r.width / zoom); box.bottom = Math.max(box.bottom, y + r.height / zoom);
  }
  return {x: box.x, y: box.y, width: box.right - box.x, height: box.bottom - box.y};
}

function fitViewportFor({extent, minimap, width, height, drawn}) {
  const x0 = Math.min(0, drawn.x), y0 = Math.min(0, drawn.y);
  const box = {x: x0, y: y0, width: Math.max(extent.width, drawn.x + drawn.width) - x0, height: Math.max(extent.height, drawn.y + drawn.height) - y0};
  // El margen es el mayor entre el relativo (FIT_PADDING) y el absoluto (FIT_MARGIN px por lado), no la suma.
  const usable = n => Math.min(n / (1 + FIT_PADDING), n - FIT_MARGIN * 2);
  const fit = (w, h) => Math.min(1.1, usable(w) / box.width, usable(h) / box.height);
  const place = (w, h, zoom) => ({x: (w - box.width * zoom) / 2 - box.x * zoom, y: (h - box.height * zoom) / 2 - box.y * zoom, zoom});
  if (!minimap) return place(width, height, fit(width, height));
  const beside = width - MINIMAP.width - MINIMAP.margin * 2, above = height - MINIMAP.height - MINIMAP.margin * 2;
  const [zoomBeside, zoomAbove] = [fit(beside, height), fit(width, above)];
  return zoomBeside >= zoomAbove ? place(beside, height, zoomBeside) : place(width, above, zoomAbove);
}

async function exportNotation(fmt, {view, exporting, setExporting, setExportError, canvasRef, scene, current, skin, documents}) {
  if (!view || exporting) return;
  setExporting(fmt); setExportError(null);
  try {
    const el = canvasRef.current, box = el?.getBoundingClientRect();
    const svg = await exportSvg(view, {elk: scene?.kind === 'graph' && !scene.lanes?.length ? await elkReady() : null,
      measure: canvasMeasure(el || document.body), canvas: box ? {width: box.width, height: box.height} : {width: 1200, height: 900},
      skin: skin || 'light', documents});
    const text = fmt === 'html' ? exportHtml(svg, {title: view.title, spec: current}) : svg;
    const url = URL.createObjectURL(new Blob([text], {type: fmt === 'html' ? 'text/html' : 'image/svg+xml'}));
    const a = document.createElement('a');
    a.href = url; a.download = `${String(current || 'notacion').replace(/[^A-Za-z0-9._-]+/g, '-')}.${fmt}`;
    document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url);
  } catch (error) { setExportError(error?.message || 'No se pudo exportar el spec'); }
  finally { setExporting(null); }
}

function notationCatalogView({catalog, current, view, skin, ink, choose}) {
  return html`<nav className="notation-catalog" aria-label="Specs del store">
      ${catalog.map(group => html`<section key=${group.category}><h3>${group.category}</h3><ul>
        ${group.specs.map(s => html`<li key=${s.id}><button type="button" data-testid=${'notation-spec-' + s.id.replace(/[^A-Za-z0-9]+/g, '-').toLowerCase()} className=${s.id === current ? 'active' : ''} aria-current=${s.id === current ? 'true' : undefined}
          title=${s.summary || s.title} data-spec=${s.id} data-kind=${s.kind} onClick=${() => choose(s.id)}><strong>${s.nav}</strong><small>${s.kind === 'view' ? 'vista' : s.diagramType}${s.notation ? '' : ' · sin notación'}</small></button></li>`)}
      </ul></section>`)}
      ${view?.legend ? html`<${NotationLegend} legend=${view.legend} nodes=${view.nodes || []} skin=${skin || 'light'} ink=${ink} notation=${view.notation}/>` : ''}
    </nav>`;
}

function notationBarView({view, current, scene, laneFit, setLaneFit, minimap, toggleMinimap, fitAll, exporting, exportMode, annotator}) {
  return html`<div className="notation-bar" role="toolbar" aria-label="Herramientas de la vista">
        <strong>${view ? view.title : current || 'Specs'}</strong>
        ${view ? html`<span className="notation-meta">${String(view.notation).replace(/^NotationDoc:/, '')} · ${view.nodes.length} elementos · ${view.links.length} relaciones</span>` : ''}
        ${scene?.kind === 'lanes' ? html`<button type="button" data-testid="notation-lanes-fit-view" aria-pressed=${laneFit ? 'true' : 'false'} onClick=${() => setLaneFit(true)}>⛶ Ver todo</button>
          <button type="button" data-testid="notation-actual-size" className="notation-actual-size" aria-pressed=${laneFit ? 'false' : 'true'} onClick=${() => setLaneFit(false)}>100 %</button>` : ''}
        ${!scene || scene.kind === 'graph' ? html`<button type="button" data-testid="notation-fit-view" onClick=${() => fitAll()}>⛶ Ver todo</button>
          <button type="button" data-testid="notation-minimap-toggle" className="notation-minimap-toggle" aria-pressed=${minimap ? 'true' : 'false'} onClick=${toggleMinimap}>${minimap ? 'Ocultar minimapa' : 'Minimapa'}</button>` : ''}
        ${view ? html`<button type="button" data-testid="notation-export-html" data-export="html" disabled=${exporting} onClick=${() => exportMode('html')}>Exportar HTML</button>
          <button type="button" data-testid="notation-export-svg" data-export="svg" disabled=${exporting} onClick=${() => exportMode('svg')}>Exportar SVG</button>` : ''}
        <${DiagramAnnotations} current=${current} annotator=${annotator}/>
      </div>`;
}

// Un sector de un anillo partido (0a/0b): su arco del círculo y su rótulo en el punto medio del arco.
function ringSectorView(ring, sector) {
  const p0 = {x: ring.x + ring.radius * Math.cos(sector.startAngle), y: ring.y + ring.radius * Math.sin(sector.startAngle)};
  const p1 = {x: ring.x + ring.radius * Math.cos(sector.endAngle), y: ring.y + ring.radius * Math.sin(sector.endAngle)};
  const large = (sector.endAngle - sector.startAngle) > Math.PI ? 1 : 0;
  const lx = ring.x + ring.radius * Math.cos(sector.midAngle), ly = ring.y + ring.radius * Math.sin(sector.midAngle);
  const d = `M${p0.x} ${p0.y} A${ring.radius} ${ring.radius} 0 ${large} 1 ${p1.x} ${p1.y}`;
  return html`<g key=${String(sector.value)} className="nv-ring" data-ring=${sector.value} data-sector=${sector.sector}><path d=${d} fill="none" stroke-dasharray="4 3"/><text x=${lx} y=${ly} text-anchor="middle">${sector.value}</text></g>`;
}
function ringView(ring) {
  if (ring.sectors && ring.sectors.length > 1) return ring.sectors.map(sector => ringSectorView(ring, sector));
  return html`<g key=${String(ring.value)} className="nv-ring" data-ring=${ring.value}><circle cx=${ring.x} cy=${ring.y} r=${ring.radius} fill="none" stroke-dasharray="4 3"/>${ring.label ? html`<text x=${ring.x} y=${ring.y - ring.radius + 16} text-anchor="middle">${ring.label}</text>` : ''}</g>`;
}
function ringsOverlay(ringsExtent) {
  if (!ringsExtent?.rings?.length) return '';
  return html`<${ViewportPortal}><svg className="notation-rings" width=${ringsExtent.width} height=${ringsExtent.height} viewBox=${`0 0 ${ringsExtent.width} ${ringsExtent.height}`} aria-hidden="true">
          ${ringsExtent.rings.filter(ring => ring.radius > 0).map(ringView)}
        </svg></${ViewportPortal}>`;
}
function graphCanvasView({styledNodes, flowEdges, selected, hoveredEdge, setHoveredEdge, minimap, skin, onNodesChange, ringsExtent, anchors}) {
  return html`<${ReactFlow} nodes=${styledNodes} edges=${edgesOf(flowEdges, selected, hoveredEdge, setHoveredEdge, skin || 'light', anchors)}
        onEdgeMouseEnter=${(_, edge) => setHoveredEdge(edge.id)} onEdgeMouseLeave=${() => setHoveredEdge(null)} nodeTypes=${nodeTypes} edgeTypes=${edgeTypes}
        onNodesChange=${onNodesChange}
        minZoom=${.08} maxZoom=${2} nodesConnectable=${false} deleteKeyCode=${null} colorMode=${skin || undefined}>
        ${ringsOverlay(ringsExtent)}
        <${Controls} showInteractive=${false}/>
        ${minimap ? html`<${MiniMap} pannable zoomable ariaLabel="Vista general del spec"/>` : ''}
      </${ReactFlow}>`;
}
function canvasStateView({current, documents, state, scene}) {
  if (!current && documents.status === 'error') return html`<div className="state" role="alert"><h2>No se pudo leer el store</h2><p>${documents.error}</p></div>`;
  if (!current) return html`<div className="state"><h2>Este store no tiene specs</h2><p>Sincroniza uno con <code>sldb notations sync --spec spec.yml --notation notacion.yml --store .sldb</code> (sldb ya no trae notaciones builtin: hay que pasar una).</p></div>`;
  if (state.phase === 'error') return html`<div className="state" role="alert"><h2>No se pudo dibujar ${current}</h2><p>${state.error}</p></div>`;
  if (state.phase === 'loading' || !scene) return html`<div className="state"><p>Resolviendo la notación…</p></div>`;
  return null;
}
function notationCanvasContent(props) {
  const stateView = canvasStateView(props);
  if (stateView) return stateView;
  const {scene, laneFit, laneScale} = props;
  if (scene.kind === 'lanes') return html`<div className=${'notation-scroll' + (laneFit ? ' is-fit' : '')}><${LanesDiagram} scene=${scene} scale=${laneScale}/></div>`;
  if (scene.kind === 'grid') return html`<div className="notation-scroll"><${GridDiagram} scene=${scene}/></div>`;
  return graphCanvasView(props);
}

function notationMainView(props) {
  const {view, exportError, scene, selected, resolveUrl, canvasRef, extent, current, documents, state, laneFit, laneScale, styledNodes, flowEdges, hoveredEdge, setHoveredEdge, minimap, skin, onNodesChange, anchors} = props;
  return html`<div className="notation-main">
      ${notationBarView(props)}
      ${exportError ? html`<div className="notation-notices" role="alert"><p>${exportError}</p></div>` : ''}
      ${scene && scene.notices.length ? html`<div className="notation-notices" role="status">${scene.notices.map(n => html`<p key=${n}>${n}</p>`)}</div>` : ''}
      ${selected ? html`<${NodeLinksPanel} node=${(view?.nodes || []).find(n => n.doc === selected)} resolveUrl=${resolveUrl} editor=${props.editor} onSaved=${props.onSaved} annotator=${props.annotator}/>` : ''}
      <div className="notation-canvas" ref=${canvasRef} data-layout=${extent?.engine || ''}>
        <${TerminalDefs}/>
        ${notationCanvasContent({current, documents, state, scene, laneFit, laneScale, styledNodes, flowEdges, selected, hoveredEdge, setHoveredEdge, minimap, skin, onNodesChange, ringsExtent: extent, anchors})}
      </div>
    </div>`;
}

// Lienzo interno exportado: acepta sus datos por props; el paquete no
// conoce a ninguna anfitriona (quien lo monta le pasa el cliente o el
// `request` de su shell, y la faceta de documentos si la tiene). Props:
// - `client`: {documents(), notationView(spec), evaluateView?(ref)} (lib/client.ts
//   del paquete); si viene, el catálogo y la vista salen de ahí y no hay
//   fetch propio a /api/*.
// - `request`: función `request(path)` de la anfitriona, solo si no hay
//   `client` (camino /api/* de siempre, resuelto por la anfitriona).
// - `documents`: arreglo de documentos del store (o la faceta documents
//   {status, error, working:{documents}} de la anfitriona); manda sobre
//   `client.documents()`.
// - `view`: vista resuelta ya cargada (controlado; no se pide al cliente).
// - `resolveUrl`: cómo abrir un documento enlazado.
// - `onSelectionChange(sel)`: avisa el clic en un glifo ({nodeId, doc, refs} o null).
// - `focusRequest {nodeId, nonce?}`: centra ese nodo (una vez por nonce).
// - `anchors`: marcas de ancla ya parseadas (lib/anchors.ts vía GraphEditor)
//   para nodos/aristas; se dibujan como markers junto al glifo o la arista.
// Sin `skin` el lienzo no pasa `colorMode` a React Flow: manda el tema de la
// anfitriona (GraphEditor/Astryx). Con `skin` todo sigue igual.
function errorMessageOf(error, fallback) {
  return error?.body?.error || error?.message || fallback;
}
function documentsFromProps(documentsProp) {
  const facetDocuments = !Array.isArray(documentsProp) && documentsProp?.working ? documentsProp : null;
  const propDocuments = Array.isArray(documentsProp) ? documentsProp : facetDocuments?.working?.documents;
  return {facetDocuments, propDocuments, hasPropDocuments: propDocuments != null};
}
function documentsStateFor({facetDocuments, propDocuments, clientDocuments, clientDocumentsError}) {
  if (facetDocuments) return facetDocuments;
  const status = clientDocumentsError ? 'error' : (propDocuments || clientDocuments ? 'ready' : 'loading');
  return {status, error: clientDocumentsError || ''};
}
function storedItem(key) {
  try { return localStorage.getItem(key); } catch { return null; }
}
function currentSpecFor(specIds, specId, controlledView) {
  return resolveSpecId(specIds, [specId]) || controlledView?.spec || (controlledView ? specId : null);
}
function useClientDocuments(client, hasPropDocuments) {
  const [clientDocuments, setClientDocuments] = useState(null);
  const [clientDocumentsError, setClientDocumentsError] = useState(null);
  useEffect(() => {
    if (!client || hasPropDocuments) return undefined;
    let cancelled = false;
    client.documents()
      .then(docs => { if (!cancelled) { setClientDocuments(docs || []); setClientDocumentsError(null); } })
      .catch(error => { if (!cancelled) setClientDocumentsError(errorMessageOf(error, 'No se pudo leer el store')); });
    return () => { cancelled = true; };
  }, [client, hasPropDocuments]);
  return {clientDocuments, clientDocumentsError};
}
function clientViewPromise(client, current) {
  return isViewRef(current) && client.evaluateView
    ? client.evaluateView(current).then(result => viewAsNotation(result, current))
    : client.notationView(current);
}
function requestViewPromise(request, current) {
  return isViewRef(current)
    ? request('/api/views/evaluate?view=' + encodeURIComponent(current)).then(result => viewAsNotation(result, current))
    : request('/api/notation/view?spec=' + encodeURIComponent(current));
}
// Un ViewDoc se evalúa en el servidor y se adapta a la forma del spec; el dibujo es el mismo.
// Con cliente por props la ruta sale de él (evaluateView crudo -> viewAsNotation);
// sin cliente, el `request('/api/*')` que pasa la anfitriona por prop.
function viewPromiseFor({client, request, current}) {
  if (client) return clientViewPromise(client, current);
  if (request) return requestViewPromise(request, current);
  return Promise.reject(new Error('El lienzo necesita un `client` o un `request` de la anfitriona'));
}
function useLoadedViewState(current, client, request, controlledView, reloadKey = 0) {
  const [state, setState] = useState({phase: 'idle', view: null, error: null});
  const loadedFor = useRef(null);
  useEffect(() => {
    if (!current) return undefined;
    if (controlledView) { setState({phase: 'ok', view: controlledView, error: null}); return undefined; }
    let cancelled = false;
    // Una recarga tras guardar conserva la vista previa hasta que llega la nueva.
    setState(s => (s.phase === 'ok' && loadedFor.current === current ? s : {phase: 'loading', view: null, error: null}));
    loadedFor.current = current;
    viewPromiseFor({client, request, current})
      .then(view => { if (!cancelled) setState({phase: 'ok', view, error: null}); })
      .catch(error => { if (!cancelled) setState({phase: 'error', view: null, error: errorMessageOf(error, 'No se pudo resolver el spec')}); });
    return () => { cancelled = true; };
  }, [current, client, controlledView, reloadKey]);
  return state;
}
function useSelectionEmission(flowNodes, state, selected, onSelectionChange) {
  const lastSelectionRef = useRef(undefined);
  useEffect(() => {
    const sel = selectionFromFlowNodes(flowNodes, state.view?.nodes);
    const key = sel ? sel.nodeId : null;
    if (lastSelectionRef.current === undefined) { lastSelectionRef.current = key; return; }
    if (lastSelectionRef.current === key) return;
    lastSelectionRef.current = key;
    onSelectionChange?.(sel);
  }, [selected, flowNodes, state.view, onSelectionChange]);
}
function useFocusRequest(flowNodes, focusRequest, setCenter) {
  const appliedFocusRef = useRef(null);
  const focusKey = focusRequestKey(focusRequest);
  useEffect(() => {
    if (!focusRequest?.nodeId || !focusKey || appliedFocusRef.current === focusKey) return;
    const target = focusCenterFor(flowNodes, focusRequest);
    if (!target) return; // el layout aún no llegó: se reintenta cuando los nodos estén
    appliedFocusRef.current = focusKey;
    setCenter(target.x, target.y, {duration: 250});
  }, [focusKey, focusRequest, flowNodes, setCenter]);
}
function styledFlowNodesFor(flowNodes, anchors, skin, ink) {
  return flowNodes.map(n => {
    const marks = anchorMarksForNode(anchors, n.id);
    const glyph = marks.length ? {...n.data.glyph, markers: [...(n.data.glyph?.markers || []), ...marks]} : n.data.glyph;
    return {...n, data: {...n.data, glyph, skin: skin || 'light', ink}};
  });
}
function laneScaleFor(scene, laneFit, canvasSize) {
  return scene?.kind === 'lanes' && laneFit && canvasSize ? laneFitScale(scene, canvasSize) : 1;
}

export function NotationCanvas({skin, initialSpec, spec: specProp, storageKey = 'kb', client, request, documents: documentsProp, view: controlledView, resolveUrl: resolveUrlProp, onSelectionChange, focusRequest, anchors, editor, annotator}) {
  const prefix = storageKey || 'kb';
  const STORAGE_KEY = specKeyFor(prefix), MINIMAP_KEY = minimapKeyFor(prefix);
  const resolveUrl = resolveUrlProp;
  const {facetDocuments, propDocuments, hasPropDocuments} = documentsFromProps(documentsProp);
  const {clientDocuments, clientDocumentsError} = useClientDocuments(client, hasPropDocuments);
  const workingDocuments = propDocuments ?? clientDocuments ?? [];
  const documents = documentsStateFor({facetDocuments, propDocuments, clientDocuments, clientDocumentsError});
  const catalog = useMemo(() => specCatalog(workingDocuments), [workingDocuments]);
  const specIds = catalog.flatMap(g => g.specs.map(s => s.id));
  // La dirección manda: /specs/notation?spec=<id> abre esa spec (enlazable en
  // una nota, exportable en lote). Sin parámetro —o embebida, donde la URL es
  // de la anfitriona— manda initialSpec (quien monta la vista, p. ej.
  // embed/notation.js) y luego lo último elegido en este navegador.
  const [specId, setSpecId] = useState(() => specFromRoute(location.pathname, location.search) || initialSpec || specProp || storedItem(STORAGE_KEY));
  const current = currentSpecFor(specIds, specId, controlledView);
  const [reloadKey, setReloadKey] = useState(0);
  const reselect = useRef(null);
  const state = useLoadedViewState(current, client, request, controlledView, reloadKey);
  const {fitView, setViewport, getNodes, getNodesBounds, setCenter} = useReactFlow();
  const nodesMeasured = useNodesInitialized();
  const [extent, setExtent] = useState(null);
  // R4: el minimapa es plegable (recordado; arranca plegado) y, si se muestra, «Ver todo» encuadra
  // el diagrama fuera de su esquina para que no tape nodos.
  const [minimap, setMinimap] = useState(() => storedItem(MINIMAP_KEY) === '1');
  const toggleMinimap = () => setMinimap(on => { try { localStorage.setItem(MINIMAP_KEY, on ? '0' : '1'); } catch {} return !on; });
  // «Ver todo» encuadra la caja entera del layout de ELK, rutas de aristas incluidas (fitView solo
  // mira los nodos y dejaba aristas fuera del lienzo).
  // Encuadra la caja del layout unida a las cajas YA medidas de los nodos (lo que React Flow dibujó,
  // si algo creció al renderizarse, y lo que el glifo pinta fuera de su caja), con un margen que
  // nunca baja de FIT_MARGIN px en pantalla para todo lo dibujado.
  const fitAll = (duration = 200) => {
    const el = canvasRef.current;
    if (!extent || !el) return fitView({padding: FIT_PADDING, maxZoom: 1.1, duration});
    const {width, height} = el.getBoundingClientRect();
    const measured = getNodes().length ? getNodesBounds(getNodes()) : {x: 0, y: 0, width: 0, height: 0};
    const drawn = drawnBounds(el, measured);
    return setViewport(fitViewportFor({extent, minimap, width, height, drawn}), {duration});
  };

  // R11: las secuencias se encuadran por escala (no viven en React Flow): «Ver todo» al abrir y a pedido.
  // Se miden con la fuente real (rótulos en peso normal) y su ancho de corte depende del lienzo.
  const [canvasSize, setCanvasSize] = useState(null);
  const [fontsReady, setFontsReady] = useState(() => !document.fonts || document.fonts.status === 'loaded');
  useEffect(() => { if (!fontsReady && document.fonts?.ready) document.fonts.ready.then(() => setFontsReady(true)); }, [fontsReady]);
  const isLanes = state.view?.layout?.kind === 'lanes';
  const laneCanvas = isLanes ? canvasSize : null;
  const scene = useMemo(() => (state.view ? sceneFor(state.view, {measure: canvasMeasure(document.body, 400), headMeasure: canvasMeasure(document.body), canvas: laneCanvas}) : null),
    [state.view, laneCanvas?.width, laneCanvas?.height, isLanes && fontsReady]);
  const [flowNodes, setFlowNodes] = useState([]);
  const [flowEdges, setFlowEdges] = useState([]);
  const canvasRef = useRef(null);
  useEffect(() => {
    let cancelled = false;
    setFlowNodes([]); setFlowEdges([]); setExtent(null);
    if (!scene || scene.kind !== 'graph' || !canvasRef.current) return;
    layoutGraph(scene, canvasRef.current).then(result => {
      if (!cancelled) { setFlowNodes(result.nodes.map(n => n.id === reselect.current ? {...n, selected: true} : n)); setFlowEdges(result.edges); setExtent({width: result.width, height: result.height, rings: result.rings, engine: result.engine}); }
    });
    return () => { cancelled = true; };
  }, [scene]);
  // Se vuelve a encuadrar cuando React Flow termina de medir los nodos (las cajas reales, no las del layout).
  useEffect(() => { const t = setTimeout(() => fitAll(), 60); return () => clearTimeout(t); }, [extent, minimap, nodesMeasured]);
  // Plegar o desplegar el panel de workers cambia el lienzo: se vuelve a encuadrar.
  useEffect(() => {
    const el = canvasRef.current;
    if (!el || typeof ResizeObserver === 'undefined') return undefined;
    let timer = null;
    const observer = new ResizeObserver(() => { clearTimeout(timer); timer = setTimeout(() => fitAll(0), 80); });
    observer.observe(el);
    return () => { clearTimeout(timer); observer.disconnect(); };
  }, [extent]);
  const [laneFit, setLaneFit] = useState(true);
  useEffect(() => { setLaneFit(true); }, [state.view]);
  useEffect(() => {
    const el = canvasRef.current;
    if (!el || typeof ResizeObserver === 'undefined') return undefined;
    const observer = new ResizeObserver(() => { const r = el.getBoundingClientRect(); setCanvasSize({width: r.width, height: r.height}); });
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  // El diagrama de carriles ya trae su margen (LANE.gap, LANE.top): encuadrado, ocupa el lienzo entero.
  const laneScale = laneScaleFor(scene, laneFit, canvasSize);
  const selected = flowNodes.find(n => n.selected)?.id || null;
  // Selección y foco hacia afuera (diseño G-A §4 tarea 4): la anfitriona que
  // monta el lienzo con estas props (GraphEditor) se entera del clic en un
  // glifo y puede pedir centrar un nodo; quien no pasa las props sigue
  // igual. Sin la emisión inicial: solo avisa cambios del usuario.
  useSelectionEmission(flowNodes, state, selected, onSelectionChange);
  useFocusRequest(flowNodes, focusRequest, setCenter);
  const ink = paletteInk(workingDocuments, state.view?.palette);
  const styledNodes = useMemo(() => styledFlowNodesFor(flowNodes, anchors, skin, ink), [flowNodes, skin, ink, anchors]);
  const [hoveredEdge, setHoveredEdge] = useState(null);
  const [exporting, setExporting] = useState(null);
  const [exportError, setExportError] = useState(null);

  // Cambiar de spec actualiza la dirección (con pushState: atrás/adelante
  // vuelven a cada spec), solo en la ruta de la vista: un panel embebido no
  // reescribe la URL de la página anfitriona.
  const choose = id => {
    setSpecId(id);
    try { localStorage.setItem(STORAGE_KEY, id); } catch {}
    try { if (isNotationRoute(location.pathname)) history.pushState(null, '', urlWithSpec(location.href, id)); } catch {}
  };
  // Atrás/adelante: la dirección vuelve a nombrar su spec.
  useEffect(() => {
    const onPopState = () => {
      const fromRoute = specFromRoute(location.pathname, location.search);
      if (!fromRoute) return;
      setSpecId(fromRoute);
      try { localStorage.setItem(STORAGE_KEY, fromRoute); } catch {}
    };
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, [STORAGE_KEY]);
  const view = state.view;
  // Exportar (G-B2): el cliente genera con el mismo layout y la misma medida que la vista
  // (canvasMeasure sobre este lienzo) y descarga el archivo; el HTML es autocontenido (notation-html.mjs).
  const exportMode = fmt => exportNotation(fmt, {view, exporting, setExporting, setExportError, canvasRef, scene, current, skin, documents: workingDocuments});
  return html`<div className="notation" aria-label="Vista de notación">
    ${notationCatalogView({catalog, current, view: state.view, skin, ink, choose})}
    ${notationMainView({view, current, scene, laneFit, setLaneFit, minimap, toggleMinimap, fitAll, exporting, exportMode, exportError, selected, resolveUrl,
      canvasRef, extent, documents, state, laneScale, styledNodes, flowEdges, hoveredEdge, setHoveredEdge, skin, anchors, editor, annotator,
      onSaved: doc => { reselect.current = doc; setReloadKey(k => k + 1); },
      onNodesChange: changes => setFlowNodes(ns => applyNodeChanges(changes, ns))})}
  </div>`;
}

