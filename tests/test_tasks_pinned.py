"""Tasks parity, pinned launchers (Tasks Parity): the ``Pinned`` list, the launcher buttons for
applications with no window, and that only an id of the list is ever started (through the
application index, never as a string)."""

from __future__ import annotations

import importlib.util
from types import ModuleType, SimpleNamespace
from typing import Any

from tess_shell.module import Event
from tests.widgets_live import SHIPPED


def load() -> ModuleType:
    path = SHIPPED / "Tasks" / "Tasks_Module.py"
    spec = importlib.util.spec_from_file_location("shipped_tasks_pinned", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


T = load()


def test_the_pinned_list_is_ids_without_repeats_and_bad_ones_are_refused() -> None:
    ids, refused = T.parse_pinned("org.kde.dolphin, firefox.desktop , ,firefox,rm -rf /,a/b,$(x)")
    assert ids == ["org.kde.dolphin", "firefox"] and refused == ["rm -rf /", "a/b", "$(x)"]
    assert T.parse_pinned("")[0] == [] and T.parse_pinned(None)[0] == []
    many, _ = T.parse_pinned(",".join(f"app{i}" for i in range(50)))
    assert len(many) == T.PINNED_MAX


class Apps:
    """The shape of ``ctx.apps`` (``ModuleApps``): ready, get, launch, on_changed."""

    def __init__(self, installed: set[str], ready: bool = True, ok: bool = True) -> None:
        self.installed, self.ready, self.ok = installed, ready, ok
        self.launched: list[tuple[str, str | None]] = []
        self.changed: list[Any] = []
        self.finish = True  # False: the start is still under way (on_done is not called)

    def get(self, app: str) -> object | None:
        return object() if app.removesuffix(".desktop") in self.installed else None

    def launch(
        self, app: str, *, use: str | None = None, action: str = "", on_done: Any = None
    ) -> None:
        self.launched.append((app, use))
        if on_done is not None and self.finish:
            on_done(SimpleNamespace(ok=self.ok, error="" if self.ok else "failed", name=app))

    def on_changed(self, callback: Any) -> object:
        self.changed.append(callback)
        return SimpleNamespace(cancel=lambda: None)


def tasks(pinned: str, apps: Apps) -> tuple[Any, Any, list[tuple[str, str]], list[str]]:
    instance = T.Tasks()
    said: list[tuple[str, str]] = []
    logged: list[str] = []
    use = SimpleNamespace(key="Tasks@u1", params={"Pinned": pinned, "icon_size": 18}, monitor="M")
    instance.ctx = SimpleNamespace(  # type: ignore[assignment]
        apps=apps,
        uses={"Tasks@u1": use},
        log=SimpleNamespace(warning=logged.append),
        announce=lambda text, politeness="polite", use=None: said.append((text, politeness)),
    )
    instance.name = lambda app: app.title()  # type: ignore[method-assign]
    instance.icon = lambda app, size: f"icon:{app}"  # type: ignore[method-assign]
    return instance, use, said, logged


def test_a_pinned_application_with_no_window_is_a_launcher_and_with_a_window_is_not() -> None:
    instance, use, _, _ = tasks("org.kde.dolphin, firefox", Apps({"org.kde.dolphin", "firefox"}))
    rows = [
        {"app": "firefox.desktop", "id": "w1"}
    ]  # Firefox has a window: its button is the window
    pinned = instance.pinned_rows(use, rows, 18)
    assert [p["id"] for p in pinned] == ["org.kde.dolphin"]
    assert pinned[0]["label"] == "Start Org.Kde.Dolphin" and pinned[0]["disabled"] is False
    assert [p["id"] for p in instance.pinned_rows(use, [], 18)] == ["org.kde.dolphin", "firefox"]


def test_an_id_with_no_desktop_entry_is_kept_disabled_and_logged_once() -> None:
    instance, use, _, logged = tasks("ghost", Apps(set()))
    for _ in range(3):
        (row,) = instance.pinned_rows(use, [], 18)
    assert row["disabled"] is True and row["name"] == "ghost" and "not installed" in row["label"]
    assert len(logged) == 1
    unready, use2, _, _ = tasks("ghost", Apps(set(), ready=False))
    assert unready.pinned_rows(use2, [], 18)[0]["disabled"] is False  # the index is still loading


def test_a_press_starts_only_an_id_of_the_pinned_list_through_the_index() -> None:
    apps = Apps({"firefox", "secret"})
    instance, _, said, _ = tasks("firefox, ghost", apps)
    event = Event("click", "Tasks@u1")
    instance.launch(event, "firefox")
    instance.launch(event, "secret")  # installed, but not pinned
    instance.launch(event, "firefox; rm -rf /")  # never a command
    assert apps.launched == [("firefox", "Tasks@u1")]
    instance.launch(event, "ghost")  # pinned, not installed
    assert apps.launched == [("firefox", "Tasks@u1")]
    assert said == [("That application is not installed", "assertive")]


def test_the_stub_has_the_signatures_of_the_real_application_port() -> None:
    import inspect

    from tess_shell.services.api import ModuleApps

    for name in ("get", "launch", "on_changed"):
        real = inspect.signature(getattr(ModuleApps, name)).parameters
        fake = inspect.signature(getattr(Apps, name)).parameters
        assert list(real) == list(fake), name
        assert [p.kind for p in real.values()] == [p.kind for p in fake.values()], name
    assert isinstance(ModuleApps.ready, property)


def test_a_press_while_the_index_is_loading_waits_and_the_row_follows_when_it_is_built() -> None:
    apps = Apps({"firefox"}, ready=False)
    instance, use, said, _ = tasks("firefox", apps)
    event = Event("click", "Tasks@u1")
    instance.launch(event, "firefox")
    assert apps.launched == [] and said == [("Applications are still loading", "polite")]
    instance.pinned_rows(use, [], 18)
    assert len(apps.changed) == 1  # asked once to be told when the list is built
    instance.pinned_rows(use, [], 18)
    assert len(apps.changed) == 1


def test_a_double_press_starts_once_and_a_failed_start_is_said_and_can_be_retried() -> None:
    apps = Apps({"firefox"})
    apps.finish = False
    instance, _, said, _ = tasks("firefox", apps)
    event = Event("click", "Tasks@u1")
    instance.launch(event, "firefox")
    instance.launch(event, "firefox")  # the first is still under way
    assert len(apps.launched) == 1
    instance.starting.clear()
    apps.finish, apps.ok = True, False
    instance.launch(event, "firefox")
    assert len(apps.launched) == 2 and said == [("Could not start Firefox", "assertive")]
    instance.launch(event, "firefox")  # on_done cleared it: a new press is a new start
    assert len(apps.launched) == 3


def test_a_changed_pinned_param_changes_the_rows_and_what_may_be_started() -> None:
    apps = Apps({"firefox", "kate"})
    instance, use, _, _ = tasks("firefox", apps)
    assert [p["id"] for p in instance.pinned_rows(use, [], 18)] == ["firefox"]
    use.params["Pinned"] = "kate"  # the file was edited and reloaded
    assert [p["id"] for p in instance.pinned_rows(use, [], 18)] == ["kate"]
    event = Event("click", "Tasks@u1")
    instance.launch(event, "firefox")
    assert apps.launched == []
    instance.launch(event, "kate")
    assert apps.launched == [("kate", "Tasks@u1")]
