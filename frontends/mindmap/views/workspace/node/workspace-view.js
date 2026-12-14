import {useEffect, useState, useRef} from 'react';
import MarkdownIt from 'markdown-it';
import {html} from '../../../shared/html.js';
import {useViewContext} from '../../../shell/view-context.js';
import {irSectionsWithCleanMeta, irFields} from '../../../shared/document-ir.mjs';
import {
  TABS,
  filterCatalog,
  formatHash,
  parseCodeSnippet,
  formatProblems,
  filterGraphEdges,
  distinctEdgeTypes,
  summarizeAnchors,
  formatAnchorCoverage,
  summarizeChanges,
  changesForDocument
} from './workspace.mjs';
import {
  createMarkdown,
  renderBlocks,
  splitInline,
  linksByRaw,
  sectionForAnchor,
  sectionAtLine,
  sectionFocus,
  fieldFocus,
  referenceFocus,
  edgeFocus,
  edgeKey,
  edgeFields,
  edgeDeclarations,
  referenceKey,
  sectionHighlighted,
  fieldHighlighted,
  edgeHighlighted,
  referenceHighlighted,
  lineInFocus,
  correspondence,
  describeFocus,
  nextRange,
  inRange,
  rangeLabel,
  selectionBetweenLines,
  suggestAnchorName,
  targetFromSearch,
  targetKey
} from './reader.mjs';
import {ExplorerPanel} from '../explorer/explorer-view.js';

// Motor Markdown del lector (markdown-it del import map, html:false, linkify:false).
const markdown = createMarkdown(MarkdownIt);

// Aviso fijo de las relaciones: salen del indice preparado, no certifican cambios externos.
// No afirma frescura ni se calcula a partir de stale vacio.
function RelationsNotice({where}) {
  return html`
    <div className="workspace-degraded-banner workspace-relations-notice" role="note" data-testid="relations-notice" data-where=${where}>
      <strong>Relaciones del índice preparado.</strong>
      Salen del índice de relaciones preparado antes de esta lectura y no certifican cambios externos.
      Si sabes que un documento o un contrato cambió después de prepararlo, hay que preparar las relaciones de nuevo
      fuera de la UI, con la operación pública (rebuild_edges), antes de considerarlas vigentes.
    </div>
  `;
}

function CodeFileHeader({file,lineNum,onFocus,onOpenPath,showFull,setShowFull}) {
  return html`
      <div className="workspace-code-file-header">
        <button
          type="button"
          className="workspace-code-ref-btn"
          data-testid="code-ref-focus"
          title="Fijar foco en el campo de esta referencia"
          onClick=${() => onFocus(referenceFocus(file))}
        >
          <span className="workspace-code-filename">${file.path || file.reference}${lineNum ? `:${lineNum}` : ''}</span>
        </button>
        ${file.field ? html`<span className="workspace-badge" data-testid="code-ref-field">${file.field}[${file.position}]</span>` : ''}
        ${lineNum ? html`<span className="workspace-badge">Línea ${lineNum}</span>` : ''}
        ${file.status === 'ok' && String(file.path || '').toLowerCase().endsWith('.md') ? html`
          <button type="button" className="workspace-link-btn" data-testid="code-open-doc" onClick=${() => onOpenPath(file.path)}>Abrir como documento</button>
        ` : ''}
        ${file.status === 'ok' ? html`
          <button type="button" className="workspace-link-btn" data-testid="code-toggle-full" aria-pressed=${showFull} onClick=${() => setShowFull(v => !v)}>
            ${showFull ? 'Ocultar archivo completo' : 'Ver archivo completo'}
          </button>
        ` : ''}
      </div>`;
}
function CodeSnippetTable({snippet}) {
  return snippet.lines.length ? html`
        <table className="workspace-code-table">
          <tbody>
            ${snippet.lines.map(line => html`
              <tr key=${line.number} className=${'workspace-code-line' + (line.isTarget ? ' target-line' : '')}>
                <td className="workspace-code-line-num">${line.number}</td>
                <td className="workspace-code-line-text">${line.text}</td>
              </tr>
            `)}
          </tbody>
        </table>
      ` : html`<p className="workspace-empty">Archivo vacío o no disponible.</p>`;
}
function CodeFullView({file,fullLines,range,refKey,onRange,onMarkSelect}) {
  return html`
        <div className="workspace-code-full" data-testid="code-full" onMouseUp=${e => onMarkSelect && onMarkSelect(e, file.content, file.path)}>
          <div className="workspace-code-range-bar">
            <span>Rango local (sin persistir):</span>
            <strong data-testid="code-range-label">${range ? rangeLabel(range) : 'ninguno'}</strong>
            ${range ? html`<button type="button" className="workspace-link-btn" data-testid="code-range-clear" onClick=${() => onRange(refKey, null)}>Limpiar</button>` : ''}
          </div>
          <table className="workspace-code-table workspace-code-table-full">
            <tbody>
              ${fullLines.map((text, idx) => {
                const n = idx + 1;
                return html`
                  <tr
                    key=${n}
                    className=${'workspace-code-line selectable' + (inRange(range, n) ? ' in-range' : '')}
                    data-line=${n}
                    data-mark-line=${n}
                    onClick=${e => onRange(refKey, nextRange(range, n, e.shiftKey))}
                  >
                    <td className="workspace-code-line-num">${n}</td>
                    <td className="workspace-code-line-text">${text}</td>
                  </tr>
                `;
              })}
            </tbody>
          </table>
        </div>`;
}
function codeFullLines(file, showFull) {
  const fullLines = showFull && file.status === 'ok' && typeof file.content === 'string' ? file.content.split('\n') : [];
  if (fullLines.length && fullLines[fullLines.length - 1] === '') fullLines.pop();
  return fullLines;
}
function CodeFileAlert({file}) {
  return html`${file.error || (file.message && file.status !== 'ok') ? html`<div className="workspace-alert" role="alert">${file.error || file.message}</div>` : ''}`;
}
function CodeFileView({file, focus, docId, onFocus, range, onRange, onOpenPath, onMarkSelect}) {
  const [showFull, setShowFull] = useState(false);
  const lineNum = file.fragment_line || file.line;
  const snippet = parseCodeSnippet(file.content, lineNum, 5);
  const key = referenceKey(file);
  const highlighted = referenceHighlighted(file, focus, docId);
  const fullLines = codeFullLines(file, showFull);
  return html`
    <div
      className=${'workspace-code-file-card' + (highlighted ? ' is-focused' : '')}
      data-testid="code-card"
      data-ref-key=${key}
      data-field=${file.field || ''}
      data-position=${file.position ?? ''}
      data-focused=${highlighted ? 'true' : 'false'}
    >
      <${CodeFileHeader} file=${file} lineNum=${lineNum} onFocus=${onFocus} onOpenPath=${onOpenPath} showFull=${showFull} setShowFull=${setShowFull}/>
      <${CodeFileAlert} file=${file}/>
      <${CodeSnippetTable} snippet=${snippet}/>
      ${showFull ? html`<${CodeFullView} file=${file} fullLines=${fullLines} range=${range} refKey=${key} onRange=${onRange} onMarkSelect=${onMarkSelect}/>` : ''}
    </div>
  `;
}

function irSpanText(section) {
  return section.span ? `L${section.span.line_start ?? ''}-${section.span.line_end ?? ''}` : '';
}
function irChildSection(c) {
  return {...c, span: c.span && (c.span.line_start != null || c.span.line_end != null) ? c.span : null};
}
function IrSectionValue({section}) {
  return html`${section.value ? html`<p>${typeof section.value === 'object' ? JSON.stringify(section.value) : String(section.value)}</p>` : ''}`;
}
function IrSectionChildren({section, focus, onFocus}) {
  return html`${Array.isArray(section.children) && section.children.length ? html`
        <div>${section.children.map((c, i) => html`<${IrSectionView} key=${i} section=${irChildSection(c)} focus=${focus} onFocus=${onFocus} />`)}</div>
      ` : ''}`;
}
function IrSectionView({section, focus, onFocus}) {
  const spanText = irSpanText(section);
  const focused = sectionHighlighted(section, focus);
  return html`
    <div className=${'workspace-ir-section' + (focused ? ' is-focused' : '')} data-section-path=${section.name || ''}>
      <h4 className="workspace-ir-title">
        <button
          type="button"
          className="workspace-ir-focus-btn"
          data-testid="section-focus"
          disabled=${!section.span}
          onClick=${() => section.span && onFocus(sectionFocus({path: section.name, title: section.title, line_start: section.span.line_start, line_end: section.span.line_end}))}
        >${section.title || section.name || 'Sección'}</button>
        ${spanText ? html`<small className="workspace-badge">${spanText}</small>` : ''}
      </h4>
      <${IrSectionValue} section=${section}/>
      <${IrSectionChildren} section=${section} focus=${focus} onFocus=${onFocus}/>
    </div>
  `;
}

function InlineText({text, links, onOpenLink}) {
  const segs = splitInline(text, links);
  return html`${segs.map((seg, i) => {
    if (seg.type === 'text') return html`<span key=${i}>${seg.text}</span>`;
    const l = seg.link;
    if (!l) return html`<span key=${i} className="workspace-link-unresolved">${seg.raw}</span>`;
    if (l.status === 'ok' && l.open) {
      return html`<a
        key=${i}
        href="#"
        className="workspace-doc-link"
        data-testid="doc-link"
        data-status="ok"
        data-open=${l.open.id ? `id:${l.open.id}` : `path:${l.open.path}`}
        onClick=${e => { e.preventDefault(); onOpenLink(l); }}
      >${seg.label}</a>`;
    }
    if (l.status === 'externo') {
      return html`<span key=${i} className="workspace-link-external" data-testid="doc-link" data-status="externo" title=${l.cause}>${seg.label} ↗ (externo, no se abre)</span>`;
    }
    return html`<span key=${i} className="workspace-link-broken" data-testid="doc-link" data-status=${l.status} title=${l.cause}>${seg.label} (${l.status === 'no_markdown' ? 'no es Markdown' : 'roto'})</span>`;
  })}`;
}

// Nodos inline del motor -> elementos htm. Nunca innerHTML: todo texto del documento se dibuja
// como texto, y los [[…]] se resuelven en los nodos de texto con InlineText (por raw).
function InlineNodes({nodes, links, onOpenLink}) {
  return html`${(nodes || []).map((n, i) => {
    if (n.type === 'text') return html`<${InlineText} key=${i} text=${n.text} links=${links} onOpenLink=${onOpenLink} />`;
    if (n.type === 'softbreak') return html`<span key=${i}>${' '}</span>`;
    if (n.type === 'hardbreak') return html`<br key=${i} />`;
    if (n.type === 'code') return html`<code key=${i} className="workspace-render-code-inline">${n.text}</code>`;
    if (n.type === 'std_link') {
      // Enlace Markdown estandar: nadie lo clasifica; se muestra su texto, no se abre.
      return html`<span key=${i} className="workspace-link-unresolved" data-testid="doc-link" data-status="no_clasificado" title=${n.href}>${n.text}</span>`;
    }
    const inner = html`<${InlineNodes} nodes=${n.children} links=${links} onOpenLink=${onOpenLink} />`;
    if (n.type === 'em') return html`<em key=${i}>${inner}</em>`;
    if (n.type === 'strong') return html`<strong key=${i}>${inner}</strong>`;
    return html`<span key=${i}>${inner}</span>`;
  })}`;
}

