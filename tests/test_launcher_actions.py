"""Desktop actions in the launcher (Launcher Extras > Desktop actions): the ``[Desktop Action ...]``
groups of an entry, their search, their start through the service (a recorder: nothing starts a
process) and the ``Actions`` provider's rows."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from tess_shell.services.api import ActionInfo, AppInfo
from tess_shell.services.desktop_entries import parse_entry
from tests.launcher_rig import write_entry
from tests.test_apps import folder_with, service, settle
from tests.test_launcher_calculator import A, Event, module, type_query

PATH = Path("/apps/org.example.Fox.desktop")
FOX = """[Desktop Entry]
Type=Application
Name=Fox
Name[de]=Fuchs
Exec=fake-app --main
Actions=new-window;private;broken;no-exec;../etc;private;
[Desktop Action new-window]
Name=New Window
Name[de]=Neues Fenster
Exec=fake-app --new-window %u
[Desktop Action private]
Name=New Private Window
Exec=fake-app --private
[Desktop Action broken]
Exec=fake-app --nameless
[Desktop Action no-exec]
Name=Nothing to run
"""


def test_actions_are_read_with_their_localized_names_and_bad_ones_are_dropped() -> None:
    got = parse_entry(FOX, "org.example.Fox.desktop", PATH, ("de",))
    assert [(a.id, a.name) for a in got.actions] == [
        ("new-window", "Neues Fenster"),
        ("private", "New Private Window"),
    ]  # a nameless one, one without Exec, an id with a slash and a repeated id are skipped
    assert got.actions[0].exec == "fake-app --new-window %u"
    plain = parse_entry(FOX.replace("Actions=", "#Actions="), "x.desktop", PATH)
    assert plain.actions == ()


def test_no_more_than_twenty_actions_of_one_entry_are_read() -> None:
    ids = [f"a{i}" for i in range(30)]
    text = "[Desktop Entry]\nType=Application\nName=Many\nActions=" + ";".join(ids) + ";\n"
    text += "".join(f"[Desktop Action {i}]\nName={i}\nExec=x\n" for i in ids)
    assert len(parse_entry(text, "many.desktop", PATH).actions) == 20


def fox_folder(tmp_path: Path) -> Path:
    folder = folder_with(tmp_path, {"Other": {"Exec": "fake-app"}})
    (folder / "org.example.Fox.desktop").write_text(FOX, encoding="utf-8")
    write_entry(folder, "Private Eye", Exec="fake-app --eye")
    return folder


def test_actions_match_on_the_application_name_and_the_action_name(tmp_path: Path) -> None:
    with service([fox_folder(tmp_path)]) as (apps, loop, runner):

        def found(q: str) -> list[str]:
            return [f"{a.app_name}: {a.name}" for a in apps.search_actions(q)]

        assert found("fox private") == ["Fox: New Private Window"]
        assert found("private") == ["Fox: New Private Window"]  # not "Private Eye": it has none
        assert found("fox new") == ["Fox: New Window", "Fox: New Private Window"]
        assert found("fox") == []  # names only the application: the entry's own row covers it
        assert found("") == [] and found("window zzz") == []
        assert found("PRIVATE") == ["Fox: New Private Window"]
        assert (
            apps.search_actions("fox new", 1) != [] and len(apps.search_actions("fox new", 1)) == 1
        )


def test_an_action_is_started_with_its_own_command_and_the_entry_s_rules(tmp_path: Path) -> None:
    with service([fox_folder(tmp_path)]) as (apps, loop, runner):
        results: list[Any] = []
        apps.launch("org.example.Fox.desktop", None, results.append, "new-window")
        assert settle(loop, lambda: results)
        assert results[0].ok
        (spec,) = runner.started
        assert spec.argv[-2:] == ("fake-app", "--new-window")  # %u removed
        assert apps.count("org.example.Fox.desktop") == 1
        apps.launch("org.example.Fox.desktop", None, results.append, "nope")
        assert settle(loop, lambda: len(results) == 2)
        assert not results[1].ok and "no action nope" in results[1].error
        assert len(runner.started) == 1


APP = AppInfo("fox.desktop", "Fox", "Browser", "", "x", (), False, "/x")
ACT = ActionInfo("fox.desktop", "Fox", "private", "New Private Window")
FAR = ActionInfo("zed.desktop", "Zed", "new", "New File")  # its application is not in the list


def actions_module(**params: Any) -> tuple[Any, Any, Event, list[Any]]:
    params.setdefault("providers", "Applications, Actions")
    m, ctx, event = module(**params)
    launched: list[Any] = []
    ctx.apps.search = lambda q, n: [APP] if "fox" in q else []
    ctx.apps.search_actions = lambda q, n: [FAR, ACT] if "new" in q else []
    ctx.apps.launch = lambda app, **k: launched.append((app, k.get("action", "")))
    return m, ctx, event, launched


def test_action_rows_come_under_their_application_and_the_rest_after() -> None:
    m, ctx, event, launched = actions_module()
    type_query(m, ctx, event, "fox new")
    rows = ctx.sent["results"]
    assert [(r["kind"], r["name"]) for r in rows] == [
        ("APP", "Fox"),
        ("ACTION", "Fox: New Private Window"),
        ("ACTION", "Zed: New File"),
    ]
    m.key(Event("key", "Apps@1", key="arrow_down"))
    m.launch_selected(event)
    assert launched == [("fox.desktop", "private")]


def test_a_click_on_an_action_row_starts_that_action_and_without_the_provider_there_are_none() -> (
    None
):
    m, ctx, event, launched = actions_module()
    type_query(m, ctx, event, "fox new")
    m.launch(event, ACT.id)
    assert launched == [("fox.desktop", "private")]
    off, ctx2, event2, _ = actions_module(providers="Applications")
    type_query(off, ctx2, event2, "fox new")
    assert [r["kind"] for r in ctx2.sent["results"]] == ["APP"]


def test_an_empty_query_asks_for_no_actions() -> None:
    m, ctx, event, _ = actions_module()
    asked: list[str] = []
    ctx.apps.search_actions = lambda q, n: asked.append(q) or []
    type_query(m, ctx, event, "   ")
    assert asked == []


def test_actions_are_a_built_provider_name() -> None:
    assert A.providers_of("Applications, Actions") == ["Applications", "Actions"]
    with pytest.raises(ValueError, match="not built yet"):
        A.providers_of("Command")
