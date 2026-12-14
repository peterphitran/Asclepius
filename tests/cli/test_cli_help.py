import json

import pytest

from tests.cli.cli_support import run_cli


def test_module_help_does_not_need_api_database_or_credentials() -> None:
    result = run_cli("--help")
    assert result.returncode == 0, result.stderr
    assert "targets" in result.stdout
    assert "daemon" in result.stdout
    assert "report" in result.stdout


def test_report_requires_format_and_destination() -> None:
    result = run_cli("report", "unused-run", "--json")
    assert result.returncode == 2
    output = json.loads(result.stdout)
    assert output["schema_version"] == 1
    assert output["error"]["code"] == "arguments"
    assert "--format" in output["error"]["message"]
    assert "--output" in output["error"]["message"]


def test_bad_arguments_exit_two_without_traceback() -> None:
    result = run_cli("not-a-command")
    assert result.returncode == 2
    assert "Traceback" not in result.stderr
    assert "not-a-command" in result.stderr


@pytest.mark.parametrize(
    ("arguments", "expected"),
    [
        (("not-a-command",), "not-a-command"),
        (("config", "validate"), "path"),
        (("config", "validate", "unused.toml", "--kind", "invalid"), "--kind"),
    ],
)
def test_argument_errors_obey_json_contract(arguments: tuple[str, ...], expected: str) -> None:
    result = run_cli("--json", *arguments)
    assert result.returncode == 2
    assert result.stdout, "JSON mode must emit a structured error for invalid arguments"
    payload = json.loads(result.stdout)
    assert payload["error"]["code"] == "arguments"
    assert expected in payload["error"]["message"]
    assert result.stderr == ""