function RenderedBlock({b, cls = '', sections, links, onFocus, onOpenLink}) {
  const inline = nodes => html`<${InlineNodes} nodes=${nodes} links=${links} onOpenLink=${onOpenLink} />`;
  const children = list => list.map((c, j) => html`<${RenderedBlock} key=${j} b=${c} sections=${sections} links=${links} onFocus=${onFocus} onOpenLink=${onOpenLink} />`);
  if (b.kind === 'frontmatter') {
    return html`<pre className=${cls + ' workspace-render-frontmatter'} data-line-start=${b.line_start}><code>${b.lines.join('\n')}</code></pre>`;
  }
  if (b.kind === 'code') {
    return html`<pre className=${cls + ' workspace-render-code'} data-line-start=${b.line_start}><code>${b.lines.join('\n')}</code></pre>`;
  }
  if (b.kind === 'raw') {
    return html`<pre className=${cls + ' workspace-render-code'} data-line-start=${b.line_start}>${b.lines.join('\n')}</pre>`;
  }
  if (b.kind === 'heading') {
    const sec = (sections || []).find(s => s.line_start === b.line_start);
    const Tag = 'h' + Math.min(6, b.level + 1);
    return html`<${Tag} className=${cls + ' workspace-render-heading'} data-line-start=${b.line_start} data-section-path=${sec?.path || ''}>
      ${sec ? html`<button type="button" className="workspace-ir-focus-btn" data-testid="render-heading" onClick=${() => onFocus(sectionFocus(sec))}>${inline(b.inline)}</button>` : inline(b.inline)}
    <//>`;
  }
  if (b.kind === 'quote') {
    return html`<blockquote className=${cls + ' workspace-render-quote'} data-line-start=${b.line_start}>${children(b.blocks)}</blockquote>`;
  }
  if (b.kind === 'list') {
    const items = b.items.map(it => html`<li key=${it.line} data-line-start=${it.line_start}>${children(it.blocks)}</li>`);
    return b.ordered
      ? html`<ol className=${cls} start=${b.start} data-line-start=${b.line_start}>${items}</ol>`
      : html`<ul className=${cls} data-line-start=${b.line_start}>${items}</ul>`;
  }
  if (b.kind === 'hr') return html`<hr className=${cls} data-line-start=${b.line_start} />`;
  if (b.tight) return html`<span className=${cls} data-line-start=${b.line_start}>${inline(b.inline)}</span>`;
  return html`<p className=${cls} data-line-start=${b.line_start}>${inline(b.inline)}</p>`;
}

function RenderedDocument({text, links, sections, focus, onFocus, onOpenLink}) {
  const blocks = renderBlocks(text, markdown);
  const byRaw = linksByRaw(links);
  const blockFocused = b => focus?.kind === 'section' && focus.line_start != null && b.line_start >= focus.line_start && b.line_end <= focus.line_end;
  return html`
    <div className="workspace-render" data-testid="doc-render">
      ${blocks.map((b, i) => html`<${RenderedBlock}
        key=${i}
        b=${b}
        cls=${'workspace-render-block' + (blockFocused(b) ? ' is-focused' : '')}
        sections=${sections}
        links=${byRaw}
        onFocus=${onFocus}
        onOpenLink=${onOpenLink}
      />`)}
    </div>
  `;
}

function RawSource({text, focus, fields, onMarkSelect}) {
  const lines = String(text ?? '').split('\n');
  if (lines.length && lines[lines.length - 1] === '') lines.pop();
  return html`
    <div className="workspace-source" data-testid="doc-source" role="region" aria-label="Fuente cruda" onMouseUp=${e => onMarkSelect && onMarkSelect(e, text, null)}>
      <table className="workspace-code-table">
        <tbody>
          ${lines.map((ln, idx) => html`
            <tr key=${idx} className=${'workspace-code-line workspace-src-line' + (lineInFocus(idx + 1, focus, fields) ? ' in-range is-focused' : '')} data-line=${idx + 1}>
              <td className="workspace-code-line-num">${idx + 1}</td>
              <td className="workspace-code-line-text">${ln}</td>
            </tr>
          `)}
        </tbody>
      </table>
    </div>
  `;
}

function describeSourceError(err) {
  if (!err) return '';
  const estado = err.body?.estado;
  return estado ? `${err.message} [${estado}]` : (err.message || 'Error al cargar el documento');
}

function ChangeCard({change, onOpen}) {
  const detail = change.detail;
  const detailText = typeof detail === 'string' ? detail : JSON.stringify(detail, null, 2);
  return html`
    <article className="workspace-change-card" data-testid="changes-card" data-document=${change.document || ''} data-source=${change.source || ''}>
      <div className="workspace-change-head">
        <code>${change.document || '?'}</code>
        <span className="workspace-badge workspace-badge-warn" data-testid="change-source">${change.source || '?'}</span>
      </div>
      ${detailText ? html`<pre className="workspace-change-detail" data-testid="change-detail"><code>${detailText}</code></pre>` : ''}
      <p className="workspace-edge-prov">Potencialmente obsoletos (dependientes a 1-2 saltos):</p>
      ${(change.dependents || []).length ? html`
        <ul className="workspace-rel-list">
          ${change.dependents.map((dep, idx) => html`
            <li key=${idx} data-testid="change-dependent" data-depth=${dep.depth || ''}>
              <button type="button" className="workspace-rel-item-btn" onClick=${() => onOpen && onOpen(dep.id)}>
                <span className="workspace-edge-rel">${dep.depth} hop · ${dep.relation || 'rel'}</span>
                <span>${dep.id}</span>
              </button>
            </li>
          `)}
        </ul>
      ` : html`<p className="workspace-empty" data-testid="change-no-dependents">Sin dependientes a 1-2 saltos en el índice.</p>`}
    </article>
  `;
}


function WorkspaceHeader({headerTitle,searchQuery,setSearchQuery,modelFilter,setModelFilter,availableModels,selectValue,target,filteredNodes,onSelectNode,depth,onDepthChange,loading,setReloadCount}) {
  return html`
      <header className="workspace-header">
        <div className="workspace-header-title">
          <div className="workspace-eyebrow">WORKSPACE / MULTI-PROYECCIÓN</div>
          <h1>${headerTitle}</h1>
        </div>
        <div className="workspace-controls">
          <div className="workspace-node-select">
            <input
              type="search"
              placeholder="Buscar nodo..."
              value=${searchQuery}
              onChange=${e => setSearchQuery(e.target.value)}
              aria-label="Buscar nodo"
            />
            <select
              value=${modelFilter}
              onChange=${e => setModelFilter(e.target.value)}
              aria-label="Filtrar catálogo por modelo"
            >
              <option value="">Todos los modelos</option>
              ${availableModels.map(m => html`<option key=${m} value=${m}>${m}</option>`)}
            </select>
            <select
              value=${selectValue || (target?.path ? '__path__' : '')}
              onChange=${e => onSelectNode(e.target.value)}
              aria-label="Seleccionar nodo activo"
            >
              ${target?.path ? html`<option value="__path__">[sin modelo] ${target.path}</option>` : ''}
              ${selectValue && !filteredNodes.some(n => n.id === selectValue) ? html`
                <option value=${selectValue}>${selectValue}</option>
              ` : ''}
              ${filteredNodes.map(n => html`
                <option key=${n.id} value=${n.id}>
                  [${n.model_name}] ${n.title || n.id}
                </option>
              `)}
            </select>
          </div>

          <div className="workspace-depth-control" role="group" aria-label="Profundidad de grafo">
            <button
              className=${'workspace-depth-btn' + (depth === 1 ? ' active' : '')}
              aria-pressed=${depth === 1}
              onClick=${() => onDepthChange(1)}
            >
              1 hop
            </button>
            <button
              className=${'workspace-depth-btn' + (depth === 2 ? ' active' : '')}
              aria-pressed=${depth === 2}
              onClick=${() => onDepthChange(2)}
            >
              2 hops
            </button>
          </div>

          <button
            className="workspace-refresh-btn"
            disabled=${loading}
            onClick=${() => setReloadCount(c => c + 1)}
          >
            ${loading ? 'Cargando…' : 'Actualizar'}
          </button>
        </div>
      </header>
  `;
}
function WorkspaceTabs({activeTab,onTabChange}) {
  return html`
      <nav className="workspace-tabs-bar" aria-label="Proyecciones del nodo">
        ${TABS.map(tab => html`
          <button
            key=${tab.id}
            className=${'workspace-tab-btn' + (activeTab === tab.id ? ' active' : '')}
            aria-selected=${activeTab === tab.id}
            onClick=${() => onTabChange(tab.id)}
          >
            ${tab.label}
          </button>
        `)}
      </nav>
  `;
}
function WorkspaceFocusBar({focus,sections,fields,graphEdges,codeFiles,openDocId,source,unmodeled,setFocus}) {
  if (!focus) return '';
  const corr = correspondence(focus, {sections, fields, edges: graphEdges, files: codeFiles, docId: openDocId});
  return html`
        <div className="workspace-focus-bar" role="status" data-testid="focus-bar" data-focus-kind=${focus.kind}>
          <strong>Foco:</strong> <span data-testid="focus-desc">${describeFocus(focus)}</span>
          <span className="workspace-focus-corr" data-testid="focus-corr">
            Documento: ${corr.document} · Grafo: ${source && unmodeled ? 'sin grafo' : corr.graph} · Código: ${source && unmodeled ? 'sin referencias' : corr.code}
          </span>
          <button type="button" className="workspace-link-btn" data-testid="focus-clear" onClick=${() => setFocus(null)}>Limpiar foco</button>
        </div>
      `;
}
function MarkPanel({source,codeFiles,markSel,markError,markResult,markClaim,setMarkClaim,markName,setMarkName,markTags,setMarkTags,markAnchorPath,setMarkAnchorPath,markBusy,saveMark}) {
  if (!(source || codeFiles.length)) return '';
  return html`
        <section className="workspace-mark-panel" data-testid="mark-panel" aria-label="Marcar selección">
          <h3>Marcar selección</h3>
          <p className="workspace-edge-prov">Selecciona sobre la fuente o el archivo completo de Código: la selección se traduce al nodo del AST que la contiene y la marca vive ahí. Tras editar el fragmento, vuelve a seleccionar y marcar (mismo nombre) para regrabar el ancla.</p>
          ${markSel ? html`
            <div data-testid="mark-selection">
              <code>${markSel.path}</code> <span data-testid="mark-lines">líneas ${markSel.selection.start_line}–${markSel.selection.end_line}</span>
              <blockquote data-testid="mark-quote">${markSel.selection.quote}</blockquote>
            </div>
          ` : html`<p className="workspace-empty" data-testid="mark-empty">Sin selección.</p>`}
          ${markError ? html`<div className="workspace-alert" role="alert" data-testid="mark-error">${markError}</div>` : ''}
          ${markResult ? html`<div className="workspace-alert" role="status" data-testid="mark-result">Ancla <code>CodeAnchorDoc:${markResult.name}</code> sobre <code>${markResult.ref}</code> · estado: ${markResult.state}</div>` : ''}
          <label>Afirmación <input data-testid="mark-claim" type="text" value=${markClaim} onInput=${e => setMarkClaim(e.target.value)} placeholder="Lo que se afirma sobre este tramo" /></label>
          <label>Nombre <input data-testid="mark-name" type="text" value=${markName} onInput=${e => setMarkName(e.target.value)} /></label>
          <label>Tags <input data-testid="mark-tags" type="text" value=${markTags} onInput=${e => setMarkTags(e.target.value)} placeholder="tag1, tag2" /></label>
          <label>Archivo del ancla <input data-testid="mark-anchor-path" type="text" value=${markAnchorPath} onInput=${e => setMarkAnchorPath(e.target.value)} placeholder="anchors/<nombre>.md" /></label>
          <button type="button" data-testid="mark-save" disabled=${markBusy || !markSel || !markClaim.trim()} onClick=${saveMark}>${markBusy ? 'Marcando…' : 'Marcar selección'}</button>
        </section>
      `;
}

