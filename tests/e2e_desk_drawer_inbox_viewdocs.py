"""Drawer e Inbox de graph_ui sobre un desk sintético creado por la CLI de deskops.

Tras deskops 1903853ff (H10 de CC34), `deskops view drawer` e `inbox` listan desde las
ViewDocs `drawer` e `inbox` del store (los candidatos trackeados como TaskDoc
`drawer-<stem>`), con el mismo contrato JSON. Esta prueba crea el desk como lo crea un
operador real —`deskops init`, `message send`, un candidato promovido al drawer y
`desk update --apply`— y comprueba en el navegador que la vista drawer muestra el
candidato y la vista inbox muestra la nota abierta, igual que el JSON de
`deskops view`. Nunca toca el desk real de deskops.
"""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import threading

import pytest
from playwright.sync_api import expect, sync_playwright

_frontends_dir = str(Path(__file__).resolve().parent.parent / 'frontends')
if _frontends_dir not in sys.path:
    sys.path.insert(0, _frontends_dir)

pytest.importorskip('deskops.surfaces.cli.commands.view', reason='this deskops has no `deskops view` (deskops UI01)')

from deskops.surfaces.cli.main import main as deskops_main  # noqa: E402
from deskops.surfaces.cli.commands import view as deskops_view  # noqa: E402
from desk import serve as desk_serve  # noqa: E402

OPEN_NOTE_TITLE = 'Nota abierta ViewDoc'
OPEN_NOTE_BODY = 'Cuerpo de la nota abierta ViewDoc.'
CANDIDATE_TITLE = 'Candidato drawer ViewDoc'
CANDIDATE_BODY = 'Cuerpo del candidato drawer ViewDoc.'


def _deskops(argv):
    """`deskops <argv>` en proceso: devuelve (código, stdout capturado)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = deskops_main(argv)
    assert code == 0, f'deskops {" ".join(argv)} falló ({code}): {err.getvalue().strip() or out.getvalue().strip()}'
    return out.getvalue()


def _view_json(root, view):
    """El JSON de `deskops view <view>`; si el store no resuelve la ViewDoc (una
    instalación de deskops sin owner store enlazado, como en CI), se trackean las
    copias de las ViewDoc semilla en el store propio, como en e2e_desk_ui.py."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = deskops_main(['view', view, '--root', str(root), '--format', 'json'])
    payload = json.loads(out.getvalue() or err.getvalue() or '{}')
    if code != 0 and 'Unknown view' in str((payload.get('error') or {}).get('message') or ''):
        from deskops_viewdocs import install_views

        install_views(root)
        return _view_json(root, view)
    assert code == 0, f'deskops view {view} falló ({code}): {payload}'
    return payload


@pytest.fixture
def cli_desk(tmp_path, monkeypatch):
    monkeypatch.delenv('DESKOPS_ROOT', raising=False)
    root = tmp_path / 'desk-cli'
    root.mkdir()
    for argv in (('init', '-q'), ('config', 'user.name', 'test'), ('config', 'user.email', 'test@example.com')):
        subprocess.run(['git', *argv], cwd=root, check=True, capture_output=True)
    assert _deskops(['init', str(root)])
    _deskops(['message', 'send', '--root', str(root), '--title', OPEN_NOTE_TITLE,
              '--kind', 'suggestion', OPEN_NOTE_BODY])
    _deskops(['message', 'send', '--root', str(root), '--title', CANDIDATE_TITLE,
              '--kind', 'suggestion', CANDIDATE_BODY])
    candidate_note = next((root / 'desk/inbox').glob('*candidato-drawer-viewdoc.md'))
    _deskops(['promote', 'inbox-to-drawer-task', candidate_note.name, '--root', str(root)])
    _deskops(['desk', 'update', '--apply', '--root', str(root)])

    # El contrato que alimenta las vistas: el candidato está en el drawer y la nota,
    # abierta, en el inbox. Esto también calienta el índice del store antes de servir.
    drawer = _view_json(root, 'drawer')
    entry = next(e for e in drawer['tasks'] if e['title'] == CANDIDATE_TITLE)
    inbox = _view_json(root, 'inbox')
    note = next(n for n in inbox['notes'] if n['title'] == OPEN_NOTE_TITLE)
    assert note['status'] == 'open' and not note['acknowledged']
    assert deskops_view.drawer_view(root)['tasks'][0]['id'] == entry['id']

    server = desk_serve.make_server(0, root, herdr='herdr-missing-for-e2e')
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield {'url': f'http://127.0.0.1:{server.server_port}/', 'root': root, 'entry': entry, 'note': note}
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@pytest.fixture
def browser_page():
    with sync_playwright() as pw:
        expect.set_options(timeout=60000)
        browser = pw.chromium.launch()
        context = browser.new_context(viewport={'width': 1600, 'height': 1000})
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda exc: errors.append(str(exc)))
        yield page
        assert errors == []
        browser.close()


def test_drawer_e_inbox_de_un_desk_creado_por_cli(cli_desk, browser_page):
    """Done when: la e2e ve en drawer el candidato y en inbox la nota abierta."""
    page, entry, note = browser_page, cli_desk['entry'], cli_desk['note']

    page.goto(f"{cli_desk['url']}#/drawer")
    expect(page.get_by_test_id('drawer-list')).to_contain_text(CANDIDATE_TITLE)
    card = page.locator(f'[data-entry-id="{entry["id"]}"]')
    expect(card).to_be_visible()
    card.click()
    expect(page.get_by_test_id('drawer-panel')).to_contain_text(CANDIDATE_TITLE)
    expect(page.get_by_test_id('drawer-command')).to_have_text(entry['command'])
    assert page.get_by_test_id('drawer-raw').text_content() == entry['markdown']

    page.goto(f"{cli_desk['url']}#/inbox")
    expect(page.get_by_test_id('inbox-list')).to_contain_text(OPEN_NOTE_TITLE)
    item = page.locator(f'[data-note-id="{note["id"]}"]')
    expect(item).to_be_visible()
    item.click()
    panel = page.get_by_test_id('inbox-panel')
    expect(panel).to_contain_text(OPEN_NOTE_TITLE)
    expect(panel).to_contain_text(OPEN_NOTE_BODY)
    expect(page.get_by_test_id('note-status')).to_have_text('open')
