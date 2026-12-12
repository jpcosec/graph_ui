"""graph-ui --help y un puerto inválido dan un mensaje legible, no un ValueError."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'frontends' / 'mindmap'))
import serve  # noqa: E402


def test_help_prints_usage_and_returns_zero(capsys):
    assert serve.main(['--help']) == 0
    assert 'uso: graph-ui' in capsys.readouterr().out


def test_invalid_port_exits_with_a_readable_error(capsys):
    with pytest.raises(SystemExit) as exc:
        serve.main(['abc'])
    assert exc.value.code == 2
    assert 'puerto inválido' in capsys.readouterr().err
