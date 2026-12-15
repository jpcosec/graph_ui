# frontends/desk — la UI de deskops

La superficie de trabajo de la fábrica: una app React sobre plantillas Astryx
(`app/`) servida por `serve.py`. graph_ui solo dibuja; qué se muestra lo decide
`deskops view` (contrato en `deskops/docs/deskops-ui.md`) y las escrituras son
operaciones de deskops delegadas por el servidor.

El shell vanilla anterior (`index.html`, `app.js`, `board.js`, `task.js`,
`drawer.js`, `inbox.js`, `agents.js`, `main.js`, `styles.css`) fue retirado:
`serve.py` ya no tiene fallback vanilla.

## Construir la app

```sh
cd frontends/desk/app
npm ci
npm run build     # deja el compilado en app/dist, que es lo que sirve serve.py
```

Sin `app/dist/index.html`, `serve.py` responde **503** en las rutas estáticas
con ese mismo comando de construcción (no sirve otra cosa). Para iterar sin
compilar: `npm run dev` levanta Vite en :5180 con proxy `/api` a :8091.

## Levantar el servidor

```sh
python3 frontends/desk/serve.py 8091 --root /ruta/al/repo-con-desk
```

Opciones:

- `--registry <repo>`: repo cuyo `desk/registry/repo-*.md` alimenta
  `GET /api/desks` (por defecto, el de `--root`). Solo se ofrecen los repos con
  `desk/tasks/Board.md`.
- `--pythonpath <dir>`: antepone un directorio a `sys.path`; sirve mientras el
  deskops instalado no traiga `deskops view` (por ejemplo, un worktree de deskops).
- `--sldb-url <url>` (o `DESK_UI_SLDB_URL`): un `sldb serve` ya levantado sobre
  el store del desk de `--root`. Sin él, el servidor levanta un `sldb serve` por
  desk (solo en `127.0.0.1`) la primera vez que lo necesita y lo detiene al cerrar.
- `DESK_UI_HERDR=<ejecutable>`: el Herdr que consulta la pantalla Agentes.
- `DESK_UI_WORKBENCH_URL` / `DESK_UI_INSPECT_URL`: bases externas que sirve
  `GET /api/config` (por defecto `http://127.0.0.1:5174/` y `http://127.0.0.1:8090/`).
- `DESK_UI_LOG=1`: registra cada petición en stderr.

Escucha solo en `127.0.0.1` (puerto por defecto 8091).

## Pantallas

| Pantalla | Fuente | Acciones |
|---|---|---|
| Board | ViewDoc `board` de deskops vía `GET /views/board` de `sldb serve` | Filtrar por tags, owner y host; Abrir lleva a Tarea |
| Tarea | ViewDoc `task` vía `GET /views/task?id=` de `sldb serve` | Avanzar (`POST /api/desk/advance`, guarda con la revisión/ETag de la vista) |
| Drawer | `deskops view drawer` | Copiar el comando `deskops add task --from-drawer`; no hay botón que escriba |
| Inbox | `deskops view inbox` | Reconocer (`deskops message ack`) y Pasar al drawer (`deskops promote inbox-to-drawer-task`), con guarda de revisión de la nota |
| Fases | ViewDoc `board` (`counts` + `phases`) | ninguna |
| Revisión | `task.receipts` de la tarea seleccionada | ninguna |
| Agentes | `deskops view agents` | Abrir la tarea de una corrida que está en el Board; si Herdr no responde se muestra la causa |

Iniciar ejecución, Promover a atom y Diferir a drawer se muestran deshabilitados
o no están: no hay operación de deskops detrás todavía.

## Archivos

- `serve.py`: servidor stdlib; sirve `app/dist`, `GET /api/desks`,
  `GET /api/config`, `GET /api/view/*` y los tres `POST` (advance, ack, promote).
- `app/`: la UI Astryx (React + Vite + Vitest).
  - `src/App.tsx`: shell y navegación entre pantallas.
  - `src/api.ts`: cliente de `/api/view/*` y de los `POST`.
  - `src/actions.ts` / `src/filter.ts`: lógica pura de escrituras y del filtro
    del Board, probada con Vitest.
  - `src/screens/`: una pantalla por archivo (`Board`, `Tarea`, `Drawer`,
    `Inbox`, `Fases`, `Revision`, `Agentes`).

## Tests

```sh
python3 -m pytest -q tests/test_desk_ui_routes.py   # rutas contra desks temporales reales
cd frontends/desk/app && npm test && npm run typecheck && npm run build
```

`test_desk_ui_routes.py` se salta si el deskops importable no trae
`deskops.surfaces.cli.commands.view`. Board y Tarea salen de `sldb serve` y se
proyectan al contrato con `deskops.surfaces.cli.commands.view.project` en el
mismo proceso; Drawer, Inbox y Agentes los da `deskops view` en proceso (lo que
deskops lee fuera de su store). Mientras sldb no resuelva una ViewDoc de un
store enlazado (H9), un desk cuyo store no trackea las ViewDoc responde 502 con
`Unknown view: board`; los tests las trackean en el store del desk temporal
(`tests/deskops_viewdocs.py`).

Los e2e de navegador del shell vanilla (`tests/e2e_desk_ui.py` y
`tests/e2e_desk_drawer_inbox_viewdocs.py`) se retiraron con el shell: sus
rutas `#/...`, `data-testid` y diálogos eran los del vanilla. La
cobertura de las pantallas Astryx queda en `test_desk_ui_routes.py` (vistas y
escrituras reales por HTTP) y en los tests de Vitest de `app/`.

## Brecha conocida frente al shell vanilla retirado

Si algo de esto hace falta, hay que agregarlo a la app Astryx (la API del
servidor ya lo sirve donde se indica):

- Selector de desks: `GET /api/desks` y `?desk=` en las vistas existen, pero la
  app todavía no expone el selector; usa el desk de `--root`.
- Enlaces a Workbench (`#/workbench?doc=TaskDoc:<id>&lens=fierros`) e
  Inspeccionar (`?id=TaskDoc:<id>`): `GET /api/config` sigue sirviendo las
  bases, pero la app aún no los enlaza.
- Inspector de tarea en el Board (gates con findings, píldoras, átomos y
  Avanzar desde ahí); en la app, Avanzar vive en Tarea.
- Confirmación previa antes de Avanzar / Reconocer / Pasar al drawer.
- Filtro «Reconocidas» del Inbox (la app tiene Abiertas/Todas) y la ruta
  `sender → target` completa de cada nota.
- En Tarea: herencia (`inherits_from`), átomos, referencias, frontmatter y
  dependencias navegables como enlace.
- Botón de refresco manual y contadores en la navegación.
