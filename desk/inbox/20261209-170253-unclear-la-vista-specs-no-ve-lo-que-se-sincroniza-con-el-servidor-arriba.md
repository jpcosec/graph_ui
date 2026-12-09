---
# unclear | suggestion
kind: unclear
# e.g., other_repo
sender_project: graph_ui
# e.g., target_repo
target_project: graph_ui
# ISO 8601 timestamp
created_at: '2026-12-09T17:02:53'
# open | closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# La vista Specs no ve lo que se sincroniza con el servidor arriba

_Describe the incoming message with enough evidence to triage._

Qué pasa: con graph-ui corriendo, un 'sldb notations sync' que cambia la notación o las specs (en el caso, pasar de NotationDoc:component a una notación propia con layout partition-lanes) no aparece: /api/notation/view sigue devolviendo la versión vieja (layout graph, notación anterior) hasta reiniciar el proceso.
Por qué creo que pasa: el guardado ya relee el store (refresh_for_concurrent_sessions en persistence.save), pero notation_view no lo hace antes de resolver la vista.
Pedido: releer el store antes de resolver la vista, o un botón 'recargar' en Specs. Sin esto, iterar un diagrama obliga a matar y levantar el servidor en cada cambio.
Origen: una sesión de trabajo en MEPU (heyantonia/mepu), 09-12-2026. Caso: commit db5de2c45 en dev, carpeta specs/rediseno/ (lazo-homologacion-hoy.yml, lazo-homologacion-objetivo.yml, notacion-lazo.yml). Reproducir: sldb stores init --path <dir>; sldb notations sync --notation specs/rediseno/notacion-lazo.yml --store <dir>/.sldb; sldb notations sync --notation lazo --spec <cada spec> --store <dir>/.sldb; SLDB_STORE=<dir>/.sldb graph-ui <puerto>; abrir /specs/notation.
