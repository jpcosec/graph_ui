"""Mixin de WorkspaceRoutes: workspace_explorer."""

import os
import re
import subprocess
from pathlib import Path
from typing import Any
from mindmap.workspace_core import EXPLORER_MAX_CANDIDATES, EXPLORER_MAX_FILES, EXPLORER_SKIP_PARTS, MODELO_NO_CARGA, WorkspaceError, store_error_503


class ExplorerMixin:
    # ------------------------------------------------------------------
    # Lectura sin mutación y guardias previas (WS13.1 corrección).
    # Identidad y ruta salen de indexed_documents (solo índices); ninguna fuente se abre
    # antes de pasar las guardias de §3.3, y solo se leen fuentes autorizadas, una a una.
    # ------------------------------------------------------------------
    def _indexed(self) -> list[dict[str, str]]:
        from sldb.api import StoreLocation
        return StoreLocation.at(self.store_path).indexed_documents()

    def _fresh_listing(self) -> None:
        """Inicio de operacion de un listado por la lectura publica sldb.api.read_store: el catalogo
        ve altas y bajas hechas por otros procesos. read_store no migra ni escribe el store; si su
        layout no es canonico lanza 'store not prepared: run `sldb stores update`' (o 'store not
        found' si no hay directorio de store), que aqui responde 503 con su codigo y el mensaje de
        sldb. El store ya existe (lo comprueban los llamadores)."""
        from sldb.api import read_store
        from sldb.core.exceptions import SLDBStoreError
        try:
            read_store(self.store_path)
        except SLDBStoreError as exc:
            error = store_error_503(exc)
            if error is not None:
                raise error from exc
            raise

    @staticmethod
    def _decode(data: bytes) -> tuple[str, bool]:
        try:
            return data.decode('utf-8'), False
        except UnicodeDecodeError:
            return data.decode('utf-8', errors='replace'), True

    def _extract_payload(self, model_name: str, text: str, models: dict[str, Any] | None = None) -> tuple[dict[str, Any], str | None]:
        """Payload del texto ya leído con la API pública (modelo registrado + extract_payload).

        Devuelve (payload, plantilla del modelo). No abre ningún otro documento."""
        from sldb.api import extract_payload, load_registered_model

        cache = models if models is not None else {}
        model_type = cache.get(model_name)
        if model_type is None:
            model_type = load_registered_model(self.store_path, model_name, self._pythonpath()).model_type
            cache[model_name] = model_type
        return extract_payload(model_type, text), getattr(model_type, '__template__', None)

    def workspace_nodes(self) -> dict[str, Any]:
        """Index of all documents in the store with canonical id Model:name.

        Identidad y ruta salen de los índices. Cada documento pasa las guardias de ruta antes
        de leerse; uno no autorizado aparece con su estado de guardia y su name como título,
        y nunca se abre."""
        if not self.store_path or not self.store_path.exists() or not self.editor_store:
            raise WorkspaceError('El store no está disponible.', 503)
        self._fresh_listing()
        try:
            entries = self._indexed()
        except Exception as exc:
            raise WorkspaceError(f'Error al cargar documentos del store: {exc}', 500) from exc

        nodes = []
        models: dict[str, Any] = {}
        for e in entries:
            model_name, name, path = e['model'], e['name'], e['path']
            node = {
                'id': f'{model_name}:{name}', 'name': name, 'model_name': model_name,
                'title': name, 'status': '', 'path': path, 'estado': 'ok',
            }
            try:
                _, _, data = self._read_authorized(path, markdown_only=False)
            except WorkspaceError as exc:
                node['estado'] = exc.estado or 'error_lectura'
                nodes.append(node)
                continue
            text, _ = self._decode(data)
            try:
                payload, _ = self._extract_payload(model_name, text, models)
            except Exception as exc:
                # El modelo de un documento autorizado no carga (load_registered_model o
                # extract_payload, sin distinguirlos): conserva identidad y ruta, causa = str(exc).
                node['estado'] = MODELO_NO_CARGA
                node['causa'] = str(exc)
                nodes.append(node)
                continue
            node['title'] = payload.get('title') or payload.get('name') or name
            node['status'] = payload.get('status', '')
            nodes.append(node)
        return {'ok': True, 'nodes': nodes}

    # ------------------------------------------------------------------
    # WS13.2: explorador (GET /api/workspace/explorer). Solo lectura, sin cache, sin parametros
    # de ruta del cliente, sin abrir archivos para listar.
    # ------------------------------------------------------------------
    def _explorer_roots(self) -> tuple[list[str], list[dict[str, str]]]:
        """(raices validas y existentes, raices invalidas) de la configuracion del operador.

        Invalida: absoluta, con .., con un componente prohibido (empieza por punto, __pycache__,
        node_modules), con un componente symlink o que no resuelve dentro de la raiz. Valida pero inexistente: se omite sin error."""
        valid: list[str] = []
        invalid: list[dict[str, str]] = []
        for entry in self.explorer_entries:
            reason, cur, parts = self._validate_explorer_entry(entry)
            if reason is not None:
                invalid.append({'entry': entry, 'reason': reason})
                continue
            rel = '/'.join(parts or [])
            if cur is not None and cur.is_dir() and rel not in valid:
                valid.append(rel)
        return valid, invalid

    def _validate_explorer_entry(self, entry: str) -> tuple[str | None, Path | None, list[str] | None]:
        """(motivo de invalida, ruta final, partes) de una entrada del operador; motivo None si valida."""
        reason = self._explorer_entry_reason(entry)
        if reason is not None:
            return reason, None, None
        parts = [p for p in re.split(r'[\\/]+', entry) if p not in ('', '.')]
        cur = self.repo_root
        for part in parts:
            cur = cur / part
            if cur.is_symlink():
                return 'symlink', None, None
        if not cur.resolve().is_relative_to(self.repo_root):
            return 'fuera_del_repo', None, None
        return None, cur, parts

    @staticmethod
    def _explorer_entry_reason(entry: str) -> str | None:
        if entry.startswith(('/', '\\')) or Path(entry).is_absolute() or re.match(r'^[A-Za-z]:', entry):
            return 'ruta_absoluta'
        parts = [p for p in re.split(r'[\\/]+', entry) if p not in ('', '.')]
        if not parts:
            return 'vacia'
        if '..' in parts or '\x00' in entry:
            return 'contiene_..'
        if any(p.startswith('.') or p in EXPLORER_SKIP_PARTS for p in parts):
            # Mismo criterio que la poda bajo la raiz: un componente con punto, __pycache__ o
            # node_modules prohibe el arbol entero, directo o anidado, antes de enumerarlo.
            return 'componente_prohibido'
        return None

    def _check_ignore_batch(self, rels: list[str]) -> tuple[set[str], str | None]:
        """Una sola invocacion `git check-ignore --stdin -z` (argv fijo, sin shell, cwd en la raiz).

        Devuelve (ignorados, error). Con error, el llamador falla cerrado. Sin repo git no hay
        comprobacion: (vacio, None)."""
        if not rels:
            return set(), None
        try:
            res = subprocess.run(
                ['git', 'check-ignore', '--stdin', '-z'],
                input=b'\x00'.join(r.encode('utf-8') for r in rels) + b'\x00',
                capture_output=True, timeout=30, cwd=str(self.repo_root),
            )
        except Exception as exc:
            return set(), f'error al ejecutar git check-ignore ({exc})'
        if res.returncode not in (0, 1):
            return set(), f'verificacion git fallo (codigo {res.returncode})'
        return {p.decode('utf-8', errors='replace') for p in res.stdout.split(b'\x00') if p}, None

    def _walk_candidates(self, roots: list[str]) -> tuple[list[tuple[str, str]], bool]:
        """(ruta, ruta resuelta) de los .md que pasan los filtros estaticos; tope duro de candidatos."""
        out: list[tuple[str, str]] = []
        seen: set[str] = set()
        capped = False
        for root_rel in roots:
            for dirpath, dirnames, filenames in os.walk(self.repo_root / root_rel, followlinks=False):
                dirnames[:] = sorted(
                    d for d in dirnames
                    if not d.startswith('.') and d not in EXPLORER_SKIP_PARTS and not (Path(dirpath) / d).is_symlink()
                )
                for fname in sorted(filenames):
                    if fname.startswith('.') or not fname.lower().endswith('.md'):
                        continue
                    full = Path(dirpath) / fname
                    rel = full.relative_to(self.repo_root).as_posix()
                    if rel in seen:
                        continue
                    if full.is_symlink():
                        # Un archivo symlink daria una segunda identidad al mismo archivo (§2.2):
                        # solo se lista el destino real, por su propia ruta.
                        continue
                    seen.add(rel)
                    out.append((rel, rel))
                    if len(out) >= EXPLORER_MAX_CANDIDATES:
                        return out, True
        return out, capped

    def workspace_explorer(self) -> dict[str, Any]:
        """Catalogo de documentos modelados (todos, desde los indices) y Markdown no modelado de
        las rutas permitidas. Sin parametros del cliente, sin cache, sin abrir ningun archivo."""
        if not self.store_path or not self.store_path.exists():
            raise WorkspaceError('El store no está disponible.', 503)
        if not self.repo_root:
            raise WorkspaceError('No se configuró repo_root.', 503, 'sin_repo_root')
        self._fresh_listing()
        try:
            entries = self._indexed()
        except Exception as exc:
            raise WorkspaceError(f'Error al cargar documentos del store: {exc}', 500) from exc

        sin_git = not (self.repo_root / '.git').exists()
        roots, roots_invalid = self._explorer_roots()
        candidates, capped = self._walk_candidates(roots)

        modeled_rels, candidates = self._explorer_tracked(entries, candidates)
        ignored_set, ignore_error = self._explorer_ignored(sin_git, candidates, modeled_rels)
        batch = (ignored_set, ignore_error) if not sin_git else (set(), None)
        modeled = self._explorer_modeled(modeled_rels, batch)
        unmodeled, truncado = self._explorer_unmodeled(candidates, ignored_set, ignore_error, capped)

        return {
            'ok': True,
            'repo': 'local',
            'roots': roots,
            'roots_invalid': roots_invalid,
            'sin_git': sin_git,
            'truncado': truncado,
            'limite': EXPLORER_MAX_FILES,
            'ignorados_error': ignore_error,
            'modeled': modeled,
            'unmodeled': unmodeled,
        }

    def _explorer_tracked(self, entries, candidates):
        # Rutas resueltas de los modelados: un archivo rastreado no se repite como no modelado (§2.2).
        tracked: set[str] = set()
        modeled_rels: list[tuple[dict[str, str], str]] = []
        for e in entries:
            resolved = (self.repo_root / e['path']).resolve()
            tracked.add(resolved.as_posix())
            rel = resolved.relative_to(self.repo_root).as_posix() if resolved.is_relative_to(self.repo_root) else ''
            modeled_rels.append((e, rel))
        kept = [(r, rr) for r, rr in candidates if (self.repo_root / rr).resolve().as_posix() not in tracked]
        return modeled_rels, kept

    def _explorer_ignored(self, sin_git, candidates, modeled_rels):
        if sin_git:
            return set(), None
        to_check = sorted({rr for _, rr in candidates} | {rel for _, rel in modeled_rels if rel})
        return self._check_ignore_batch(to_check)

    def _explorer_modeled(self, modeled_rels, batch):
        modeled = []
        for e, _ in sorted(modeled_rels, key=lambda item: (item[0]['model'], item[0]['name'])):
            estado = 'ok'
            try:
                self._guard_path(e['path'], markdown_only=False, ignored=batch)
            except WorkspaceError as exc:
                estado = exc.estado or 'error_lectura'
            modeled.append({
                'id': f"{e['model']}:{e['name']}", 'name': e['name'], 'model_name': e['model'],
                'title': e['name'], 'path': e['path'], 'estado': estado,
            })
        return modeled

    def _explorer_unmodeled(self, candidates, ignored_set, ignore_error, capped):
        unmodeled = []
        truncado = capped
        if ignore_error is not None:
            return unmodeled, truncado
        for rel, rr in sorted(candidates, key=lambda c: c[0]):
            if rr in ignored_set:
                continue
            if len(unmodeled) >= EXPLORER_MAX_FILES:
                truncado = True
                break
            unmodeled.append({'path': rel, 'name': rel.rsplit('/', 1)[-1]})
        return unmodeled, truncado
