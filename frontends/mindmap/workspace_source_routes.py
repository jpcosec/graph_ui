"""Mixin de WorkspaceRoutes: workspace_source_routes."""

import hashlib
import re
import subprocess
from pathlib import Path
from typing import Any
from mindmap.workspace_core import ANCLA_INEXISTENTE, MAX_CODE_BYTES, ResolvedNodeDoc, SOURCE_STATE_HTTP, TEXT_EXTENSIONS, WorkspaceError, _EXTERNAL_PREFIXES, _LinkContext


class SourceMixin:
    def _is_gitignored(self, resolved: Path) -> tuple[bool, str]:
        """Verifica si un archivo está ignorado por git, distinguiendo repositorios válidos y fallando cerrado."""
        if not self.repo_root:
            return False, ""
        dot_git = self.repo_root / '.git'
        if not dot_git.exists():
            return False, ""  # No es un repo git: no hay .gitignore que evaluar
        try:
            res = subprocess.run(
                ['git', '-C', str(self.repo_root), 'check-ignore', '-q', str(resolved)],
                capture_output=True,
                timeout=2
            )
            if res.returncode == 0:
                return True, "Archivo ignorado por .gitignore."
            if res.returncode == 1:
                return False, ""
            return True, f"Acceso restringido: verificación git falló (código {res.returncode})."
        except Exception as exc:
            return True, f"Acceso restringido: error al ejecutar git check-ignore ({exc})."

    def _inspect_file_reference(self, ref: str) -> dict[str, Any]:
        """Clasifica una referencia a archivo sin filtrar en silencio y protegiendo fronteras."""
        # Detectar URLs externas o identificadores de modelo/lógicos explícitos
        if ref.startswith(('http://', 'https://')):
            return {'reference': ref, 'status': 'no_es_ruta', 'message': 'URL externa.'}

        # Desglosar posible fragmento de línea `:123`
        fragment_line = None
        path_str = ref
        m = re.match(r'^(.*):(\d+)$', ref)
        if m:
            path_str = m.group(1)
            fragment_line = int(m.group(2))

        candidate = Path(path_str)

        # Si no parece ruta y no existe en disco, clasificar como no_es_ruta
        if not self.repo_root:
            return {'reference': ref, 'status': 'sin_repo_root', 'message': 'No se configuró repo_root.'}

        if candidate.is_absolute():
            resolved = candidate.resolve()
        else:
            resolved = (self.repo_root / candidate).resolve()

        # Si no existe en disco ni como ruta relativa ni absoluta, verificar si parece ruta
        if not resolved.exists():
            return self._inspect_missing(ref, path_str, candidate, resolved)

        # Comprobar si escapa del repositorio (symlink hacia afuera o ruta absoluta externa)
        if not resolved.is_relative_to(self.repo_root):
            return {'reference': ref, 'path': str(candidate), 'status': 'fuera_del_repo', 'message': 'La ruta o enlace simbólico escapa del repositorio.'}
        return self._inspect_present(ref, resolved, fragment_line)

    def _inspect_present(self, ref, resolved, fragment_line) -> dict[str, Any]:
        # Comprobar archivos protegidos (.git o gitignored)
        rel_path = resolved.relative_to(self.repo_root)
        if '.git' in rel_path.parts:
            return {'reference': ref, 'path': str(rel_path), 'status': 'protegido', 'message': 'Ruta interna de control de versiones .git.'}
        # Comprobar git check-ignore con política segura
        is_ignored, ignore_msg = self._is_gitignored(resolved)
        if is_ignored:
            return {'reference': ref, 'path': str(rel_path), 'status': 'protegido', 'message': ignore_msg}
        if resolved.is_dir():
            return {'reference': ref, 'path': str(rel_path), 'status': 'directorio', 'message': 'Es un directorio, no un archivo de código.'}
        return self._inspect_existing_file(ref, resolved, rel_path, fragment_line)

    def _inspect_missing(self, ref, path_str, candidate, resolved) -> dict[str, Any]:
        # Si contiene / o tiene extension comun, es una ruta inexistente
        if '/' not in path_str and candidate.suffix not in TEXT_EXTENSIONS and '.' not in candidate.name:
            return {'reference': ref, 'status': 'no_es_ruta', 'message': 'Referencia lógica o de modelo.'}
        # Comprobar seguridad de frontera aun si no existe
        if not resolved.is_relative_to(self.repo_root):
            return {'reference': ref, 'path': str(candidate), 'status': 'fuera_del_repo', 'message': 'La ruta escapa del repositorio.'}
        return {'reference': ref, 'path': str(candidate), 'status': 'no_existe', 'message': 'El archivo o directorio no existe.'}

    def _inspect_existing_file(self, ref, resolved, rel_path, fragment_line) -> dict[str, Any]:
        try:
            stat = resolved.stat()
            if stat.st_size > MAX_CODE_BYTES:
                return {'reference': ref, 'path': str(rel_path), 'size': stat.st_size, 'status': 'demasiado_grande', 'message': f'Excede el límite de {MAX_CODE_BYTES // 1024} KB.'}
            content_bytes = resolved.read_bytes()
            if b'\x00' in content_bytes:
                return {'reference': ref, 'path': str(rel_path), 'status': 'binario', 'message': 'Archivo binario no visualizable como texto.'}
            # Detección de encoding limpio
            has_replacement = False
            try:
                text = content_bytes.decode('utf-8')
            except UnicodeDecodeError:
                text = content_bytes.decode('utf-8', errors='replace')
                has_replacement = True
            lines = text.splitlines()
            language = TEXT_EXTENSIONS.get(resolved.suffix.lower(), 'text')
            res_dict = {
                'reference': ref, 'path': str(rel_path), 'status': 'ok',
                'language': language, 'content': text, 'line_count': len(lines),
                'size': stat.st_size,
                'encoding': 'utf-8' if not has_replacement else 'utf-8-replaced',
            }
            if fragment_line is not None:
                res_dict['fragment_line'] = fragment_line
                # Extraer fragmento alrededor de la línea solicitada (+/- 5 líneas)
                start_l = max(1, fragment_line - 5)
                end_l = min(len(lines), fragment_line + 5)
                res_dict['fragment_content'] = '\n'.join(lines[start_l - 1:end_l])
                res_dict['fragment_span'] = [start_l, end_l]
            return res_dict
        except Exception as exc:
            return {'reference': ref, 'status': 'error_lectura', 'message': str(exc)}

    # ------------------------------------------------------------------
    # WS13.1: lector de fuente (GET /api/workspace/source). Solo lectura.
    # ------------------------------------------------------------------
    def _guard_path(self, path_str: str, markdown_only: bool = True, ignored: tuple[set[str], str | None] | None = None) -> tuple[Path, str]:
        """Guardias generales de lectura de archivo (navegacion §3.3), mismos estados que
        _inspect_file_reference. Devuelve (ruta resuelta, ruta relativa con /) o lanza
        WorkspaceError con `estado`. No abre el archivo. `markdown_only` es el criterio de
        /source y de los destinos de enlace; no se aplica a la identidad de /node ni /nodes."""
        def fail(estado: str, message: str):
            raise WorkspaceError(message, SOURCE_STATE_HTTP[estado], estado)

        if not self.repo_root:
            fail('sin_repo_root', 'No se configuró repo_root.')
        if not path_str or '\x00' in path_str:
            raise WorkspaceError('Ruta inválida.', 400, 'ruta_invalida')
        candidate = Path(path_str)
        resolved = candidate.resolve() if candidate.is_absolute() else (self.repo_root / candidate).resolve()
        if not resolved.is_relative_to(self.repo_root):
            fail('fuera_del_repo', 'La ruta o enlace simbólico escapa del repositorio.')
        rel = resolved.relative_to(self.repo_root)
        rel_str = rel.as_posix()
        if '.git' in rel.parts:
            fail('protegido', 'Ruta interna de control de versiones .git.')
        if not resolved.exists():
            fail('no_existe', 'El archivo no existe.')
        is_ignored, ignore_msg = self._guard_ignored(resolved, rel_str, ignored)
        if is_ignored:
            fail('protegido', ignore_msg)
        if resolved.is_dir():
            fail('directorio', 'Es un directorio, no un documento.')
        if markdown_only and resolved.suffix.lower() != '.md':
            fail('no_markdown', 'Solo se abren documentos Markdown (.md).')
        return resolved, rel_str

    def _guard_ignored(self, resolved: Path, rel_str: str, ignored) -> tuple[bool, str]:
        if ignored is None:
            return self._is_gitignored(resolved)
        # Resultado de la unica invocacion de check-ignore del listado (fallo cerrado).
        ignored_set, ignore_error = ignored
        is_ignored = ignore_error is not None or rel_str in ignored_set
        ignore_msg = f'Acceso restringido: {ignore_error}' if ignore_error else 'Archivo ignorado por .gitignore.'
        return is_ignored, ignore_msg

    def _guard_markdown_file(self, path_str: str) -> tuple[Path, str]:
        return self._guard_path(path_str, True)

    def _read_authorized(self, path_str: str, markdown_only: bool = True) -> tuple[Path, str, bytes]:
        """Guardias de ruta y solo después la lectura única de los bytes."""
        resolved, rel = self._guard_path(path_str, markdown_only)
        data, _ = self._read_markdown_bytes(resolved)
        return resolved, rel, data

    def _read_markdown_bytes(self, resolved: Path) -> tuple[bytes, int]:
        """Lee los bytes una sola vez, con tope y rechazo de binarios."""
        try:
            size = resolved.stat().st_size
            if size > MAX_CODE_BYTES:
                raise WorkspaceError(f'Excede el límite de {MAX_CODE_BYTES // 1024} KB.', 413, 'demasiado_grande')
            data = resolved.read_bytes()
        except WorkspaceError:
            raise
        except OSError as exc:
            raise WorkspaceError(f'Fallo de lectura: {exc}', 500, 'error_lectura')
        if len(data) > MAX_CODE_BYTES:
            raise WorkspaceError(f'Excede el límite de {MAX_CODE_BYTES // 1024} KB.', 413, 'demasiado_grande')
        if b'\x00' in data:
            raise WorkspaceError('Archivo binario no visualizable como texto.', 415, 'binario')
        return data, len(data)

    def _tracked_status(self, rel_or_ref: str):
        """doc_status del store para 'local:'+ref. None si la consulta falla (no rastreado)."""
        from sldb.api.stores.doc_status import doc_status
        try:
            return doc_status(self.store_path, 'local:' + rel_or_ref)
        except Exception:
            return None

    def workspace_source(self, ident: str, path_param: str) -> dict[str, Any]:
        """Render y fuente cruda del mismo origen para un Markdown modelado o no modelado.

        Orden: identidad desde índices, guardias de ruta, y solo entonces la lectura única de
        los bytes del documento autorizado. No se abre ningún otro documento indexado."""
        if not self.store_path or not self.store_path.exists():
            raise WorkspaceError('El store no está disponible.', 503)
        if not self.repo_root:
            raise WorkspaceError('No se configuró repo_root.', 503, 'sin_repo_root')
        requested, doc, model_name, name, rel_str, data = self._source_resolve(ident, path_param)
        modeled = model_name is not None
        revision = hashlib.sha256(data).hexdigest()
        text, replaced = self._decode(data)
        ir, ir_error, fields, sections = self._source_ir(doc, modeled, text)
        canon_id = f'{model_name}:{name}' if modeled else None
        links = self._resolve_links(text, rel_str, canon_id, rel_str)
        context = self._source_context(canon_id, model_name, name, rel_str, revision)
        extracted = doc is not None and doc.extract_error is None
        descriptor = None
        if extracted:
            descriptor = {'payload': doc.payload or {}, 'semantic_tags': doc.semantic_tags or []}
        return {
            'ok': True,
            'identity': {
                'kind': 'modeled' if modeled else 'unmodeled',
                'id': canon_id,
                'model_name': model_name,
                'name': name,
                'repo': 'local',
                'path': rel_str,
                'requested': requested,
            },
            'revision': revision,
            'size': len(data),
            'encoding': 'utf-8-replaced' if replaced else 'utf-8',
            'line_count': len(text.splitlines()),
            'text': text,
            'sections': sections,
            'fields': fields,
            'ir': ir,
            'ir_error': ir_error,
            'descriptor': descriptor,
            'degraded': bool(modeled and not extracted),
            'degraded_reason': doc.extract_error if (modeled and not extracted) else None,
            'links': links,
            'context': context,
        }

    def _source_resolve(self, ident, path_param):
        requested: dict[str, str] = {}
        doc: ResolvedNodeDoc | None = None
        model_name = name = None
        if ident:
            if '..' in ident or ident.startswith(('/', '\\')):
                raise WorkspaceError('Identificador inválido o con intento de escape.', 400)
            if not self.editor_store:
                raise WorkspaceError('El store no está disponible.', 503)
            requested['id'] = ident
            doc = self._resolve_document(ident, markdown_only=True)
            if doc.data is None or not doc.path:
                raise WorkspaceError('El documento no tiene archivo en disco.', 404, 'no_existe')
            model_name, name = doc.model_name, doc.name
            rel_str, data = doc.path, doc.data
        else:
            requested['path'] = path_param
            resolved, rel_str = self._guard_markdown_file(path_param)
            status = self._tracked_status(rel_str)
            if status is not None and status.status == 'ambiguous':
                raise WorkspaceError(f'La ruta {rel_str} es ambigua en el store; use Model:name.', 409, 'ambiguous')
            data, _ = self._read_markdown_bytes(resolved)
            if status is not None and status.status == 'ok':
                model_name, name = status.model, status.name
                doc = self._materialize(model_name, name, rel_str, data)
        return requested, doc, model_name, name, rel_str, data

    def _source_ir(self, doc, modeled, text):
        ir = None
        ir_error = None
        fields: list[dict[str, Any]] = []
        sections: list[dict[str, Any]] = []
        extracted = doc is not None and doc.extract_error is None
        if extracted:
            try:
                ir = self._build_ir(doc)
            except Exception as exc:
                ir_error = str(exc)
        elif modeled:
            ir_error = f'Documento degradado: {doc.extract_error}'
        if ir is not None:
            sections = self._sections_from_ir(ir.get('structure') or [])
            fields = self._source_fields(ir)
        else:
            sections = self._sections_from_text(text)
        return ir, ir_error, fields, sections

    def _source_fields(self, ir):
        fields: list[dict[str, Any]] = []
        for node in ir.get('nodes') or []:
            if node.get('kind') == 'field':
                span = node.get('span') or {}
                has_span = span.get('line_start') is not None or span.get('line_end') is not None
                fields.append({
                    'field_path': node.get('field_path') or node.get('name'),
                    'value': node.get('value'),
                    'span': {'line_start': span.get('line_start'), 'line_end': span.get('line_end')} if has_span else None,
                })
        return fields

    @staticmethod
    def _sections_from_ir(structure: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []

        def walk(items: list[dict[str, Any]]) -> None:
            for item in items:
                meta = item.get('metadata') or {}
                span = item.get('span') or {}
                out.append({
                    'title': item.get('title') or item.get('name') or '',
                    'slug': meta.get('slug') or '',
                    'level': meta.get('level'),
                    'path': item.get('name') or '',
                    'line_start': span.get('line_start'),
                    'line_end': span.get('line_end'),
                })
                walk(item.get('children') or [])
        walk(structure)
        return out

    @staticmethod
    def _sections_from_text(text: str) -> list[dict[str, Any]]:
        """Secciones de un Markdown no modelado con extract_sections de sldb, sobre la misma lectura."""
        from sldb.api.records.extract import extract_sections
        return [
            {'title': s.title, 'slug': s.slug, 'level': s.level, 'path': s.path,
             'line_start': s.line_start, 'line_end': s.line_end}
            for s in extract_sections(text)
        ]

    def _source_context(self, canon_id: str | None, model_name: str | None, name: str | None, rel: str, revision: str) -> dict[str, Any]:
        context: dict[str, Any] = {
            'id': canon_id, 'name': name, 'model_name': model_name, 'repo': 'local',
            'path': rel, 'revision': revision,
            'incoming_relations': None, 'outgoing_relations': None, 'relations_error': None,
            'relations_absent': None, 'relations_state': None,
        }
        if canon_id is None:
            context['relations_absent'] = 'Documento no modelado: no está en el store, sin relaciones.'
            return context
        idx, idx_error = self._load_index()
        state, edges = self._document_relations_state(canon_id, idx, idx_error)
        context['relations_state'] = state
        if not state['ok']:
            context['relations_error'] = state['error']
            return context
        context['incoming_relations'] = [e for e in edges if e['target'] == canon_id]
        context['outgoing_relations'] = [e for e in edges if e['source'] == canon_id]
        return context

    def _resolve_links(self, text: str, doc_rel: str, own_id: str | None, own_path: str) -> list[dict[str, Any]]:
        """Resuelve los enlaces [[...]] del texto contra el desk propio.

        Orden: parse_links, split_anchor, clasificar prefijo. `local:` se retira una vez. Un
        destino con ancla se lee solo tras las guardias de su ruta (lectura autorizada) para
        comprobar la sección con extract_section; el propio documento usa el texto ya leído.
        """
        from sldb.links import parse_links
        from sldb.links.sections import split_anchor

        lines = text.splitlines()
        results: list[dict[str, Any]] = []
        seen: set[str] = set()
        for pl in parse_links(text):
            if pl.raw in seen:
                continue
            seen.add(pl.raw)
            line = next((i + 1 for i, text_line in enumerate(lines) if pl.raw in text_line), None)
            entry = {
                'raw': pl.raw, 'target': pl.target, 'kind': pl.kind, 'predicate': pl.predicate,
                'line': line, 'anchor': None, 'status': 'roto', 'cause': '', 'open': None,
                'origin': {'doc': own_id or own_path, 'path': doc_rel, 'line': line},
            }
            base, anchor = split_anchor(pl.target)
            entry['anchor'] = anchor
            self._classify_link(entry, base, _LinkContext(doc_rel, own_id, own_path, text))
            results.append(entry)
        return results

    def _check_anchor(self, entry: dict[str, Any], markdown: str | None, where: str) -> bool:
        """Falso (y marca la referencia rota) si la sección no existe en el destino."""
        from sldb.links.sections import extract_section

        anchor = entry.get('anchor')
        if anchor is None:
            return True
        if markdown is not None and extract_section(markdown, anchor) is not None:
            return True
        entry.update(
            status='roto', estado=ANCLA_INEXISTENTE, open=None,
            cause=f'La sección «{anchor}» no existe en {where}.',
        )
        return False

    def _classify_link(self, entry: dict[str, Any], base: str, context: _LinkContext) -> None:
        doc_rel, own_id, own_path, own_text = context.doc_rel, context.own_id, context.own_path, context.own_text
        if base.startswith(_EXTERNAL_PREFIXES):
            entry.update(status='externo', cause='Enlace externo: se muestra, no se abre ni se lee.')
            return
        if base.startswith('local:'):
            base = base[len('local:'):]
        if base == '':
            # ancla del propio documento: se comprueba sobre el texto ya leído
            if self._check_anchor(entry, own_text, 'el propio documento'):
                entry['status'] = 'ok'
                entry['open'] = {'id': own_id} if own_id else {'path': own_path}
            return
        tracked = self._tracked_status(base)
        if tracked is not None and tracked.status == 'ambiguous':
            entry.update(status='roto', cause='Destino ambiguo en el store; use Model/name.', estado='ambiguous')
            return
        if tracked is not None and tracked.status == 'ok':
            self._classify_tracked(entry, tracked)
            return
        self._classify_unmodeled(entry, base, doc_rel)

    def _classify_tracked(self, entry, tracked) -> None:
        tpath = tracked.path or ''
        try:
            _, _, tdata = self._read_destination(tpath, entry)
        except WorkspaceError as exc:
            entry.update(status='roto', cause=str(exc), estado=exc.estado)
            return
        if not self._check_anchor(entry, tdata, tpath):
            return
        entry['status'] = 'ok'
        entry['open'] = {'id': f'{tracked.model}:{tracked.name}'}
        entry['path'] = tpath

    def _classify_unmodeled(self, entry, base, doc_rel) -> None:
        # No modelado: relativo al directorio del documento y luego al root del repo.
        doc_dir = Path(doc_rel).parent.as_posix()
        candidates = []
        if doc_dir not in ('', '.'):
            candidates.append(f'{doc_dir}/{base}')
        candidates.append(base)
        last_exc: WorkspaceError | None = None
        for cand in candidates:
            try:
                _, rel, tdata = self._read_destination(cand, entry)
            except WorkspaceError as exc:
                if exc.estado == 'no_existe':
                    last_exc = last_exc or exc
                    continue
                entry.update(status='no_markdown' if exc.estado == 'no_markdown' else 'roto', cause=str(exc), estado=exc.estado, path=cand)
                return
            if not self._check_anchor(entry, tdata, rel):
                entry['path'] = rel
                return
            again = self._tracked_status(rel)
            entry['open'] = {'id': f'{again.model}:{again.name}'} if again is not None and again.status == 'ok' else {'path': rel}
            entry['status'] = 'ok'
            entry['path'] = rel
            return
        entry.update(status='roto', cause='El destino no existe en el desk.', estado='no_existe')

    def _read_destination(self, path_str: str, entry: dict[str, Any]) -> tuple[Path, str, str | None]:
        """Guardias del destino y, solo si el enlace lleva ancla, su lectura autorizada.

        Sin ancla no se abre el destino (devuelve texto None). Con ancla, el texto decodificado
        de la lectura protegida."""
        resolved, rel = self._guard_markdown_file(path_str)
        if entry.get('anchor') is None:
            return resolved, rel, None
        data, _ = self._read_markdown_bytes(resolved)
        text, _ = self._decode(data)
        return resolved, rel, text

    def _check_problems_for_node(self, canon_id: str, idx: Any = None, idx_error: str | None = None) -> dict[str, Any]:
        """Comprueba problemas reportados por el índice de aristas de SLDB para este nodo."""
        if not self.store_path or not self.store_path.exists():
            return {'ok': False, 'problems': [], 'store_problems_count': 0, 'error': 'Store no disponible'}
        if idx is None:
            return {'ok': False, 'problems': [], 'store_problems_count': 0, 'error': idx_error or 'Índice de aristas no disponible'}
        try:
            raw_problems = list(getattr(idx, 'problems', []) or [])
            node_name = canon_id.split(':', 1)[1] if ':' in canon_id else canon_id

            matched_problems = []
            for prob in raw_problems:
                if not isinstance(prob, str):
                    continue
                # El formato de sldb para aristas rechazadas es:
                # relation '<rel>': <source|target> '<Model:name>' is not a tracked document
                if (
                    f"'{canon_id}'" in prob
                    or f"'{node_name}'" in prob
                    or prob.startswith(f"relation '{node_name}':")
                    or prob.startswith(f"relation '{canon_id}':")
                ):
                    matched_problems.append(prob)

            return {
                'ok': len(matched_problems) == 0,
                'problems': matched_problems,
                'store_problems_count': len(raw_problems),
                'error': None
            }
        except Exception as exc:
            return {'ok': False, 'problems': [], 'store_problems_count': 0, 'error': str(exc)}
