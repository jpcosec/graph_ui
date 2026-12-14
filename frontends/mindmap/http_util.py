"""Utilidades HTTP compartidas por los servidores de frontends (desk, workspace, mindmap)."""

from __future__ import annotations

import json
from typing import Any


def send_json_response(handler: Any, data: Any, status: int = 200, extra_headers: tuple[tuple[str, str], ...] = ()) -> None:
    body = json.dumps(data, ensure_ascii=False).encode('utf-8')
    handler.send_response(status)
    handler.send_header('Content-Type', 'application/json; charset=utf-8')
    for name, value in extra_headers:
        handler.send_header(name, value)
    handler.send_header('Content-Length', str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)