function RevisionMismatch({nodeData,source}) {
  return html`<div className="workspace-alert" role="status" data-testid="revision-mismatch">Aviso: la revisión de /node (${formatHash(nodeData.identity.file_revision, 12)}) difiere de la de /source (${formatHash(source.revision, 12)}) para este documento; no se unifican.</div>`;
}
function DocumentPane({activeTab,source,modeled,unmodeled,nodeData,revisionMismatch,sections,fields,focus,setFocus,graphEdges,openDocId,fieldDrafts,setFieldDrafts,editBusy,saveField,onMarkSelect,onOpenLink}) {
  if (!source) return '';
  const docTitle = source.descriptor?.payload?.title || nodeData?.document?.title || sections.find(s => s.level === 1)?.title || source.identity.path;
  return html`
            <section
              className="workspace-doc-pane"
              aria-label="Proyección Documental"
              data-testid="document-reader"
              data-revision=${source.revision}
              data-identity=${source.identity.id || source.identity.path}
              hidden=${activeTab !== 'document'}
            >
              ${(modeled && (nodeData?.document?.is_degraded || source.ir_error)) ? html`
                <div className="workspace-degraded-banner" role="status">
                  <strong>Documento Degradado</strong>
                  <p>${source.ir_error || nodeData?.document?.error || 'El documento no pudo ser procesado con IR completo, pero su representación básica sigue disponible.'}</p>
                </div>
              ` : ''}

              ${revisionMismatch ? html`<${RevisionMismatch} nodeData=${nodeData} source=${source}/>` : ''}
              <header className="workspace-doc-header">
                <h2>${docTitle}</h2>
                <div className="workspace-doc-meta">
                  <span className="workspace-badge">${source.identity.model_name || 'sin modelo'}</span>
                  <code>${source.identity.path}</code>
                  <span className="workspace-badge" data-testid="doc-revision" title=${source.revision}>sha256 ${formatHash(source.revision, 12)}</span>
                  ${source.encoding === 'utf-8-replaced' ? html`<span className="workspace-badge workspace-badge-warn" data-testid="doc-encoding">utf-8-replaced</span>` : ''}
                </div>
              </header>

              <div className="workspace-reader-columns">
                <section className="workspace-reader-col" aria-label="Render">
                  <h3>Render</h3>
                  <${RenderedDocument}
                    text=${source.text}
                    links=${source.links}
                    sections=${sections}
                    focus=${focus}
                    onFocus=${setFocus}
                    onOpenLink=${onOpenLink}
                  />
                </section>
                <section className="workspace-reader-col" aria-label="Fuente">
                  <h3>Fuente <small className="workspace-badge">${source.line_count} líneas</small></h3>
                  <${RawSource} text=${source.text} focus=${focus} fields=${fields} onMarkSelect=${onMarkSelect} />
                </section>
              </div>

              <${IrContent} modeled=${modeled} unmodeled=${unmodeled} source=${source} sections=${sections} focus=${focus} setFocus=${setFocus} graphEdges=${graphEdges} openDocId=${openDocId} fieldDrafts=${fieldDrafts} setFieldDrafts=${setFieldDrafts} editBusy=${editBusy} saveField=${saveField}/>

            </section>
          `;
}
function OutlineRow({sec,focus,setFocus}) {
  return html`
                          <li className=${sectionHighlighted(sec, focus) ? 'is-focused' : ''} style=${{marginLeft: `${Math.max(0, (sec.level || 1) - 1) * 14}px`}}>
                            <button type="button" className="workspace-ir-focus-btn" data-testid="section-focus" onClick=${() => setFocus(sectionFocus(sec))}>${sec.title}</button>
                            <small className="workspace-badge">L${sec.line_start}-${sec.line_end}</small>
                          </li>
                        `;
}
function IrFieldRow({f,focus,setFocus,graphEdges,openDocId,modeled,fieldDrafts,setFieldDrafts,editBusy,saveField}) {
  return html`
                        <div
                          
                          className=${'workspace-payload-field' + (fieldHighlighted(f.field_path, focus, graphEdges, openDocId) ? ' is-focused' : '')}
                          data-field-path=${f.field_path}
                        >
                          <h3>
                            <button type="button" className="workspace-ir-focus-btn" data-testid="field-focus" onClick=${() => setFocus(fieldFocus(f.field_path))}>${f.field_path}</button>
                            ${f.span ? html`<small className="workspace-badge">L${f.span.line_start}-${f.span.line_end}</small>` : ''}
                          </h3>
                          ${typeof f.value === 'object' && f.value !== null ? html`
                            <pre><code>${JSON.stringify(f.value, null, 2)}</code></pre>
                          ` : html`
                            <p>${f.value !== null ? String(f.value) : '—'}</p>
                          `}
                          ${modeled ? html`
                            <div className="workspace-field-edit">
                              ${typeof f.value === 'object' && f.value !== null ? html`
                                <textarea data-testid="field-edit" data-field-path=${f.field_path} aria-label=${`Editar ${f.field_path}`} rows="3" value=${fieldDrafts[f.field_path] ?? JSON.stringify(f.value, null, 2)} onInput=${e => setFieldDrafts(prev => ({...prev, [f.field_path]: e.target.value}))}></textarea>
                              ` : html`
                                <input data-testid="field-edit" data-field-path=${f.field_path} aria-label=${`Editar ${f.field_path}`} type="text" value=${fieldDrafts[f.field_path] ?? String(f.value ?? '')} onInput=${e => setFieldDrafts(prev => ({...prev, [f.field_path]: e.target.value}))} />
                              `}
                              <button type="button" data-testid="field-save" data-field-path=${f.field_path} disabled=${editBusy || !(f.field_path in fieldDrafts)} onClick=${() => saveField(f)}>Guardar campo</button>
                            </div>
                          ` : ''}
                        </div>
                      `;
}
function PayloadRow({k,v,modeled,fieldDrafts,setFieldDrafts,editBusy,saveField}) {
  return html`
                        <div key=${k} className="workspace-payload-field" data-field-path=${k}>
                          <h3>${k}</h3>
                          ${typeof v === 'object' && v !== null ? html`
                            <pre><code>${JSON.stringify(v, null, 2)}</code></pre>
                          ` : html`
                            <p>${String(v)}</p>
                          `}
                          ${modeled ? html`
                            <div className="workspace-field-edit">
                              <input data-testid="field-edit" data-field-path=${k} aria-label=${`Editar ${k}`} type="text" value=${fieldDrafts[k] ?? String(v ?? '')} onInput=${e => setFieldDrafts(prev => ({...prev, [k]: e.target.value}))} />
                              <button type="button" data-testid="field-save" data-field-path=${k} disabled=${editBusy || !(k in fieldDrafts)} onClick=${() => saveField({field_path: k, value: v})}>Guardar campo</button>
                            </div>
                          ` : ''}
                        </div>
                      `;
}
function IrContent({modeled,unmodeled,source,sections,focus,setFocus,graphEdges,openDocId,fieldDrafts,setFieldDrafts,editBusy,saveField}) {
                const irSections = modeled && source.ir ? irSectionsWithCleanMeta(source.ir) : [];
                const irFieldList = modeled && source.ir ? irFields(source.ir, source.descriptor?.payload) : [];
                return html`
                  ${irSections.length ? html`
                    <div className="workspace-doc-content">
                      <h3>Estructura Documental (IR)</h3>
                      ${irSections.map((sec, i) => html`<${IrSectionView} key=${i} section=${sec} focus=${focus} onFocus=${setFocus} />`)}
                    </div>
                  ` : ''}
                  ${unmodeled && sections.length ? html`
                    <div className="workspace-doc-content" data-testid="outline">
                      <h3>Secciones (sin modelo)</h3>
                      <ul className="workspace-outline">
                        ${sections.map((sec, i) => html`<${OutlineRow} key=${i} sec=${sec} focus=${focus} setFocus=${setFocus}/>`)}
                      </ul>
                    </div>
                  ` : ''}
                  ${irFieldList.length ? html`
                    <div className="workspace-doc-content">
                      <h3>Campos del Documento (IR)</h3>
                      ${irFieldList.map((f, i) => html`<${IrFieldRow} key=${i} f=${f} focus=${focus} setFocus=${setFocus} graphEdges=${graphEdges} openDocId=${openDocId} modeled=${modeled} fieldDrafts=${fieldDrafts} setFieldDrafts=${setFieldDrafts} editBusy=${editBusy} saveField=${saveField}/>`)}
                    </div>
                  ` : modeled && source.descriptor?.payload && Object.keys(source.descriptor.payload).length ? html`
                    <div className="workspace-doc-content">
                      <h3>Payload del Documento (descriptor)</h3>
                      ${Object.entries(source.descriptor.payload).map(([k, v]) => html`<${PayloadRow} key=${k} k=${k} v=${v} modeled=${modeled} fieldDrafts=${fieldDrafts} setFieldDrafts=${setFieldDrafts} editBusy=${editBusy} saveField=${saveField}/>`)}
                    </div>
                  ` : ''}
                `;
}

