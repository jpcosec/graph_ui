# Código en el workspace: marcar y editar sobre el AST

Decisión de JP, 2026-12-13. Responde a la tarea
`task-decisión-de-jp-el-workspace-de-graph-ui-edita-y-ancla-código-softfactory-k03-k05-k12-o-solo-muestra`,
que ofrecía tres opciones: (A) solo mostrar los anclajes, (B) además editar código anclado,
(C) nada de código en graph_ui.

## La decisión

El workspace **marca y edita**, código y texto. Es la opción B, ampliada al texto.

- **La interfaz es la de marcado y la de sldb/surface.** El usuario selecciona sobre el código o
  el texto tal como se ve, igual que en el lector de surface (`sldb/surface/src/core/anchors.ts`,
  una selección con su cita y sus líneas) o en Plannotator. No elige un símbolo de una lista.
- **Por detrás, la selección se traduce al AST.** El tramo seleccionado se resuelve al nodo del
  AST que lo contiene, obtenido del código o del texto con tree-sitter. La marca queda sobre ese
  nodo, no sobre un número de línea, así que sobrevive a moverse en el archivo.
- **Editar pasa por el mismo camino.** Se edita el fragmento que se marcó, y el anclaje se vuelve a
  grabar sobre el nodo del AST que resulte.

## Cómo encaja con lo que existe

- **sldb ya ancla por nodo.** `docs/architecture/code-anchoring.md`: `code:<ruta>::<qualified_name>`,
  huellas por nodo (signature, shape, docstring, body) y `sldb serve` con `POST /anchors`
  (`{ref, claim, path}`) y `GET /anchors`. graph_ui ya muestra esos anclajes en el inspector
  (0971b51) y en la vista Changes (deb7588).
- **Falta traducir una selección a un nodo.** `POST /anchors` recibe un `ref` que ya nombra el
  símbolo. Pasar de un tramo seleccionado (archivo y rango) al nodo del AST que lo contiene es
  genérico, así que le corresponde a sldb y se le pide por su inbox; graph_ui no lo reimplementa.
- **Cómo lo hace kimun.** kimun lee código y Markdown con un solo adaptador de tree-sitter y saca
  el anclaje como W3C Web Annotation (`oa:SpecificResource` con `TextQuoteSelector` y
  `FragmentSelector`), con un paso `{:in <lenguaje>}` para bajar dentro de una parte; cuánto se baja
  lo declara cada caso o modelo (`kimun/docs/v2/17-estandares.md`). Es la referencia para el
  pedido a sldb.

## Lo que sigue

1. sldb: resolver una selección (archivo y rango) al nodo del AST que la contiene, para código y
   para texto, y devolver su referencia y sus selectores; grabar el anclaje sobre ese nodo.
2. graph_ui: en el workspace, seleccionar sobre el código o el texto, marcarlo (anclaje con su
   afirmación) y editarlo, sobre esa operación de sldb.
3. La edición de campos y relaciones de documentos
   (`task-edicion-contextual-de-relaciones-y-campos-con-control-de-concurrencia`) deja de esperar
   esta decisión.
