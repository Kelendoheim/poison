import json

from typer.testing import CliRunner

from poison.cli import app
from poison.personas.generator import RuleBasedGenerator
from poison.personas.storage import household_path, load_household, save_household

runner = CliRunner()


def test_roundtrip():
    h = RuleBasedGenerator().household(seed=3)
    save_household(h)
    assert load_household() == h
    data = json.loads(household_path().read_text())
    assert data["schema_version"] == 1


def test_cli_init_personas_show():
    r = runner.invoke(app, ["init", "--seed", "42", "--timezone", "UTC"])
    assert r.exit_code == 0, r.output
    h = load_household()
    assert h is not None and len(h.personas) == 3

    r = runner.invoke(app, ["init", "--seed", "1"])
    assert r.exit_code == 1  # refuses to overwrite without --force

    r = runner.invoke(app, ["show", h.personas[0].display_name])
    assert r.exit_code == 0 and str(h.personas[0].id) in r.output

    r = runner.invoke(app, ["personas"])
    assert r.exit_code == 0 and h.personas[1].display_name in r.output


def test_cli_without_household():
    r = runner.invoke(app, ["personas"])
    assert r.exit_code == 1 and "poison init" in r.output
