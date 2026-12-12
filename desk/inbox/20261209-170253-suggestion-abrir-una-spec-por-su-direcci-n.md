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
created_at: '2026-12-09T17:02:53'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: graph_ui
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-12T18:49:04'
# why the note was acknowledged; empty when no reason was given
ack_reason: 'Triaje 2026-12-12: pasa a task-la-vista-specs-abre-la-spec-que-nombra-la-direccion.'
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Abrir una spec por su dirección

_Describe the incoming message with enough evidence to triage._

Qué pasa: no encontré cómo enlazar directo a una spec. Con /specs/notation?spec=<id> se abre la que esté seleccionada, no la pedida: dos capturas con headless Chrome de dos specs distintas salieron iguales.
Pedido: que la vista Specs tome la spec de la dirección (por ejemplo /specs/notation/<id> o ?spec=<id>), como ya hacen las demás vistas con su ruta. Sirve para mandar el enlace de un diagrama en una nota o en una revisión, y para exportarlo en lote.
Origen: una sesión de trabajo en MEPU (heyantonia/mepu), 09-12-2026. Caso: commit db5de2c45 en dev, carpeta specs/rediseno/ (lazo-homologacion-hoy.yml, lazo-homologacion-objetivo.yml, notacion-lazo.yml). Reproducir: sldb stores init --path <dir>; sldb notations sync --notation specs/rediseno/notacion-lazo.yml --store <dir>/.sldb; sldb notations sync --notation lazo --spec <cada spec> --store <dir>/.sldb; SLDB_STORE=<dir>/.sldb graph-ui <puerto>; abrir /specs/notation.
