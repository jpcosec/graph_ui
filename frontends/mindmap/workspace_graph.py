"""Mixin de WorkspaceRoutes: workspace_graph."""

import hashlib
from typing import Any
from mindmap.workspace_core import STORE_NO_PREPARADO, WorkspaceError


class GraphMixin:
    def workspace_node(self, ident: str, depth: int = 1) -> dict[str, Any]:
        """Multi-projection data for a selected node."""
        if not self.store_path or not self.store_path.exists() or not self.editor_store:
            raise WorkspaceError('El store no está disponible.', 503)

        if not ident or '..' in ident or ident.startswith(('/', '\\')):
            raise WorkspaceError('Identificador inválido o con intento de escape.', 400)

        doc = self._resolve_document(ident, markdown_only=False)
        canon_id = f"{doc.model_name}:{doc.name}"
        payload = getattr(doc, 'payload', {}) or {}

        # 1. Proyección Document (IR estructurado) desde la lectura única del documento autorizado
        doc_proj = self._build_document_projection(doc, payload)

        # 2. Proyección Graph: load_edge_index sin reconstruir; store no preparado => ok false
        idx, idx_error = self._load_index()
        graph_proj = self._build_graph_neighborhood(canon_id, idx, idx_error, depth)

        # 3. Proyección Code (archivos y fragmentos referenciados de forma segura)
        code_proj = self._build_code_projection(payload, doc)

        # 3b. Anclajes de código del documento: estado y cobertura, solo lectura.
        anchors_proj = self._build_anchors_projection(canon_id, payload, doc)

        # 4. Contexto lateral
        content_hash, content_hash_error = self._content_hash(doc)
        file_revision = hashlib.sha256(doc.data).hexdigest() if doc.data is not None else ''
        incoming, outgoing, relations = self._direct_relations(canon_id, idx, idx_error)
        problems_report = self._check_problems_for_node(canon_id, idx, idx_error)

        context = {
            'id': canon_id,
            'name': doc.name,
            'model_name': doc.model_name,
            'path': str(getattr(doc, 'path', '')),
            'status': payload.get('status', ''),
            'current_node': payload.get('current_node', ''),
            'content_hash': content_hash,
            'content_hash_error': content_hash_error,
            'file_revision': file_revision,
            'file_revision_error': None,
            'documents_error': None,
            'is_degraded': getattr(doc, 'is_degraded', False),
            'degraded_reason': getattr(doc, 'degraded_reason', None),
            'summary': payload.get('summary') or payload.get('rationale') or payload.get('goal') or '',
            'incoming_relations': incoming,
            'outgoing_relations': outgoing,
            'relations_state': relations,
            'problems_report': problems_report,
            'metadata': {
                'tags': getattr(doc, 'semantic_tags', []),
                'pills': payload.get('pills', []),
                'atoms': payload.get('atoms', []),
                'depends_on': payload.get('depends_on', [])
            }
        }

        return {
            'ok': True,
            'node': {
                'id': canon_id,
                'name': doc.name,
                'model_name': doc.model_name,
                'path': str(getattr(doc, 'path', '')),
                'content_hash': content_hash,
                'file_revision': file_revision,
                'is_degraded': getattr(doc, 'is_degraded', False),
            },
            'documents_error': None,
            'projections': {
                'document': doc_proj,
                'graph': graph_proj,
                'code': code_proj,
                'anchors': anchors_proj,
            },
            'context': context
        }

    def _build_document_projection(self, doc: Any, payload: dict[str, Any]) -> dict[str, Any]:
        doc_proj = {'ok': True, 'ir': None, 'payload': payload, 'semantic_tags': getattr(doc, 'semantic_tags', []), 'error': None}
        if doc.extract_error is not None:
            doc_proj['ok'] = False
            doc_proj['error'] = doc.extract_error
        else:
            try:
                doc_proj['ir'] = self._build_ir(doc)
            except Exception as exc:
                doc_proj['ok'] = False
                doc_proj['error'] = str(exc)
        return doc_proj

    @staticmethod
    def _content_hash(doc: Any) -> tuple[Any, str | None]:
        from sldb.api.documents.document_serialization import doc_version
        try:
            return doc_version(doc), None
        except Exception as exc:
            return None, str(exc)

    def _direct_relations(self, canon_id: str, idx: Any, idx_error: str | None):
        relations, edges_all = self._document_relations_state(canon_id, idx, idx_error)
        if not relations['ok']:
            return None, None, relations
        # Del índice, no del grafo: el grafo puede bloquearse por un stale a dos saltos
        # que no toca las relaciones directas.
        incoming = [e for e in edges_all if e['target'] == canon_id]
        outgoing = [e for e in edges_all if e['source'] == canon_id]
        return incoming, outgoing, relations

    @staticmethod
    def _relations_state(idx: Any, idx_error: str | None) -> dict[str, Any]:
        """Estado de las relaciones: ok, o store_no_preparado con la lista stale, o error."""
        if idx is None:
            return {'ok': False, 'estado': 'error_indice', 'stale': [], 'error': idx_error}
        stale = list(getattr(idx, 'stale', []) or [])
        if stale:
            return {
                'ok': False, 'estado': STORE_NO_PREPARADO, 'stale': stale,
                'error': 'El store no está preparado: el índice de aristas está desactualizado. '
                         'La preparación (rebuild_edges) es explícita y externa a la petición.',
            }
        return {'ok': True, 'estado': 'ok', 'stale': [], 'error': None}

    @staticmethod
    def _blocking_stale(stale: list[str], idx: Any, nodes: Any) -> list[str]:
        """Los stale que bloquean un recorte del índice que cubre `nodes`.

        Bloquea un stale dentro del recorte (sus aristas no son confiables ahí) o uno cuyo nodo
        falta del índice: sin shard, sldb descarta como colgantes las aristas hacia él, así que
        no se puede probar que esté fuera. Ante la duda, se bloquea.
        """
        unplaced = [sid for sid in stale if f'sldb://document/{sid}' not in idx.nodes]
        touched = [sid for sid in stale if sid in nodes]
        return touched + [sid for sid in unplaced if sid not in touched]

    def _document_relations_state(self, canon_id: str, idx: Any, idx_error: str | None) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        """Estado de las relaciones directas de un documento y las aristas del índice.

        Mismo criterio que el grafo de la vecindad: un stale bloquea si toca al documento o a
        sus vecinos directos, o si su nodo falta del índice. Si queda fuera, las relaciones
        salen ok con `stale` como aviso. Un stale ajeno ya no tumba las relaciones de los sanos.
        """
        state = self._relations_state(idx, idx_error)
        if idx is None:
            return state, []
        try:
            edges = self._document_edges(idx)
        except Exception as exc:
            return {'ok': False, 'estado': 'error_indice', 'stale': state['stale'], 'error': str(exc)}, []
        if state['ok']:
            return state, edges
        nodes = {canon_id}
        for edge in edges:
            if edge['source'] == canon_id:
                nodes.add(edge['target'])
            elif edge['target'] == canon_id:
                nodes.add(edge['source'])
        if self._blocking_stale(state['stale'], idx, nodes):
            return state, []
        return {'ok': True, 'estado': 'ok', 'stale': state['stale'], 'error': None}, edges

    @staticmethod
    def _document_edges(idx: Any) -> list[dict[str, Any]]:
        """Aristas documento-a-documento del índice, sin reconstruir.

        La deduplicación por (source, target, type, relation_doc) no descarta procedencias:
        cada arista conserva en `provenance` la metadata de todos los registros del índice
        que la originan. Cada procedencia lleva `owner`: el documento cuyo campo la declara
        (el source del registro, para origen schema); relation_doc y structural no tienen
        campo ni dueño (`owner` None).
        """
        prefix = 'sldb://document/'
        merged: dict[tuple, dict[str, Any]] = {}
        for rec in idx.edges:
            if not (rec.source.startswith(prefix) and rec.target.startswith(prefix)):
                continue
            meta = dict(rec.metadata or {})
            relation_doc = meta.get('relation_doc')
            source, target = rec.source[len(prefix):], rec.target[len(prefix):]
            key = (source, target, rec.relation, relation_doc)
            edge = merged.get(key)
            if edge is None:
                edge = {
                    'source': source,
                    'target': target,
                    'type': rec.relation,
                    'origin': str(meta.get('origin', '')),
                    'relationDoc': relation_doc,
                    'provenance': [],
                }
                merged[key] = edge
            prov = {k: v for k, v in meta.items() if k != 'relation_doc'}
            prov['owner'] = source if (meta.get('origin') == 'schema' and meta.get('field')) else None
            if prov not in edge['provenance']:
                edge['provenance'].append(prov)
        return list(merged.values())

    def _node_label(self, entry: dict[str, str] | None, fallback_name: str, models: dict[str, Any]) -> tuple[str, str, str]:
        """(título, status, estado) de un vecino; lee solo si pasa las guardias de ruta."""
        if entry is None:
            return fallback_name, '', 'no_listado'
        try:
            _, _, data = self._read_authorized(entry['path'], markdown_only=False)
        except WorkspaceError as exc:
            return fallback_name, '', exc.estado or 'error_lectura'
        text, _ = self._decode(data)
        try:
            payload, _ = self._extract_payload(entry['model'], text, models)
        except Exception:
            return fallback_name, '', 'error_lectura'
        return payload.get('title') or payload.get('name') or fallback_name, payload.get('status', ''), 'ok'

    def _build_graph_neighborhood(self, root_id: str, idx: Any, idx_error: str | None, depth: int) -> dict[str, Any]:
        """Vecindad del nodo a `depth` saltos, leída del índice sin reconstruirlo.

        Un documento atrasado (stale) bloquea el grafo si cae dentro de la vecindad (sus
        aristas no son confiables ahí) o si su nodo falta del índice (sin shard no se puede
        probar que esté fuera). Si está fuera, la vecindad se entrega con `stale`
        como aviso, porque las aristas que declaran esos documentos (por ejemplo, una nueva
        hacia este nodo) pueden faltar. Desde sldb GO04 (d7eefdeb), cualquier edición
        externa deja stale su documento, y un documento roto no se prepara; bloquear todo el
        grafo por uno ajeno tumbaba el de los sanos.
        """
        state = self._relations_state(idx, idx_error)
        if idx is None:
            return {
                'ok': False, 'depth': depth, 'nodes': [], 'edges': [],
                'estado': state['estado'], 'stale': state['stale'], 'error': state['error'],
            }
        stale = state['stale']
        try:
            adj = self._adjacency(self._document_edges(idx))
            visited_nodes = self._neighborhood_visited(adj, root_id, depth)
            # Un stale sin nodo en el índice (su shard falta) no se puede ubicar: se bloquea,
            # como antes de a1 (ver _blocking_stale).
            if self._blocking_stale(stale, idx, visited_nodes):
                return {
                    'ok': False, 'depth': depth, 'nodes': [], 'edges': [],
                    'estado': state['estado'], 'stale': stale, 'error': state['error'],
                }
            return {
                'ok': True,
                'depth': depth,
                'nodes': self._neighborhood_nodes(visited_nodes),
                'edges': self._neighborhood_edges(adj, visited_nodes),
                'estado': 'ok',
                'stale': stale,
                'error': None
            }
        except Exception as exc:
            return {
                'ok': False,
                'depth': depth,
                'nodes': [],
                'edges': [],
                'error': str(exc)
            }

    @staticmethod
    def _adjacency(edges) -> dict[str, list[Any]]:
        adj: dict[str, list[Any]] = {}
        for edge in edges:
            adj.setdefault(edge['source'], []).append(edge)
            adj.setdefault(edge['target'], []).append(edge)
        return adj

    @staticmethod
    def _neighborhood_visited(adj, root_id, depth) -> dict[str, int]:
        visited_nodes: dict[str, int] = {root_id: 0}
        current_level = {root_id}
        for current_depth in range(1, depth + 1):
            next_level = set()
            for nid in current_level:
                for edge in adj.get(nid, []):
                    neighbor = edge['target'] if edge['source'] == nid else edge['source']
                    if neighbor not in visited_nodes:
                        visited_nodes[neighbor] = current_depth
                        next_level.add(neighbor)
            current_level = next_level
        return visited_nodes

    @staticmethod
    def _neighborhood_edges(adj, visited_nodes) -> list[Any]:
        # Filtrar aristas cuyos dos extremos estén en visited_nodes
        seen_edges = set()
        neighborhood_edges = []
        for nid in visited_nodes:
            for edge in adj.get(nid, []):
                if edge['source'] in visited_nodes and edge['target'] in visited_nodes:
                    edge_key = (edge['source'], edge['target'], edge['type'], edge['relationDoc'])
                    if edge_key not in seen_edges:
                        seen_edges.add(edge_key)
                        neighborhood_edges.append(edge)
        return neighborhood_edges

    def _neighborhood_nodes(self, visited_nodes) -> list[dict[str, Any]]:
        by_id = {f"{e['model']}:{e['name']}": e for e in self._indexed()}
        models: dict[str, Any] = {}
        nodes = []
        for nid, hop in visited_nodes.items():
            m_name, n_name = nid.split(':', 1) if ':' in nid else ('', nid)
            title, status, estado = self._node_label(by_id.get(nid), n_name, models)
            nodes.append({
                'id': nid, 'name': n_name, 'model_name': m_name,
                'title': title, 'status': status, 'estado': estado, 'depth': hop,
            })
        return nodes

    def _build_code_projection(self, payload: dict[str, Any], doc: Any = None) -> dict[str, Any]:
        if getattr(doc, 'is_degraded', False):
            reason = getattr(doc, 'degraded_reason', None) or 'Documento corrupto en disco (payload no disponible).'
            return {
                'ok': False,
                'files': [],
                'total': 0,
                'error': f'Código no disponible: {reason}'
            }

        # Cada referencia conserva campo y posición 0-based en la lista original del campo
        # (contando los elementos omitidos) antes de concatenar files y references.
        doc_id = f"{getattr(doc, 'model_name', '')}:{getattr(doc, 'name', '')}" if doc is not None else ''
        inspected = []
        for field in ('files', 'references'):
            values = payload.get(field)
            if not isinstance(values, list):
                continue
            for position, ref in enumerate(values):
                if not isinstance(ref, str) or not ref.strip():
                    continue
                item = self._inspect_file_reference(ref.strip())
                item.update({'doc': doc_id, 'field': field, 'position': position, 'value': ref})
                inspected.append(item)

        return {
            'ok': True,
            'files': inspected,
            'total': len(inspected),
            'error': None
        }

    def _build_anchors_projection(self, canon_id: str, payload: dict[str, Any], doc: Any) -> dict[str, Any]:
        """Anclajes (de código o de texto) que cubren el documento, con estado y cobertura por fuente.

        Solo lectura, por la API pública de anclajes de sldb (``sldb.api.anchors``):
        ``anchors_covering`` dice qué ``CodeAnchorDoc`` cubren el documento leyendo
        solo el índice del store —sin abrir cuerpos ni cargar el runtime, así que
        ningún documento prohibido por las guardias se abre para decidir la cobertura—
        y ``anchor_status`` da el estado de cada ancla desde su payload y el texto de
        la fuente que este backend ya leyó tras las guardias de abajo (dentro del repo
        y fuera del gitignore); cada ``CodeAnchorDoc`` se lee solo tras
        ``_read_authorized``. La cobertura por fuente se agrupa como
        ``GET /anchors/coverage`` sobre las fuentes de las anclas que cubren.
        Un ``changed`` es una alerta (``level: alert``), no un error: la proyección
        responde ``ok: true`` igual. Nunca escribe anclajes.
        """
        try:
            entries = [e for e in self._indexed() if e['model'] == 'CodeAnchorDoc']
            if not entries:
                return {'ok': True, 'anchors': [], 'coverage': [], 'error': None}
            from sldb.api.anchors import anchors_covering

            covering: dict[str, str] = {}
            for item in anchors_covering(self.store_path, canon_id):
                name = item['doc'].partition(':')[2]
                # `anchors_covering` viene ordenado por (doc, via): la primera vía
                # de cada ancla es la que el inspector mostró siempre.
                covering.setdefault(name, item['via'])
            all_anchors = self._all_anchor_reports(entries)
            anchors = [
                anchor | {'via': covering[anchor['document']]}
                for anchor in all_anchors
                if anchor['document'] in covering
            ]
            sources = {a['source'] for a in anchors}
            grouped: dict[str, dict[str, Any]] = {}
            for anchor in all_anchors:
                if anchor['source'] not in sources:
                    continue
                slot = grouped.setdefault(anchor['source'], {'source': anchor['source'], 'total': 0, 'by_state': {}})
                slot['total'] += 1
                slot['by_state'][anchor['state']] = slot['by_state'].get(anchor['state'], 0) + 1
            coverage = [grouped[s] for s in sorted(grouped)]
            return {'ok': True, 'anchors': anchors, 'coverage': coverage, 'error': None}
        except Exception as exc:
            return {'ok': False, 'anchors': [], 'coverage': [], 'error': str(exc)}

    @staticmethod
    def _anchor_ref_parts(ref: str) -> tuple[str, str] | None:
        """`(fuente, nodo)` de una ref de ancla de código o de texto, con `sldb.api.parse_anchor_ref`."""
        from sldb.api import parse_anchor_ref

        parsed = parse_anchor_ref(ref) if isinstance(ref, str) else None
        return (parsed['source'], parsed['node']) if parsed else None

    def _all_anchor_reports(self, entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Todos los ``CodeAnchorDoc`` indexados con su estado, leídos tras las guardias.

        Cada ancla se lee solo tras ``_read_authorized`` y su fuente solo tras las
        guardias de ``_anchor_report``; un ancla no autorizada se omite, nunca se abre.
        """
        models: dict[str, Any] = {}
        all_anchors: list[dict[str, Any]] = []
        for entry in entries:
            try:
                _, _, data = self._read_authorized(entry['path'], markdown_only=False)
                text, _ = self._decode(data)
                anchor_payload, _ = self._extract_payload('CodeAnchorDoc', text, models)
            except Exception:
                continue
            ref = str(anchor_payload.get('ref', ''))
            parsed = self._anchor_ref_parts(ref)
            source, symbol = parsed if parsed is not None else (ref, '')
            report = self._anchor_report(entry['name'], ref, anchor_payload)
            all_anchors.append({**report, 'source': source, 'symbol': symbol})
        return all_anchors

    @staticmethod
    def _dependents_of(document_id: str, edges: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Documentos que dependen de `document_id` a 1-2 saltos (aristas entrantes del índice)."""
        incoming: dict[str, list[dict[str, Any]]] = {}
        for edge in edges:
            incoming.setdefault(edge['target'], []).append(edge)
        found: list[dict[str, Any]] = []
        seen = {document_id}
        frontier = {document_id}
        for depth in (1, 2):
            next_frontier: set[str] = set()
            for current in sorted(frontier):
                for edge in incoming.get(current, []):
                    dependent = edge['source']
                    if dependent in seen:
                        continue
                    seen.add(dependent)
                    next_frontier.add(dependent)
                    found.append({
                        'id': dependent, 'depth': depth, 'relation': edge.get('type', ''),
                        'edge': {'source': edge['source'], 'target': edge['target'], 'type': edge.get('type', '')},
                    })
            frontier = next_frontier
            if not frontier:
                break
        return sorted(found, key=lambda d: (d['depth'], d['id'], d['relation']))
