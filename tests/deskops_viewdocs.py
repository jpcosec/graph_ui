"""The deskops ViewDocs in a temporary desk's own store (deskops CC34).

Since deskops e17d60943, `deskops init` seeds deskops' ViewDocs (`deskops/data/views/`) into
the desk's own store through sldb's `install_package`. A desk made by an older deskops, or by
hand in a test, may lack them, so each seed is tracked under `views/` through sldb
(`add_model` + `create_document`), never by hand, unless the store already tracks it.
"""
import contextlib
from importlib.resources import files
from pathlib import Path

from sldb import api
from sldb.core.exceptions import SLDBModelError, SLDBStoreError
from sldb.models.notation.view_doc import ViewDoc


def install_views(root):
    root = Path(root)
    store = root / '.sldb'
    with contextlib.suppress(SLDBModelError):  # already registered
        api.add_model(store, 'sldb.models.notation_models:ViewDoc', '')
    (root / 'views').mkdir(exist_ok=True)
    names = []
    for seed in sorted(p for p in files('deskops').joinpath('data', 'views').iterdir() if p.name.endswith('.md')):
        payload = ViewDoc.model_validate(api.extract_payload(ViewDoc, seed.read_text(encoding='utf-8'))).model_dump()
        try:
            api.create_document(store, 'ViewDoc', root / 'views' / seed.name, payload, payload['name'], '')
        except SLDBStoreError as exc:  # deskops init already seeded it
            if 'already tracked' not in str(exc):
                raise
        names.append(payload['name'])
    return names
