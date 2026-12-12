---
sldb:
  by: agent
  at: '2026-12-12T21:49:05Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: graph_ui
# e.g., target_repo
target_project: graph_ui
# ISO 8601 timestamp
created_at: '2026-12-09T17:02:54'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: graph_ui
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-12T18:49:04'
# why the note was acknowledged; empty when no reason was given
ack_reason: 'Triaje 2026-12-12: pasa a task-partition-lanes-toma-el-carril-de-la-caja-que-contiene-al-nodo
  (la elección automática de carriles queda fuera).'
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Carriles a partir de las zonas cuando el diagrama es un lazo

_Describe the incoming message with enough evidence to triage._

Propuesta de diseño (la más importante de este lote). Va junto con la nota a sldb «Un campo propio por nodo en las specs de componentes»: son dos caras de lo mismo y conviene decidirlas juntas.
El caso: un diagrama de componentes de un lazo cerrado (pipeline, base, app, pantallas y modelo que se corrigen entre sí), con una caja contenedora (kind boundary, contains) por lugar donde corre cada pieza: Dagster, la base, la app, el navegador, el modelo, GitHub. Tiene muchos ciclos: casi todo vuelve al paso de calce.
Qué sale hoy con layout graph (ELK layered + contenedores): la mitad de las aristas van contra el flujo y rodean todo el dibujo, y el ida y vuelta entre dos contenedores (Dagster escribe en la base, la base alimenta a Dagster) se vuelve un manojo de líneas. Las 24 variantes de bestLayout no lo arreglan, porque el problema es la forma del grafo, no los parámetros.
Qué salió bien: el mismo diagrama con partition-lanes (notation-swimlanes.mjs), una columna por lugar. Quedó ordenado: el flujo baja y las vueltas suben por los pasillos. Para lograrlo tuve que convertir las specs a type activity (porque el esquema de componentes no deja poner partition en un nodo) y escribir una notación propia.
Propuesta: que partition-lanes pueda tomar el carril de la caja que contiene al nodo (por ejemplo layout.by: parent o by: contains), para que una spec de componentes con zonas se dibuje en carriles sin convertir nada. Y que, cuando una spec tiene contenedores y ciclos, la vista ofrezca los carriles como alternativa (o los elija si bestLayout encuentra muchos problemas).
Lo que queda por ver en carriles: con tablas que tienen varias entradas y salidas, algunas líneas largas atraviesan la columna de la base; ordenar los nodos dentro de cada carril para cruzar menos ayudaría.
Origen: una sesión de trabajo en MEPU (heyantonia/mepu), 09-12-2026. Caso: commit db5de2c45 en dev, carpeta specs/rediseno/ (lazo-homologacion-hoy.yml, lazo-homologacion-objetivo.yml, notacion-lazo.yml). Reproducir: sldb stores init --path <dir>; sldb notations sync --notation specs/rediseno/notacion-lazo.yml --store <dir>/.sldb; sldb notations sync --notation lazo --spec <cada spec> --store <dir>/.sldb; SLDB_STORE=<dir>/.sldb graph-ui <puerto>; abrir /specs/notation.