function GraphNodesGrid({nodeData,visibleGraphEdges,selectedId,edgeTypeFilter,onSelectNode}) {
                    const connected = new Set([selectedId]);
                    for (const e of visibleGraphEdges) {
                      if (e.source) connected.add(e.source);
                      if (e.target) connected.add(e.target);
                    }
                    return (nodeData.graph?.nodes || []).map(node => {
                      const isDimmed = !!edgeTypeFilter && !connected.has(node.id);
                      return html`
                        <div
                          key=${node.id}
                          className=${'workspace-graph-node-card' + (node.id === selectedId ? ' is-center' : '') + (isDimmed ? ' dimmed' : '')}
                          onClick=${() => onSelectNode(node.id)}
                        >
                          <div className="workspace-badge">${node.model_name || 'Doc'}</div>
                          <div className="workspace-graph-node-title">${node.title || node.id}</div>
                          <code>${node.id}</code>
                        </div>
                      `;
                    });
}
function GraphEdgesList({visibleGraphEdges,focus,setFocus,openDocId}) {
  return html`
                  <div className="workspace-graph-edges-list">
                    <h4>Aristas del vecindario</h4>
                    ${visibleGraphEdges.map((e, idx) => {
                      const on = edgeHighlighted(e, focus, openDocId);
                      const fieldsOfEdge = edgeFields(e, openDocId);
                      return html`
                        <div
                          key=${idx}
                          className=${'workspace-edge-item' + (on ? ' is-focused' : '')}
                          data-testid="edge-item"
                          data-edge-key=${edgeKey(e)}
                          data-focused=${on ? 'true' : 'false'}
                          data-fields=${fieldsOfEdge.join(',')}
                          role="button"
                          tabIndex="0"
                          onClick=${() => setFocus(edgeFocus(e))}
                          onKeyDown=${ev => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); setFocus(edgeFocus(e)); } }}
                        >
                          <code>${e.source}</code>
                          <span className="workspace-edge-rel">──[${e.type || e.rel || 'rel'}]──▶</span>
                          <code>${e.target}</code>
                          ${fieldsOfEdge.length ? html`<span className="workspace-edge-prov" data-testid="edge-prov">campo: ${fieldsOfEdge.join(', ')}</span>` : ''}
                        </div>
                      `;
                    })}
                  </div>
                `;
}
function GraphBody({unmodeled,nodeData,nodeError,source,edgeTypeFilter,setEdgeTypeFilter,graphEdges,visibleGraphEdges,edgeTypes,selectedId,focus,setFocus,openDocId,onSelectNode}) {
  if (unmodeled) return html`
                <div className="workspace-alert" role="status" data-testid="no-graph">
                  Sin grafo ni referencias: el documento no está en el store, no se inventan vínculos.
                </div>
              `;
  if (nodeData?.graph?.ok === false || (!nodeData && nodeError)) return html`
                <div className="workspace-alert" role="alert" data-testid=${nodeData?.graph?.estado === 'store_no_preparado' ? 'store-no-preparado' : 'graph-error'}>
                  ${nodeData?.graph?.estado === 'store_no_preparado'
                    ? `Store no preparado: ${(nodeData.graph.stale || []).length} documento(s) con el índice de aristas atrasado (${(nodeData.graph.stale || []).join(', ')}). Se prepara fuera de la petición con rebuild_edges.`
                    : `Error en grafo local: ${nodeData?.graph?.error || nodeError || 'No se pudo calcular la vecindad del grafo.'}`}
                </div>
              `;
  if (!nodeData) return html`<p role="status" className="workspace-empty">Cargando grafo…</p>`;
  return html`
                <div className="workspace-graph-filter-bar">
                  <label htmlFor="edge-type-select">Filtrar relación:</label>
                  <select
                    id="edge-type-select"
                    value=${edgeTypeFilter}
                    onChange=${e => setEdgeTypeFilter(e.target.value)}
                    aria-label="Filtrar por tipo de relación"
                  >
                    <option value="">Todas las relaciones (${graphEdges.length})</option>
                    ${edgeTypes.map(t => html`<option key=${t} value=${t}>${t}</option>`)}
                  </select>
                </div>

                <h3>Vecindario Local (${nodeData.graph?.nodes?.length || 0} nodos, ${visibleGraphEdges.length} aristas visibles${edgeTypeFilter ? ` filtradas por "${edgeTypeFilter}"` : ''})</h3>
                <${GraphNodesGrid} nodeData=${nodeData} visibleGraphEdges=${visibleGraphEdges} selectedId=${selectedId} edgeTypeFilter=${edgeTypeFilter} onSelectNode=${onSelectNode}/>
                <${GraphEdgesList} visibleGraphEdges=${visibleGraphEdges} focus=${focus} setFocus=${setFocus} openDocId=${openDocId}/>
              `;
}
function GraphPane({source,activeTab,modeled,unmodeled,nodeData,nodeError,revisionMismatch,selectedId,edgeTypeFilter,setEdgeTypeFilter,focus,setFocus,openDocId,onSelectNode}) {
  if (!(source && activeTab === 'graph')) return '';
  const graphEdges = nodeData?.graph?.edges || [];
  const edgeTypes = distinctEdgeTypes(graphEdges);
  const visibleGraphEdges = filterGraphEdges(graphEdges, edgeTypeFilter);
  return html`
            <section className="workspace-graph-pane" aria-label="Proyección de Grafo">
              ${modeled ? html`<${RelationsNotice} where="graph" />` : ''}
              ${nodeData?.graph?.ok && (nodeData.graph.stale || []).length ? html`<div className="workspace-alert" role="status" data-testid="stale-outside">Aviso: ${nodeData.graph.stale.length} documento(s) fuera de esta vecindad tienen el índice de aristas atrasado (${nodeData.graph.stale.join(', ')}); las aristas que declaran pueden faltar aquí. Se prepara fuera de la petición con rebuild_edges.</div>` : ''}
              ${revisionMismatch ? html`<${RevisionMismatch} nodeData=${nodeData} source=${source}/>` : ''}
              <${GraphBody} unmodeled=${unmodeled} nodeData=${nodeData} nodeError=${nodeError} source=${source} edgeTypeFilter=${edgeTypeFilter} setEdgeTypeFilter=${setEdgeTypeFilter} graphEdges=${graphEdges} visibleGraphEdges=${visibleGraphEdges} edgeTypes=${edgeTypes} selectedId=${selectedId} focus=${focus} setFocus=${setFocus} openDocId=${openDocId} onSelectNode=${onSelectNode}/>
            </section>
          `;
}
function CodePane({source,activeTab,unmodeled,nodeData,nodeError,revisionMismatch,focus,setFocus,openDocId,ranges,onRange,onOpenPath,onMarkSelect}) {
  if (!(source && activeTab === 'code')) return '';
  const codeFiles = nodeData?.code?.files || [];
  return html`
            <section className="workspace-code-pane" aria-label="Proyección de Código">
              ${revisionMismatch ? html`<${RevisionMismatch} nodeData=${nodeData} source=${source}/>` : ''}
              ${unmodeled ? html`
                <div className="workspace-alert" role="status" data-testid="no-code">
                  Sin grafo ni referencias: el documento no está en el store, no se inventan vínculos.
                </div>
              ` : !nodeData ? html`
                <p role="status" className="workspace-empty">${nodeError ? 'Código no disponible.' : 'Cargando código…'}</p>
              ` : !nodeData.code?.ok ? html`
                <div className="workspace-alert" role="status">
                  ${nodeData.code?.error || 'No se pudo generar la proyección de código para este documento.'}
                </div>
              ` : (codeFiles.length ? html`
                <div>
                  ${codeFiles.map(file => html`
                    <${CodeFileView}
                      key=${referenceKey(file)}
                      file=${file}
                      focus=${focus}
                      docId=${openDocId}
                      onFocus=${setFocus}
                      range=${ranges[referenceKey(file)] || null}
                      onRange=${onRange}
                      onOpenPath=${onOpenPath}
                      onMarkSelect=${onMarkSelect}
                    />
                  `)}
                </div>
              ` : html`
                <p className="workspace-empty">Este nodo no tiene archivos de código declarados o vinculados.</p>
              `)}
            </section>
          `;
}
function ChangesPane({source,activeTab,changesData,changesError,changesLoading,onSelectNode}) {
  if (!(source && activeTab === 'changes')) return '';
  const allChanges = changesData?.changes || [];
  const changesSummary = summarizeChanges(allChanges);
  return html`
            <section className="workspace-changes-pane" aria-label="Proyección Changes" data-testid="changes-pane">
              <h3>Changes (${changesLoading ? 'cargando' : changesSummary.total})</h3>
              <p className="workspace-edge-prov">Lo que sldb reporta (stale del índice, data_mutation de stores check, anclas no intactas), sin resumir. Solo lectura: graph_ui no repara ni reancla.</p>
              ${changesLoading && !changesData ? html`<p role="status" className="workspace-empty" data-testid="panel-loading" data-panel="changes">Cargando cambios…</p>` : changesError ? html`
                <div className="workspace-alert" role="alert" data-testid="changes-error">Error al cargar los cambios: ${changesError}</div>
              ` : !allChanges.length ? html`
                <p className="workspace-empty" data-testid="changes-empty">Sin cambios reportados por sldb.</p>
              ` : html`
                <div>
                  ${(changesData.source_errors || []).map((err, idx) => html`<div key=${idx} className="workspace-alert" role="alert" data-testid="changes-source-error">${err.source}: ${err.error}</div>`)}
                  ${allChanges.map((change, idx) => html`<${ChangeCard} key=${idx} change=${change} onOpen=${onSelectNode} />`)}
                </div>
              `}
            </section>
          `;
}

