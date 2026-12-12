---
sldb:
  by: agent
  at: '2026-12-12T21:49:04Z'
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
ack_reason: 'Triaje 2026-12-12: pasa a task-la-leyenda-de-specs-usa-el-texto-de-cada-kind-y-no-lista-glifos-que-no-distinguen-nada.'
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Leyenda de Specs legible para quien no conoce la notación

_Describe the incoming message with enough evidence to triage._

Qué pasa: la leyenda de la izquierda lista cada kind por su nombre técnico (tabla-app-nueva, paso-nuevo, api) y además el glifo genérico de la notación («Pieza», box) aunque todos los nodos lo usen.
Pedido: (1) que cada kind de style.kinds pueda traer un texto para la leyenda (por ejemplo label: «Tabla que escribe la app») y la leyenda lo use cuando existe; (2) no listar un glifo que no distingue nada (cuando todos los nodos caen en él). Hoy, para que la leyenda se entendiera, metí cajas de leyenda dentro del diagrama y salió repetida; con esto no haría falta.
Origen: una sesión de trabajo en MEPU (heyantonia/mepu), 09-12-2026. Caso: commit db5de2c45 en dev, carpeta specs/rediseno/ (lazo-homologacion-hoy.yml, lazo-homologacion-objetivo.yml, notacion-lazo.yml). Reproducir: sldb stores init --path <dir>; sldb notations sync --notation specs/rediseno/notacion-lazo.yml --store <dir>/.sldb; sldb notations sync --notation lazo --spec <cada spec> --store <dir>/.sldb; SLDB_STORE=<dir>/.sldb graph-ui <puerto>; abrir /specs/notation.
