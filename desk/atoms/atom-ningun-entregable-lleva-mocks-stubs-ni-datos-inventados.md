---
sldb:
  by: agent
  at: '2026-12-18T08:04:48Z'
  authority: generated
  via: create_document
id: atom-ningun-entregable-lleva-mocks-stubs-ni-datos-inventados
title: Ningún entregable lleva mocks, stubs ni datos inventados
five_wh_one_plus: how_not
tags:
- system:graph_ui
- topic:testing
pointers: []
---

# Ningún entregable lleva mocks, stubs ni datos inventados

## Answer

Ningún código entregado devuelve valores fijos en lugar de calcularlos, deja TODO/FIXME en lugar de lógica, usa datos inventados en lugar del flujo real, funciones que no hacen nada, ni tests que afirman contra datos inventados en vez del contrato real. Si falta un dato o una dependencia real, el ejecutor se detiene y reporta el bloqueo; no lo tapa con un mock. Los tests levantan stores SLDB y servidores reales.