function OutgoingRow({rel,openDocId,editBusy,onSelect,onRemove}) {
  return html`
                  <li >
                    <button
                      className="workspace-rel-item-btn"
                      onClick=${() => onSelect(rel.target)}
                    >
                      <span className="workspace-edge-rel">${rel.type || rel.rel || 'rel'} →</span>
                      <span>${rel.target}</span>
                    </button>
                    ${edgeDeclarations(rel).length ? html`<small className="workspace-edge-prov" data-testid="rel-prov">declara: ${edgeDeclarations(rel).map(d => `${d.owner === openDocId ? 'este documento' : (d.owner || '?')}.${d.field}`).join(', ')}</small>` : ''}
                    ${edgeDeclarations(rel).some(d => d.owner === openDocId) || rel.relationDoc ? html` <button type="button" className="workspace-link-btn" data-testid="relation-remove" disabled=${editBusy} onClick=${() => onRemove(rel)}>Quitar</button>` : ''}
                  </li>
                `;
}
function IncomingRow({rel,openDocId,onSelect}) {
  return html`
                  <li >
                    <button
                      className="workspace-rel-item-btn"
                      onClick=${() => onSelect(rel.source)}
                    >
                      <span className="workspace-edge-rel">← ${rel.type || rel.rel || 'rel'}</span>
                      <span>${rel.source}</span>
                    </button>
                    ${edgeDeclarations(rel).length ? html`<small className="workspace-edge-prov" data-testid="rel-prov-in">declara: ${edgeDeclarations(rel).map(d => `${d.owner === openDocId ? 'este documento' : (d.owner || '?')}.${d.field}`).join(', ')}</small>` : ''}
                  </li>
                `;
}
function LinkRow({l,handleOpenLink}) {
  return html`
                  <li data-status=${l.status} data-testid="link-item">
                    ${l.status === 'ok' && l.open ? html`
                      <button className="workspace-rel-item-btn" onClick=${() => handleOpenLink(l)}>
                        <span className="workspace-edge-rel">→</span>
                        <span>${l.target}</span>
                      </button>
                    ` : html`
                      <span className=${l.status === 'externo' ? 'workspace-link-external' : 'workspace-link-broken'}>${l.target}</span>
                      <small className="workspace-edge-prov">${l.status}: ${l.cause} (origen ${l.origin?.path}:${l.origin?.line ?? '?'})</small>
                    `}
                  </li>
                `;
}
function anchorRefText(a) {
  return a.ref || `${a.source || ''}::${a.symbol || ''}`;
}
function anchorChangedText(a) {
  return a.changed && a.changed.length ? ` · cambió: ${a.changed.join(', ')}` : '';
}
function anchorReconnectedText(a) {
  return a.state === 'reconnected' && a.to ? ` · reconectado a: ${a.to}` : '';
}
function anchorDetailText(a) {
  return a.detail ? ` · ${a.detail}` : '';
}
function anchorProvText(a) {
  return `ancla: CodeAnchorDoc:${a.document || '?'} · vía: ${a.via || '?'}${anchorChangedText(a)}${anchorReconnectedText(a)}${anchorDetailText(a)}`;
}
function AnchorRow({a:anchor,prepareRerecord}) {
  const a = anchor;
  const warn = a.state && a.state !== 'intact';
  return html`
                  <li data-testid="anchor-item" data-state=${a.state || ''} data-document=${a.document || ''}>
                    <span className=${'workspace-badge' + (warn ? ' workspace-badge-warn' : '')} data-testid="anchor-state">${a.state || '?'}</span>
                    <code>${anchorRefText(a)}</code>
                    <small className="workspace-edge-prov">${anchorProvText(a)}</small>
                    ${warn ? html`<button type="button" className="workspace-link-btn" data-testid="anchor-rerecord" data-anchor=${a.document || ''} onClick=${() => prepareRerecord(a)}>Regrabar desde la selección</button>` : ''}
                  </li>
                `;
}
function IdVal({value,unmodeled,absentText,emptyText,loading}) {
  return html`${value || (unmodeled ? absentText : (loading ? 'Cargando…' : emptyText))}`;
}
function ContentHashVal({nodeData,unmodeled,nodeLoading,sourceLoading}) {
  if (nodeData?.identity?.content_hash_error) return html`<span className="workspace-alert">${nodeData.identity.content_hash_error}</span>`;
  return html`<span className="workspace-identity-val" title=${nodeData?.identity?.content_hash}>${nodeData?.identity?.content_hash ? formatHash(nodeData.identity.content_hash, 16) : (unmodeled ? 'Ausente' : (nodeLoading ? 'Cargando…' : '—'))}</span>`;
}
function IdentitySection({source,unmodeled,sourceLoading,nodeLoading,nodeData}) {
  const id = source?.identity;
  return html`<section className="workspace-sidebar-section">
            <h3>Identidad Canónica</h3>
            <div className="workspace-identity-prop">
              <span className="workspace-identity-label">ID</span>
              <strong className="workspace-identity-val"><${IdVal} value=${id?.id} unmodeled=${unmodeled} absentText="Sin modelo (ausente)" emptyText="—" loading=${sourceLoading}/></strong>
            </div>
            <div className="workspace-identity-prop">
              <span className="workspace-identity-label">Modelo</span>
              <span className="workspace-identity-val"><${IdVal} value=${id?.model_name} unmodeled=${unmodeled} absentText="Sin modelo (ausente)" emptyText="—" loading=${sourceLoading}/></span>
            </div>
            <div className="workspace-identity-prop">
              <span className="workspace-identity-label">Estado</span>
              <span className="workspace-identity-val"><${IdVal} value=${nodeData?.identity?.status} unmodeled=${unmodeled} absentText="Ausente" emptyText="Sin estado" loading=${nodeLoading}/></span>
            </div>
            <div className="workspace-identity-prop">
              <span className="workspace-identity-label">Nodo Actual</span>
              <span className="workspace-identity-val"><code><${IdVal} value=${nodeData?.identity?.current_node} unmodeled=${unmodeled} absentText="Ausente" emptyText="Sin nodo" loading=${nodeLoading}/></code></span>
            </div>
            <div className="workspace-identity-prop">
              <span className="workspace-identity-label">Path</span>
              <span className="workspace-identity-val" data-testid="ctx-path"><${IdVal} value=${id?.path} unmodeled=${false} absentText="—" emptyText="—" loading=${sourceLoading}/></span>
            </div>
            <div className="workspace-identity-prop">
              <span className="workspace-identity-label">Repo</span>
              <span className="workspace-identity-val"><${IdVal} value=${id?.repo} unmodeled=${false} absentText="—" emptyText="—" loading=${sourceLoading}/></span>
            </div>
            <div className="workspace-identity-prop">
              <span className="workspace-identity-label">Content Hash (SLDB)</span>
              <${ContentHashVal} nodeData=${nodeData} unmodeled=${unmodeled} nodeLoading=${nodeLoading} sourceLoading=${sourceLoading}/>
            </div>
            <div className="workspace-identity-prop">
              <span className="workspace-identity-label">File Revision (Git/Disk)</span>
              <span className="workspace-identity-val" data-testid="ctx-revision" title=${source?.revision}>
                <${IdVal} value=${source?.revision ? formatHash(source.revision, 16) : ''} unmodeled=${false} absentText="—" emptyText="—" loading=${sourceLoading}/>
              </span>
            </div>
          </section>`;
}
function relationsHeadingCount(unmodeled, sourceLoading, notReady, count) {
  return unmodeled ? 'ausentes' : (sourceLoading ? 'cargando' : (notReady ? 'no preparado' : count));
}
function conflictCurrentText(editConflict) {
  const cur = editConflict.current?.payload || {};
  const v = cur[editConflict.draftKey];
  return v === undefined ? '—' : (typeof v === 'object' && v !== null ? JSON.stringify(v) : String(v));
}
function EditConflictBox({editConflict, editBusy, reapplyConflict, discardConflict}) {
  return html`
              <div className="workspace-alert" role="alert" data-testid="edit-conflict">
                <strong>El documento cambió desde que lo leíste (409).</strong>
                <p>Tu valor local se conserva: <code>${String(editConflict.localValue ?? '')}</code></p>
                <p>Valor vigente: <code>${conflictCurrentText(editConflict)}</code></p>
                <button type="button" data-testid="edit-reapply" disabled=${editBusy} onClick=${reapplyConflict}>Reaplicar sobre la versión actual</button>
                <button type="button" data-testid="edit-discard" disabled=${editBusy} onClick=${discardConflict}>Descartar y recargar</button>
              </div>
            `;
}
function StoreNotReadyAlert({notReady}) {
  const stale = notReady.stale || [];
  return html`
              <div className="workspace-alert" role="alert" data-testid="store-no-preparado-rel">
                Store no preparado (${notReady.estado}): ${stale.length} documento(s) atrasados${stale.length ? ` (${stale.join(', ')})` : ''}. Sin relaciones ni procedencia hasta preparar el índice fuera de la petición.
              </div>
            `;
}
function OutgoingRelationsBody({sourceLoading, unmodeled, notReady, source, outgoing, openDocId, editBusy, handleSelectNode, removeRelation}) {
  if (sourceLoading) return html`<p className="workspace-empty" data-testid="panel-loading" data-panel="relations">Cargando relaciones…</p>`;
  if (unmodeled) return html`<p className="workspace-empty" data-testid="rel-absent">${source.context.relations_absent}</p>`;
  if (notReady) return html`<${StoreNotReadyAlert} notReady=${notReady}/>`;
  if (outgoing.length) return html`
              <ul className="workspace-rel-list">
                ${outgoing.map((rel, idx) => html`<${OutgoingRow} key=${idx} rel=${rel} openDocId=${openDocId} editBusy=${editBusy} onSelect=${handleSelectNode} onRemove=${removeRelation}/>`)}
              </ul>
            `;
  return html`<p className="workspace-empty">Sin relaciones salientes.</p>`;
}
function OutgoingSection({modeled,unmodeled,sourceLoading,notReady,source,editError,editConflict,editBusy,reapplyConflict,discardConflict,relationOptions,relationChoice,setRelationChoice,relationTarget,setRelationTarget,addRelation,removeRelation,selectedRelationOption,openDocId,handleSelectNode}) {
  const outgoing = source?.context?.outgoing_relations || [];
  return html`<section className="workspace-sidebar-section">
            ${modeled ? html`<${RelationsNotice} where="context" />` : ''}
            <h3>Relaciones Salientes (${relationsHeadingCount(unmodeled, sourceLoading, notReady, outgoing.length)})</h3>
            ${editError ? html`<div className="workspace-alert" role="alert" data-testid="edit-error">${editError}</div>` : ''}
            ${editConflict ? html`<${EditConflictBox} editConflict=${editConflict} editBusy=${editBusy} reapplyConflict=${reapplyConflict} discardConflict=${discardConflict}/>` : ''}
            <${OutgoingRelationsBody} sourceLoading=${sourceLoading} unmodeled=${unmodeled} notReady=${notReady} source=${source} outgoing=${outgoing} openDocId=${openDocId} editBusy=${editBusy} handleSelectNode=${handleSelectNode} removeRelation=${removeRelation}/>
            <${RelationAddBox} modeled=${modeled} notReady=${notReady} relationOptions=${relationOptions} relationChoice=${relationChoice} setRelationChoice=${setRelationChoice} relationTarget=${relationTarget} setRelationTarget=${setRelationTarget} editBusy=${editBusy} addRelation=${addRelation} selectedRelationOption=${selectedRelationOption}/>
          </section>`;
}
function IncomingSection({unmodeled,sourceLoading,notReady,source,openDocId,handleSelectNode}) {
  const incoming = source?.context?.incoming_relations || [];
  return html`<section className="workspace-sidebar-section">
            <h3>Relaciones Incidentes (${unmodeled ? 'ausentes' : (sourceLoading ? 'cargando' : (notReady ? 'no preparado' : incoming.length))})</h3>
            ${sourceLoading ? html`<p className="workspace-empty" data-testid="panel-loading" data-panel="relations-in">Cargando relaciones…</p>` : unmodeled ? html`<p className="workspace-empty">Ausentes: documento no modelado.</p>` : notReady ? html`<p className="workspace-empty">Store no preparado: sin relaciones incidentes.</p>` : incoming.length ? html`
              <ul className="workspace-rel-list">
                ${incoming.map((rel, idx) => html`<${IncomingRow} key=${idx} rel=${rel} openDocId=${openDocId} onSelect=${handleSelectNode}/>`)}
              </ul>
            ` : html`<p className="workspace-empty">Sin relaciones incidentes.</p>`}
            ${source?.context?.relations_error ? html`<div className="workspace-alert" role="alert">${source.context.relations_error}</div>` : ''}
          </section>`;
}
function LinksSection({sourceLoading,source,handleOpenLink}) {
  return html`<section className="workspace-sidebar-section" data-testid="links-section">
            <h3>Enlaces del documento (${sourceLoading ? 'cargando' : (source?.links || []).length})</h3>
            ${sourceLoading ? html`<p className="workspace-empty" data-testid="panel-loading" data-panel="links">Cargando enlaces…</p>` : (source?.links || []).length ? html`
              <ul className="workspace-rel-list">
                ${source.links.map((l, idx) => html`<${LinkRow} key=${idx} l=${l} handleOpenLink=${handleOpenLink}/>`)}
              </ul>
            ` : html`<p className="workspace-empty">Sin enlaces.</p>`}
          </section>`;
}
function ProblemsSection({unmodeled,nodeLoading,nodeData}) {
  const problemsInfo = formatProblems(nodeData?.problems);
  return html`<section className="workspace-sidebar-section">
            <h3>Problemas de Integridad</h3>
            ${unmodeled ? html`
              <p className="workspace-empty">No aplica: el documento no está en el store.</p>
            ` : nodeLoading ? html`
              <p className="workspace-empty" data-testid="panel-loading" data-panel="problems">Cargando integridad…</p>
            ` : problemsInfo.state === 'error' ? html`
              <div className="workspace-problems-alert" role="alert">
                <strong>Error al consultar integridad del store:</strong>
                <p><code>${problemsInfo.error}</code></p>
              </div>
            ` : problemsInfo.state === 'node_problems' ? html`
              <div className="workspace-problems-alert" role="alert">
                <strong>Problemas detectados en este nodo (${problemsInfo.count}):</strong>
                <ul>
                  ${problemsInfo.list.map((p, idx) => html`
                    <li key=${idx}><code>${p}</code></li>
                  `)}
                </ul>
              </div>
            ` : problemsInfo.state === 'store_problems' ? html`
              <div className="workspace-problems-warning" role="alert">
                <strong>Inconsistencias en el store (${problemsInfo.storeTotal}):</strong>
                <p>El store tiene relaciones rechazadas globales que no nombran directamente a este nodo.</p>
              </div>
            ` : html`
              <div className="workspace-no-problems">
                ✓ Sin problemas detectados en el store.
              </div>
            `}
          </section>`;
}
function AnchorsSection({unmodeled,sourceLoading,nodeLoading,nodeData,prepareRerecord}) {
  const anchorsInfo = summarizeAnchors(nodeData?.anchors?.anchors || []);
  return html`<section className="workspace-sidebar-section" data-testid="anchors-section">
            <h3>Anclajes (${unmodeled ? 'ausentes' : (sourceLoading ? 'cargando' : anchorsInfo.total)})</h3>
            ${unmodeled ? html`
              <p className="workspace-empty">No aplica: el documento no está en el store.</p>
            ` : nodeLoading ? html`
              <p className="workspace-empty" data-testid="panel-loading" data-panel="anchors">Cargando anclajes…</p>
            ` : nodeData?.anchors?.ok === false ? html`
              <div className="workspace-alert" role="status">No se pudieron leer los anclajes: ${nodeData.anchors.error || 'error desconocido'}</div>
            ` : anchorsInfo.total ? html`
              ${anchorsInfo.alerts ? html`<div className="workspace-alert" role="status" data-testid="anchors-alert">⚠ ${anchorsInfo.alerts} anclaje(s) no intacto(s) (${anchorsInfo.alertStates.join(', ')}): la fuente se movió respecto de lo anclado; es una alerta, no un error.</div>` : ''}
              <ul className="workspace-rel-list">
                ${(nodeData.anchors.anchors || []).map((a, idx) => html`<${AnchorRow} key=${idx} a=${a} prepareRerecord=${prepareRerecord}/>`)}
              </ul>
              ${(nodeData.anchors.coverage || []).length ? html`
                <h4>Cobertura por fuente</h4>
                <ul className="workspace-rel-list">
                  ${formatAnchorCoverage(nodeData.anchors.coverage).map((line, idx) => html`<li key=${idx} data-testid="anchor-coverage"><code>${line}</code></li>`)}
                </ul>
              ` : ''}
            ` : html`<p className="workspace-empty" data-testid="anchors-empty">Sin anclajes.</p>`}
          </section>`;
}
function IntegritySection({unmodeled,changesLoading,changesData,changesError,nodeData,openDocId,handleSelectNode}) {
  const allChanges = changesData?.changes || [];
  const integrityChanges = changesForDocument(allChanges, openDocId);
  const coveringAnchorChanges = (nodeData?.anchors?.anchors || [])
    .filter(a => a.state && a.state !== 'intact')
    .filter(a => !integrityChanges.some(c => c.source === 'anchor' && c.document === `CodeAnchorDoc:${a.document}`))
    .map(a => ({document: `CodeAnchorDoc:${a.document}`, source: 'anchor', detail: a, dependents: (allChanges.find(c => c.source === 'anchor' && c.document === `CodeAnchorDoc:${a.document}`) || {}).dependents || []}));
  const integrityCards = [...integrityChanges, ...coveringAnchorChanges];
  return html`<section className="workspace-sidebar-section" data-testid="integrity-section">
            <h3>Integrity (${unmodeled ? 'ausentes' : (changesLoading && !changesData ? 'cargando' : integrityCards.length)})</h3>
            ${unmodeled ? html`
              <p className="workspace-empty">No aplica: el documento no está en el store.</p>
            ` : changesLoading && !changesData ? html`
              <p className="workspace-empty" data-testid="panel-loading" data-panel="integrity">Cargando integridad…</p>
            ` : changesError ? html`
              <div className="workspace-alert" role="alert" data-testid="integrity-error">Error al cargar la integridad: ${changesError}</div>
            ` : integrityCards.length ? html`
              <p className="workspace-edge-prov">Este documento (o un ancla que lo cubre) cambió según sldb; sus dependientes a 1-2 saltos quedan potencialmente obsoletos.</p>
              ${integrityCards.map((change, idx) => html`<${ChangeCard} key=${idx} change=${change} onOpen=${handleSelectNode} />`)}
            ` : html`<p className="workspace-empty" data-testid="integrity-empty">Sin cambios reportados por sldb para este documento.</p>`}
          </section>`;
}
function RelationAddBox({modeled,notReady,relationOptions,relationChoice,setRelationChoice,relationTarget,setRelationTarget,editBusy,addRelation,selectedRelationOption}) {
  if (!(modeled && !notReady)) return '';
  const option = selectedRelationOption();
  return html`
                <div className="workspace-relation-add" data-testid="relation-add-box">
                  <label>Relación válida
                    <select data-testid="relation-option-select" aria-label="Relación válida" value=${relationChoice} onChange=${e => { setRelationChoice(e.target.value); setRelationTarget(''); }}>
                      <option value="">Elegir relación…</option>
                      ${(relationOptions?.options || []).map((o, idx) => html`<option key=${idx} value=${JSON.stringify(o.kind === 'field' ? {kind: 'field', field: o.field} : {kind: 'relation_doc', relation_type: o.relation_type})}>${o.kind === 'field' ? `${o.field}` : `${o.relation_type}`}</option>`)}
                    </select>
                  </label>
                  <label>Destino
                    <select data-testid="relation-target-select" aria-label="Destino de la relación" value=${relationTarget} onChange=${e => setRelationTarget(e.target.value)}>
                      <option value="">Elegir destino…</option>
                      ${(option?.targets || []).map((t, idx) => html`<option key=${idx} value=${t}>${t}</option>`)}
                    </select>
                  </label>
                  <button type="button" data-testid="relation-add" disabled=${editBusy || !option || !relationTarget} onClick=${addRelation}>+ Agregar relación</button>
                </div>
              `;
}
function WorkspaceSidebar({source,unmodeled,modeled,sourceLoading,nodeLoading,nodeData,notReady,editError,editConflict,editBusy,reapplyConflict,discardConflict,relationOptions,relationChoice,setRelationChoice,relationTarget,setRelationTarget,addRelation,removeRelation,selectedRelationOption,openDocId,handleSelectNode,handleOpenLink,changesLoading,changesData,changesError,prepareRerecord}) {
  return html`<aside className="workspace-sidebar" aria-label="Contexto y Relaciones">
          <${IdentitySection} source=${source} unmodeled=${unmodeled} sourceLoading=${sourceLoading} nodeLoading=${nodeLoading} nodeData=${nodeData}/>
          <${OutgoingSection} modeled=${modeled} unmodeled=${unmodeled} sourceLoading=${sourceLoading} notReady=${notReady} source=${source} editError=${editError} editConflict=${editConflict} editBusy=${editBusy} reapplyConflict=${reapplyConflict} discardConflict=${discardConflict} relationOptions=${relationOptions} relationChoice=${relationChoice} setRelationChoice=${setRelationChoice} relationTarget=${relationTarget} setRelationTarget=${setRelationTarget} addRelation=${addRelation} removeRelation=${removeRelation} selectedRelationOption=${selectedRelationOption} openDocId=${openDocId} handleSelectNode=${handleSelectNode}/>
          <${IncomingSection} unmodeled=${unmodeled} sourceLoading=${sourceLoading} notReady=${notReady} source=${source} openDocId=${openDocId} handleSelectNode=${handleSelectNode}/>
          <${LinksSection} sourceLoading=${sourceLoading} source=${source} handleOpenLink=${handleOpenLink}/>
          <${ProblemsSection} unmodeled=${unmodeled} nodeLoading=${nodeLoading} nodeData=${nodeData}/>
          <${AnchorsSection} unmodeled=${unmodeled} sourceLoading=${sourceLoading} nodeLoading=${nodeLoading} nodeData=${nodeData} prepareRerecord=${prepareRerecord}/>
          <${IntegritySection} unmodeled=${unmodeled} changesLoading=${changesLoading} changesData=${changesData} changesError=${changesError} nodeData=${nodeData} openDocId=${openDocId} handleSelectNode=${handleSelectNode}/>
        </aside>`;
}

