---
sldb:
  by: agent
  at: '2026-12-12T21:48:26Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion | alert
kind: unclear
# e.g., other_repo
sender_project: graph_ui
# e.g., target_repo
target_project: graph_ui
# ISO 8601 timestamp
created_at: '2026-12-09T17:02:53'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: graph_ui
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-12T18:48:25'
# why the note was acknowledged; empty when no reason was given
ack_reason: El arranque sobre un store sin core/store_index.yaml quedó resuelto con
  sldb.api.store_exists (b75c32a, antes bed1d4a). graph-ui --help y un puerto inválido
  dan un mensaje legible (cd24f02).
# conversation thread/message the note came from, e.g. #hilo/1234
---

# graph-ui no arranca sobre un store recién creado por sldb

_Describe the incoming message with enough evidence to triage._

Qué pasa: con SLDB_STORE apuntando a un store creado con 'sldb stores init --path <dir>', graph-ui se cae al arrancar con SLDBStoreError 'Store already exists … Use --force to reinitialize'.
Por qué: SldbAdapter.init_store (frontends/mindmap/sldb_adapter.py) decide si el store existe mirando <store>/core/store_index.yaml. El layout actual de sldb ya no crea ese archivo (solo store.yaml y core/index.sqlite), así que llama a init_store sobre un store que sí existe.
Arreglo sugerido: preguntar si existe store.yaml, o mejor preguntarle a la API de sldb, en vez de mirar un archivo interno.
Rodeo usado: crear un core/store_index.yaml vacío; con eso arranca y dibuja bien.
De paso: 'graph-ui --help' se cae con ValueError porque main() hace int(argv[0]); que reconozca --help o al menos dé un error legible.
Origen: una sesión de trabajo en MEPU (heyantonia/mepu), 09-12-2026. Caso: commit db5de2c45 en dev, carpeta specs/rediseno/ (lazo-homologacion-hoy.yml, lazo-homologacion-objetivo.yml, notacion-lazo.yml). Reproducir: sldb stores init --path <dir>; sldb notations sync --notation specs/rediseno/notacion-lazo.yml --store <dir>/.sldb; sldb notations sync --notation lazo --spec <cada spec> --store <dir>/.sldb; SLDB_STORE=<dir>/.sldb graph-ui <puerto>; abrir /specs/notation.
