from depop_reseller import __version__
from depop_reseller.cli import build_parser, main


def test_cli_version_subcommand() -> None:
    assert main(["version"]) == 0


def test_cli_export_requires_keyword() -> None:
    assert main(["export-deals"]) == 2


def test_cli_scan_requires_keyword() -> None:
    assert main(["scan"]) == 2


def test_build_parser_version_subparser() -> None:
    p = build_parser()
    args = p.parse_args(["version"])
    assert args.command == "version"


def test_version_constant() -> None:
    assert __version__
    assert isinstance(__version__, str)