function nodeIdentity(node, context) {
  return {
    status: context.status || node.status || '',
    current_node: context.current_node || '',
    content_hash: context.content_hash || node.content_hash || '',
    content_hash_error: context.content_hash_error || null,
    file_revision: context.file_revision || node.file_revision || '',
  };
}
function nodeDocumentData(node, projections, id) {
  return {
    is_degraded: node.is_degraded || !projections.document?.ok,
    error: projections.document?.error,
    title: projections.document?.payload?.title || projections.document?.payload?.name || node.name || id,
    payload: projections.document?.payload || {},
  };
}
function buildNodeData(res, id, gen) {
  const node = res.node || {};
  const projections = res.projections || {};
  const context = res.context || {};
  return {
    _gen: gen,
    _id: id,
    relations: context.relations_state || null,
    identity: nodeIdentity(node, context),
    document: nodeDocumentData(node, projections, id),
    graph: projections.graph || {ok: false, nodes: [], edges: [], error: 'Sin datos de grafo'},
    code: projections.code || {ok: false, files: []},
    anchors: projections.anchors || {ok: false, anchors: [], coverage: [], error: 'Sin proyección de anclajes.'},
    problems: context.problems_report || {ok: true, problems: []}
  };
}
function workspaceGated(sourceRaw, nodeRaw, navGenCurrent, tKey, target) {
  const source = sourceRaw && sourceRaw._gen === navGenCurrent && sourceRaw._key === tKey ? sourceRaw : null;
  const selectedId = source?.identity?.id || target?.id || '';
  const modeledId = source?.identity?.kind === 'modeled' ? source.identity.id : '';
  const nodeData = nodeRaw && nodeRaw._gen === navGenCurrent && nodeRaw._id === modeledId ? nodeRaw : null;
  const headerTitle = source?.identity?.id || source?.identity?.path || selectedId || target?.path || 'Workspace';
  return {source, selectedId, modeledId, nodeData, headerTitle};
}
function workspacePanels(source, nodeData, target, sourceError, nodeError) {
  const modeled = source?.identity?.kind === 'modeled';
  const unmodeled = source?.identity?.kind === 'unmodeled';
  const openDocId = modeled ? source.identity.id : '';
  const sourceLoading = !!target && !source && !sourceError;
  const nodeLoading = sourceLoading || (modeled && !nodeData && !nodeError);
  const relationsState = source?.context?.relations_state || null;
  const notReady = relationsState && relationsState.ok === false ? relationsState : (nodeData?.relations?.ok === false ? nodeData.relations : null);
  const revisionMismatch = !!(modeled && nodeData && source.revision && nodeData.identity.file_revision && nodeData.identity.file_revision !== source.revision);
  return {modeled, unmodeled, openDocId, sourceLoading, nodeLoading, notReady, revisionMismatch};
}

