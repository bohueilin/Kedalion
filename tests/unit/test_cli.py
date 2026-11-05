import sys
import types

import pytest

from kedalion import __version__, cli


def test_version_flag_prints_version_and_exits_zero(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == f"kedalion {__version__}"


def test_no_subcommand_prints_usage_and_returns_2(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main([]) == 2
    assert capsys.readouterr().out.startswith("usage: kedalion")


def test_registrar_entry_adds_subcommand_whose_handler_sets_exit_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def register(subparsers) -> None:
        parser = subparsers.add_parser("echo-code", help="test-only subcommand")
        parser.add_argument("code", type=int)
        parser.set_defaults(func=lambda args: args.code)

    module = types.ModuleType("kedalion_test_registrar")
    module.register = register
    monkeypatch.setitem(sys.modules, "kedalion_test_registrar", module)
    monkeypatch.setattr(cli, "REGISTRARS", ("kedalion_test_registrar:register",))
    assert cli.main(["echo-code", "7"]) == 7