function CatalogErrorBanner({catalogError}) {
  return html`${catalogError ? html`<div className="workspace-alert" role="alert">Error de catálogo: ${catalogError}</div>` : ''}`;
}
function SourceErrorBanner({sourceError}) {
  return html`${sourceError ? html`<div className="workspace-alert" role="alert" data-testid="source-error">Error: ${sourceError}</div>` : ''}`;
}
function NodeErrorBanner({nodeError}) {
  return html`${nodeError ? html`<div className="workspace-alert" role="alert">Error: ${nodeError}</div>` : ''}`;
}
function AnchorNoteBanner({anchorNote}) {
  return html`${anchorNote ? html`<div className="workspace-alert" role="status" data-testid="anchor-note">${anchorNote}</div>` : ''}`;
}
function DocumentLoadingNote({sourceLoading, activeTab}) {
  return html`${sourceLoading && activeTab === 'document' ? html`<p role="status" className="workspace-empty" data-testid="panel-loading" data-panel="document">Cargando documento…</p>` : ''}`;
}
function GraphLoadingNote({sourceLoading, activeTab}) {
  return html`${sourceLoading && activeTab === 'graph' ? html`<p role="status" className="workspace-empty" data-testid="panel-loading" data-panel="graph">Cargando grafo…</p>` : ''}`;
}
function CodeLoadingNote({sourceLoading, activeTab}) {
  return html`${sourceLoading && activeTab === 'code' ? html`<p role="status" className="workspace-empty" data-testid="panel-loading" data-panel="code">Cargando código…</p>` : ''}`;
}
function NoTargetNote({loading, target, sourceError}) {
  return html`${!loading && !target && !sourceError ? html`<p className="workspace-empty">Selecciona un nodo del catálogo para visualizar sus proyecciones.</p>` : ''}`;
}
function selectedPathOf(source, target) {
  return source?.identity?.path || target?.path || '';
}
function WorkspaceView() {
  const {request} = useViewContext();
  const [catalog, setCatalog] = useState([]);
  const [catalogError, setCatalogError] = useState('');
  // Estado de GET /nodes para el explorador: 'pending' | 'error' | 'ok'. Solo 'ok' confirma la carga de modelos.
  const [catalogStatus, setCatalogStatus] = useState('pending');
  const [target, setTarget] = useState(() => targetFromSearch(window.location.search));
  const [depth, setDepth] = useState(1);
  const [activeTab, setActiveTab] = useState('document');
  const [searchQuery, setSearchQuery] = useState('');
  const [modelFilter, setModelFilter] = useState('');
  const [edgeTypeFilter, setEdgeTypeFilter] = useState('');
  const [sourceRaw, setSource] = useState(null);
  const [sourceError, setSourceError] = useState('');
  const [nodeRaw, setNodeData] = useState(null);
  const [nodeError, setNodeError] = useState('');
  const [loading, setLoading] = useState(true);
  const [focus, setFocus] = useState(null);
  const [ranges, setRanges] = useState({});
  const [anchorNote, setAnchorNote] = useState('');
  const [reloadCount, setReloadCount] = useState(0);
  const [explorer, setExplorer] = useState(null);
  const [explorerError, setExplorerError] = useState('');
  const [explorerLoading, setExplorerLoading] = useState(false);
  const [changesData, setChangesData] = useState(null);
  const [changesError, setChangesError] = useState('');
  const [changesLoading, setChangesLoading] = useState(false);
  // Edición contextual: borradores por campo (se conservan ante un 409), conflicto
  // pendiente de reaplicar/descartar y opciones válidas de relación del servidor.
  const [fieldDrafts, setFieldDrafts] = useState({});
  const [editConflict, setEditConflict] = useState(null);
  const [editError, setEditError] = useState('');
  const [editBusy, setEditBusy] = useState(false);
  // Marcar sobre lo que se ve: selección capturada sobre la fuente o el código,
  // su afirmación y el resultado de sldb (la marca vive en el nodo del AST).
  const [markSel, setMarkSel] = useState(null);
  const [markClaim, setMarkClaim] = useState('');
  const [markName, setMarkName] = useState('');
  const [markTags, setMarkTags] = useState('');
  const [markAnchorPath, setMarkAnchorPath] = useState('');
  const [markResult, setMarkResult] = useState(null);
  const [markError, setMarkError] = useState('');
  const [markBusy, setMarkBusy] = useState(false);
  const [relationOptions, setRelationOptions] = useState(null);
  const [relationChoice, setRelationChoice] = useState('');
  const [relationTarget, setRelationTarget] = useState('');

  const sourceGen = useRef(0);
  const nodeGen = useRef(0);
  const catalogGen = useRef(0);
  const explorerGen = useRef(0);
  const changesGen = useRef(0);
  // Contador local del lector: se incrementa al navegar a OTRO documento. Cada estado cargado
  // (fuente, nodo, codigo, relaciones) queda ligado a la identidad que lo pidio y a este
  // contador; la respuesta de una generacion anterior se descarta en todos los paneles.
  const navGen = useRef(0);
  const tKeyRef = useRef(targetKey(targetFromSearch(window.location.search)));
  const pendingAnchor = useRef(new URLSearchParams(window.location.search).get('anchor'));

  const tKey = targetKey(target);
  // Solo se usa el estado ligado a la identidad vigente y a la generacion vigente.
  const {source, selectedId, modeledId, nodeData, headerTitle} = workspaceGated(sourceRaw, nodeRaw, navGen.current, tKey, target);

  // La URL lleva id o path (excluyentes), depth, tab y, al seguir un enlace con ancla, anchor.
  const updateUrl = (nextTarget, newDepth, tab, {replace = false, anchor = null} = {}) => {
    try {
      const url = new URL(window.location.href);
      url.searchParams.delete('id');
      url.searchParams.delete('path');
      url.searchParams.delete('anchor');
      if (nextTarget?.id) url.searchParams.set('id', nextTarget.id);
      else if (nextTarget?.path) url.searchParams.set('path', nextTarget.path);
      if (anchor) url.searchParams.set('anchor', anchor);
      url.searchParams.set('depth', String(newDepth || 1));
      url.searchParams.set('tab', tab || 'document');
      const newPath = url.pathname + url.search;
      if (replace) window.history.replaceState(null, '', newPath);
      else window.history.pushState(null, '', newPath);
    } catch {}
  };

  const navigateTo = next => {
    const key = targetKey(next);
    if (key === tKeyRef.current) return false;
    tKeyRef.current = key;
    navGen.current += 1;
    // Nada del documento anterior sobrevive: cada panel pasa a carga.
    setSource(null);
    setSourceError('');
    setNodeData(null);
    setNodeError('');
    setAnchorNote('');
    setFocus(null);
    setFieldDrafts({});
    setEditConflict(null);
    setEditError('');
    setRelationChoice('');
    setRelationTarget('');
    setTarget(next);
    return true;
  };

  const syncFromUrl = () => {
    try {
      const params = new URLSearchParams(window.location.search);
      const urlDepth = parseInt(params.get('depth') || '1', 10);
      const urlTab = params.get('tab') || 'document';
      if (urlDepth === 1 || urlDepth === 2) setDepth(urlDepth);
      if (TABS.some(t => t.id === urlTab)) setActiveTab(urlTab);
      pendingAnchor.current = params.get('anchor');
      const next = targetFromSearch(window.location.search);
      if (next) navigateTo(next);
    } catch {}
  };

  const loadCatalog = async () => {
    const token = ++catalogGen.current;
    setCatalogError('');
    setCatalogStatus('pending');
    const params = new URLSearchParams(window.location.search);
    const urlDepth = parseInt(params.get('depth') || '1', 10);
    const urlTab = params.get('tab') || 'document';
    if (urlDepth === 1 || urlDepth === 2) setDepth(urlDepth);
    if (TABS.some(t => t.id === urlTab)) setActiveTab(urlTab);
    try {
      const res = await request('/api/workspace/nodes');
      if (token !== catalogGen.current) return;
      const nodes = res.nodes || [];
      setCatalog(nodes);
      setCatalogStatus('ok');
      if (!targetFromSearch(window.location.search)) {
        if (nodes.length > 0) navigateTo({id: nodes[0].id});
        else setLoading(false);
      }
    } catch (err) {
      if (token === catalogGen.current) {
        setCatalogError(err.message || 'Error al cargar catálogo de nodos');
        setCatalogStatus('error');
        if (!targetFromSearch(window.location.search)) setLoading(false);
      }
    }
  };

  // Explorador (WS13.2): solo GET /api/workspace/explorer, sin parametros de ruta del cliente.
  const loadExplorer = async () => {
    const token = ++explorerGen.current;
    setExplorerLoading(true);
    setExplorerError('');
    try {
      const res = await request('/api/workspace/explorer');
      if (token !== explorerGen.current) return;
      setExplorer(res);
    } catch (err) {
      if (token === explorerGen.current) {
        setExplorer(null);
        setExplorerError(err.message || 'Error al cargar el explorador');
      }
    } finally {
      if (token === explorerGen.current) setExplorerLoading(false);
    }
  };

  // Refresco explicito: recarga /nodes y /explorer. No relee el documento abierto ("Actualizar" ya lo hace).
  const refreshCatalogs = () => {
    loadCatalog();
    loadExplorer();
  };

  // Cambios reportados por sldb (GET /api/workspace/changes): global del store, solo lectura.
  const loadChanges = async () => {
    const token = ++changesGen.current;
    setChangesLoading(true);
    setChangesError('');
    try {
      const res = await request('/api/workspace/changes');
      if (token !== changesGen.current) return;
      setChangesData(res);
    } catch (err) {
      if (token === changesGen.current) {
        setChangesData(null);
        setChangesError(err.message || 'Error al cargar los cambios');
      }
    } finally {
      if (token === changesGen.current) setChangesLoading(false);
    }
  };

  // Un solo lector: la fuente, el render y el contexto salen de una unica respuesta de /source.
  const loadSource = async currentTarget => {
    if (!currentTarget) {
      setSource(null);
      setLoading(false);
      return;
    }
    const token = ++sourceGen.current;
    const gen = navGen.current;
    const askedKey = targetKey(currentTarget);
    const stale = () => token !== sourceGen.current || gen !== navGen.current;
    setLoading(true);
    setSourceError('');
    try {
      const qs = currentTarget.id ? `id=${encodeURIComponent(currentTarget.id)}` : `path=${encodeURIComponent(currentTarget.path)}`;
      const res = await request(`/api/workspace/source?${qs}`);
      if (stale()) return;
      setSource({...res, _gen: gen, _key: askedKey});
      if (pendingAnchor.current) {
        const sec = sectionForAnchor(res.sections, pendingAnchor.current);
        if (sec) {
          setFocus(sectionFocus(sec));
          setAnchorNote('');
        } else {
          setAnchorNote(`Ancla no encontrada: ${pendingAnchor.current}`);
        }
        pendingAnchor.current = null;
      } else {
        setAnchorNote('');
      }
    } catch (err) {
      if (!stale()) {
        setSource(null);
        setSourceError(describeSourceError(err));
      }
    } finally {
      if (!stale()) setLoading(false);
    }
  };

  const loadNode = async (id, currentDepth) => {
    if (!id) {
      setNodeData(null);
      setNodeError('');
      return;
    }
    const token = ++nodeGen.current;
    const gen = navGen.current;
    const stale = () => token !== nodeGen.current || gen !== navGen.current;
    setNodeError('');
    try {
      const res = await request(`/api/workspace/node?id=${encodeURIComponent(id)}&depth=${currentDepth}`);
      if (stale()) return;
      setNodeData(buildNodeData(res, id, gen));
    } catch (err) {
      if (!stale()) {
        setNodeData(null);
        setNodeError(err.message || 'Error al cargar datos del nodo');
      }
    }
  };

  useEffect(() => {
    loadCatalog();
    loadExplorer();
    loadChanges();
    const onPopState = () => syncFromUrl();
    window.addEventListener('popstate', onPopState);
    return () => {
      ++catalogGen.current;
      ++explorerGen.current;
      ++changesGen.current;
      ++sourceGen.current;
      ++nodeGen.current;
      window.removeEventListener('popstate', onPopState);
    };
  }, []);

  useEffect(() => {
    loadSource(target);
  }, [tKey, reloadCount]);

  useEffect(() => {
    if (reloadCount > 0) loadChanges();
  }, [reloadCount]);

  // Opciones de relación válidas para el documento abierto (GET relation-options).
  useEffect(() => {
    if (!modeledId) {
      setRelationOptions(null);
      return;
    }
    let alive = true;
    request(`/api/workspace/relation-options?id=${encodeURIComponent(modeledId)}`)
      .then(res => { if (alive) setRelationOptions(res); })
      .catch(() => { if (alive) setRelationOptions(null); });
    return () => { alive = false; };
  }, [modeledId, source?.revision, reloadCount]);

  useEffect(() => {
    if (modeledId) loadNode(modeledId, depth);
    else {
      ++nodeGen.current;
      setNodeData(null);
      setNodeError('');
    }
  }, [modeledId, depth, reloadCount]);

  const openTarget = (nextTarget, {anchor = null, replace = false} = {}) => {
    if (!nextTarget) return;
    pendingAnchor.current = anchor;
    const same = targetKey(nextTarget) === tKey;
    updateUrl(nextTarget, depth, activeTab, {replace, anchor});
    if (same) {
      // mismo documento: se relee (refresco), no se abre otra copia
      setReloadCount(c => c + 1);
      return;
    }
    navigateTo(nextTarget);
  };

  const handleOpenLink = link => {
    if (!link?.open) return;
    openTarget(link.open, {anchor: link.anchor || null});
  };

  const handleTabChange = tabId => {
    setActiveTab(tabId);
    updateUrl(target, depth, tabId, {});
  };

  const handleDepthChange = newDepth => {
    setDepth(newDepth);
    updateUrl(target, newDepth, activeTab, {});
  };

  const handleSelectNode = id => {
    if (!id || id === '__path__' || id === selectedId) return;
    openTarget({id});
  };

  const handleRange = (key, range) => setRanges(prev => ({...prev, [key]: range}));

  // Selección sobre lo que se ve (fuente cruda o archivo completo de Código):
  // del Selection del navegador a offsets/líneas del texto exacto mostrado.
  const captureMarkSelection = (event, text, path) => {
    const sel = window.getSelection();
    if (!sel || sel.isCollapsed || !text) return;
    const endpoint = (node, offset) => {
      const el = node?.nodeType === 1 ? node : node?.parentElement;
      const tr = el?.closest?.('tr[data-line]');
      if (!tr) return null;
      const line = Number(tr.dataset.line);
      const td = tr.querySelector('td.workspace-code-line-text');
      const lineText = String(text).split('\n')[line - 1] || '';
      let column = 0;
      if (node?.nodeType === 3) column = offset;
      else if (offset > 0) column = td?.textContent.length || lineText.length;
      return {line, column: Math.max(0, Math.min(column, lineText.length))};
    };
    const a = endpoint(sel.anchorNode, sel.anchorOffset);
    const b = endpoint(sel.focusNode, sel.focusOffset);
    if (!a || !b) return;
    const selection = selectionBetweenLines(text, a, b);
    if (!selection) return;
    const selPath = path || source?.identity?.path || '';
    setMarkSel({path: selPath, selection});
    setMarkResult(null);
    setMarkError('');
    if (!markName) setMarkName(suggestAnchorName(selection.quote));
  };

  const saveMark = async () => {
    if (!markSel || !markClaim.trim()) return;
    setMarkBusy(true);
    setMarkError('');
    try {
      const tags = markTags.split(',').map(t => t.trim()).filter(Boolean);
      const res = await request('/api/workspace/mark', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
          path: markSel.path,
          selection: {start_offset: markSel.selection.start_offset, end_offset: markSel.selection.end_offset},
          claim: markClaim.trim(),
          ...(markName.trim() ? {name: markName.trim()} : {}),
          ...(tags.length ? {tags} : {}),
          ...(markAnchorPath.trim() ? {anchor_path: markAnchorPath.trim()} : {}),
        }),
      });
      setMarkResult(res);
      setReloadCount(c => c + 1);
    } catch (err) {
      const resolved = err.body?.resolved;
      setMarkResult(null);
      setMarkError(resolved ? `${err.message} Resuelto: ${resolved.ref} (${resolved.kind})` : (err.message || 'Error al marcar'));
    } finally {
      setMarkBusy(false);
    }
  };

  const prepareRerecord = anchor => {
    setMarkName(anchor.document || '');
    setMarkAnchorPath('');
    setMarkError('');
    setMarkResult(null);
  };

  // POST de edición: ante 409 (revision_obsoleta) se conserva el borrador local y
  // se guarda el conflicto con el payload vigente para reaplicar o descartar.
  const postEdit = async (route, body, draftKey, localValue) => {
    setEditBusy(true);
    setEditError('');
    try {
      const res = await request(route, {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(body),
      });
      setEditConflict(null);
      if (draftKey) setFieldDrafts(prev => {
        const next = {...prev};
        delete next[draftKey];
        return next;
      });
      setRelationChoice('');
      setRelationTarget('');
      setReloadCount(c => c + 1);
      return res;
    } catch (err) {
      const b = err.body || {};
      if (b.estado === 'revision_obsoleta' && b.current) {
        setEditConflict({route, body, draftKey, localValue, current: b.current, error: b.error || err.message});
      } else {
        setEditError(err.message || 'Error al guardar');
      }
      return null;
    } finally {
      setEditBusy(false);
    }
  };

  const saveField = f => {
    const raw = fieldDrafts[f.field_path] ?? (f.value !== null && typeof f.value === 'object' ? JSON.stringify(f.value, null, 2) : String(f.value ?? ''));
    let value = raw;
    if (f.value !== null && typeof f.value === 'object') {
      try { value = JSON.parse(raw); } catch { setEditError(`El valor de ${f.field_path} debe ser JSON válido.`); return; }
    } else if (typeof f.value === 'number') value = Number(raw);
    else if (typeof f.value === 'boolean') value = raw === 'true';
    postEdit('/api/workspace/field', {id: openDocId, field_path: f.field_path, value, op: 'set', revision: source?.revision}, f.field_path, raw);
  };

  const reapplyConflict = () => {
    if (!editConflict) return;
    postEdit(editConflict.route, {...editConflict.body, revision: editConflict.current.revision}, editConflict.draftKey, editConflict.localValue);
  };

  const discardConflict = () => {
    const key = editConflict?.draftKey;
    setEditConflict(null);
    if (key) setFieldDrafts(prev => {
      const next = {...prev};
      delete next[key];
      return next;
    });
    setReloadCount(c => c + 1);
  };

  const selectedRelationOption = () => {
    const options = relationOptions?.options || [];
    try { return options.find(o => JSON.stringify(o.kind === 'field' ? {kind: 'field', field: o.field} : {kind: 'relation_doc', relation_type: o.relation_type}) === relationChoice) || null; } catch { return null; }
  };

  const addRelation = () => {
    const option = selectedRelationOption();
    if (!option || !relationTarget || !openDocId) return;
    const body = option.kind === 'field'
      ? {id: openDocId, action: 'add', kind: 'field', field: option.field, target: relationTarget, revision: source?.revision}
      : {id: openDocId, action: 'add', kind: 'relation_doc', relation_type: option.relation_type, target: relationTarget, revision: source?.revision};
    postEdit('/api/workspace/relation', body, null, `${option.kind === 'field' ? option.field : option.relation_type} -> ${relationTarget}`);
  };

  const removeRelation = rel => {
    const decl = edgeDeclarations(rel).find(d => d.owner === openDocId);
    let body = null;
    if (decl?.field) body = {id: openDocId, action: 'remove', kind: 'field', field: decl.field, target: rel.target, revision: source?.revision};
    else if (rel.relationDoc) body = {id: openDocId, action: 'remove', kind: 'relation_doc', relation_type: rel.type, target: rel.target, revision: source?.revision};
    if (body) postEdit('/api/workspace/relation', body, null, `${rel.type} -> ${rel.target}`);
  };

  const availableModels = Array.from(new Set(catalog.map(n => n.model_name).filter(Boolean))).sort();
  const filteredNodes = filterCatalog(catalog, searchQuery, modelFilter);
  const selectValue = target?.id || '';
  const {modeled, unmodeled, openDocId, sourceLoading, nodeLoading, notReady, revisionMismatch} = workspacePanels(source, nodeData, target, sourceError, nodeError);
  const graphEdges = nodeData?.graph?.edges || [];
  const codeFiles = nodeData?.code?.files || [];
  const sections = source?.sections || [];
  const fields = source?.fields || [];

  return html`
    <div className="workspace-view">
      <${WorkspaceHeader} headerTitle=${headerTitle} searchQuery=${searchQuery} setSearchQuery=${setSearchQuery} modelFilter=${modelFilter} setModelFilter=${setModelFilter} availableModels=${availableModels} selectValue=${selectValue} target=${target} filteredNodes=${filteredNodes} depth=${depth} onSelectNode=${handleSelectNode} onDepthChange=${handleDepthChange} loading=${loading} setReloadCount=${setReloadCount}/>

      <${WorkspaceTabs} activeTab=${activeTab} onTabChange=${handleTabChange}/>

      <${CatalogErrorBanner} catalogError=${catalogError}/>
      <${SourceErrorBanner} sourceError=${sourceError}/>
      <${NodeErrorBanner} nodeError=${nodeError}/>
      <${AnchorNoteBanner} anchorNote=${anchorNote}/>

      <${WorkspaceFocusBar} focus=${focus} sections=${sections} fields=${fields} graphEdges=${graphEdges} codeFiles=${codeFiles} openDocId=${openDocId} source=${source} unmodeled=${unmodeled} setFocus=${setFocus}/>

      <${MarkPanel} source=${source} codeFiles=${codeFiles} markSel=${markSel} markError=${markError} markResult=${markResult} markClaim=${markClaim} setMarkClaim=${setMarkClaim} markName=${markName} setMarkName=${setMarkName} markTags=${markTags} setMarkTags=${setMarkTags} markAnchorPath=${markAnchorPath} setMarkAnchorPath=${setMarkAnchorPath} markBusy=${markBusy} saveMark=${saveMark}/>

      <div className="workspace-body">
        <${ExplorerPanel}
          explorer=${explorer}
          catalog=${catalog}
          catalogStatus=${catalogStatus}
          error=${explorerError}
          loading=${explorerLoading}
          selectedId=${openDocId}
          selectedPath=${selectedPathOf(source, target)}
          onOpenId=${id => handleSelectNode(id)}
          onOpenPath=${path => openTarget({path})}
          onRefresh=${refreshCatalogs}
        />
        <main className="workspace-main" aria-label="Proyección activa">
          <${DocumentLoadingNote} sourceLoading=${sourceLoading} activeTab=${activeTab}/>
          <${NoTargetNote} loading=${loading} target=${target} sourceError=${sourceError}/>

          <${DocumentPane} activeTab=${activeTab} source=${source} modeled=${modeled} unmodeled=${unmodeled} nodeData=${nodeData} revisionMismatch=${revisionMismatch} sections=${sections} fields=${fields} focus=${focus} setFocus=${setFocus} graphEdges=${graphEdges} openDocId=${openDocId} fieldDrafts=${fieldDrafts} setFieldDrafts=${setFieldDrafts} editBusy=${editBusy} saveField=${saveField} onMarkSelect=${captureMarkSelection} onOpenLink=${handleOpenLink}/>

          <${GraphLoadingNote} sourceLoading=${sourceLoading} activeTab=${activeTab}/>
          <${CodeLoadingNote} sourceLoading=${sourceLoading} activeTab=${activeTab}/>

          <${GraphPane} source=${source} activeTab=${activeTab} modeled=${modeled} unmodeled=${unmodeled} nodeData=${nodeData} nodeError=${nodeError} revisionMismatch=${revisionMismatch} selectedId=${selectedId} edgeTypeFilter=${edgeTypeFilter} setEdgeTypeFilter=${setEdgeTypeFilter} focus=${focus} setFocus=${setFocus} openDocId=${openDocId} onSelectNode=${handleSelectNode}/>

          <${CodePane} source=${source} activeTab=${activeTab} unmodeled=${unmodeled} nodeData=${nodeData} nodeError=${nodeError} revisionMismatch=${revisionMismatch} focus=${focus} setFocus=${setFocus} openDocId=${openDocId} ranges=${ranges} onRange=${handleRange} onOpenPath=${path => openTarget({path})} onMarkSelect=${captureMarkSelection}/>

          <${ChangesPane} source=${source} activeTab=${activeTab} changesData=${changesData} changesError=${changesError} changesLoading=${changesLoading} onSelectNode=${handleSelectNode}/>
        </main>

        <${WorkspaceSidebar} source=${source} unmodeled=${unmodeled} modeled=${modeled} sourceLoading=${sourceLoading} nodeLoading=${nodeLoading} nodeData=${nodeData} notReady=${notReady} editError=${editError} editConflict=${editConflict} editBusy=${editBusy} reapplyConflict=${reapplyConflict} discardConflict=${discardConflict} relationOptions=${relationOptions} relationChoice=${relationChoice} setRelationChoice=${setRelationChoice} relationTarget=${relationTarget} setRelationTarget=${setRelationTarget} addRelation=${addRelation} removeRelation=${removeRelation} selectedRelationOption=${selectedRelationOption} openDocId=${openDocId} handleSelectNode=${handleSelectNode} handleOpenLink=${handleOpenLink} changesLoading=${changesLoading} changesData=${changesData} changesError=${changesError} prepareRerecord=${prepareRerecord}/> 
      </div>
    </div>
  `;
}

export const workspaceView = {
  id: 'node',
  facet: 'workspace',
  label: 'Workspace',
  component: WorkspaceView,
  shell: {primary: false, workers: 'collapsed'},
  styles: ['/views/workspace/node/workspace.css']
};
