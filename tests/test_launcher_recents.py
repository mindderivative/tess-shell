"""The launcher's recents (Launcher Extras > Recents): the store file, the order of an empty query,
what is recorded and what never is, the clear actions, and that nothing started is logged. The
module runs on a stub context over a TEMPORARY state folder; one test drives the real Panel."""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from loguru import logger

from tess_shell.modules import emoji as E
from tess_shell.modules import recents as R
from tests.launcher_rig import launcher_desk
from tests.test_launcher_calculator import A, Clip, Ctx, module, type_query

HEART = E.search("red heart")[0].char  # characters of the shipped table
GRIN = E.search("grinning face")[0].char
IDS = ["a.desktop", "b.desktop", "c.desktop", "d.desktop", "firefox.desktop", "kate.desktop"]


@pytest.fixture(autouse=True)
def _state(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A state folder of this test's own: ``recents.json`` is read from and written to it."""
    state = tmp_path / "xdg-state"
    monkeypatch.setenv("XDG_STATE_HOME", str(state))
    return state / "tesserae-shell" / "recents.json"


def stored(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))  # type: ignore[no-any-return]


def launcher(
    installed: list[str] | None = None, **params: Any
) -> tuple[Any, Ctx, Any, list[str], list[str]]:
    """The module over ``installed`` applications (ids with ``.desktop``; the index ranks an empty
    query in the order given). ``launch`` succeeds at once unless the id is in the ``failing``
    list. Returns the module, its context, an event, the lines logged and the ``failing`` list."""
    names = IDS if installed is None else installed
    infos = {
        i: SimpleNamespace(id=i, name=i.split(".")[0].title(), generic_name="Web", comment="")
        for i in names
    }
    m, ctx, event = module(**params)
    logged: list[str] = []
    failing: list[str] = []
    ctx.log = SimpleNamespace(debug=logged.append, warning=logged.append, error=logged.append)
    ctx.apps.search = lambda q, n: [infos[r] for r in names][:n]
    ctx.apps.get = lambda entry: infos.get(
        entry if entry.endswith(".desktop") else entry + ".desktop"
    )
    ctx.apps.clear_counts = lambda: logged.append("counts cleared")

    def launch(app: str, *, use: str | None = None, action: str = "", on_done: Any = None) -> None:
        ok = app not in failing
        ctx.call_soon(lambda: on_done(SimpleNamespace(ok=ok, error="" if ok else "boom")))

    ctx.apps.launch = launch
    ctx.use.params.setdefault("max_results", 8)
    m.list_changed()  # the index "changed": the list is made from the applications above
    ctx.drain()
    return m, ctx, event, logged, failing


def start(m: Any, ctx: Ctx, event: Any, entry: str) -> None:
    m.launch(event, entry)
    ctx.drain()
    ctx.drain()  # what the worker handed over


def ids(ctx: Ctx) -> list[str]:
    return [r["id"] for r in ctx.sent["results"]]


def settle_file(ctx: Ctx, path: Path, until: Any) -> None:
    def ready() -> bool:
        try:
            return bool(until(stored(path)))
        except OSError, ValueError:
            return False

    assert ctx.drain(ready, 3.0), "the file was not written"


# -- the file ---------------------------------------------------------------------------------


def test_the_file_is_mode_600_newest_first_capped_and_written_whole(tmp_path: Path) -> None:
    path = tmp_path / "state" / "recents.json"
    R.write(path, [f"app{i}.desktop" for i in range(30)], [HEART, GRIN])
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    assert not path.with_name("recents.json.tmp").exists()
    data = stored(path)
    assert set(data) == {"apps", "emoji"} and len(data["apps"]) == R.MAX_ITEMS
    assert R.read(path) == (data["apps"], [HEART, GRIN], "")
    path.chmod(0o644)
    R.write(path, ["x.desktop"], [])
    assert stat.S_IMODE(path.stat().st_mode) == 0o600  # the new file, not the old one's mode


def test_a_missing_file_is_empty_and_a_corrupt_one_is_empty_with_a_problem(tmp_path: Path) -> None:
    path = tmp_path / "recents.json"
    assert R.read(path) == ([], [], "")
    for text in ("not json", "[1]", "{}", '{"apps": 1, "emoji": []}', "\x00", "x" * 70000):
        path.write_text(text, encoding="utf-8")
        apps, symbols, problem = R.read(path)
        assert (apps, symbols) == ([], []) and problem
        assert "not json" not in problem  # a problem never quotes the file
    path.write_bytes(b"\xff\xfe")
    assert R.read(path)[2]


def test_a_file_that_is_a_link_or_not_a_regular_file_is_not_read(tmp_path: Path) -> None:
    target = tmp_path / "target.json"
    target.write_text('{"apps": ["a.desktop"], "emoji": []}', encoding="utf-8")
    link = tmp_path / "recents.json"
    link.symlink_to(target)
    assert R.read(link) == ([], [], "it cannot be read")
    fifo = tmp_path / "fifo"
    os.mkfifo(fifo)
    assert R.read(fifo)[2] == "it is not a regular file"


def test_items_that_are_not_ids_or_emoji_are_dropped_one_by_one(tmp_path: Path) -> None:
    path = tmp_path / "recents.json"
    bad = ["../../etc/passwd", "a b", "", "x/y", 3, None, "ok.desktop", "ok.desktop", "é.desktop"]
    path.write_text(json.dumps({"apps": bad, "emoji": [GRIN, "rm -rf", GRIN, "a", 1]}))
    assert R.read(path) == (["ok.desktop"], [GRIN], "")


def test_the_file_is_in_the_state_folder_the_shell_uses(tmp_path: Path) -> None:
    from tess_shell.config.paths import state_dir

    for env in (
        {},
        {"XDG_STATE_HOME": ""},
        {"XDG_STATE_HOME": "relative/dir"},
        {"XDG_STATE_HOME": str(tmp_path / "s")},
    ):
        assert R.state_path(env) == state_dir(env) / "recents.json"


def test_the_list_moves_a_repeat_to_the_front_and_keeps_twenty() -> None:
    r = R.Recents()
    for i in range(25):
        r.push_app(f"app{i}.desktop")
    r.push_app("app10.desktop")
    assert r.apps[0] == "app10.desktop" and len(r.apps) == 20 and r.apps.count("app10.desktop") == 1
    r.push_emoji(GRIN)
    r.push_emoji(HEART)
    r.push_emoji(GRIN)
    assert r.emoji == [GRIN, HEART]


# -- the order of an empty query --------------------------------------------------------------


def test_after_two_starts_an_empty_query_lists_pinned_then_recents_newest_first_then_the_rest(
    _state: Path,
) -> None:
    m, ctx, event, _, _ = launcher(providers="Applications, Pinned", pinned="kate.desktop")
    try:
        type_query(m, ctx, event, "")
        assert ids(ctx)[0] == "kate.desktop" and not any(r["recent"] for r in ctx.sent["results"])
        start(m, ctx, event, "c.desktop")
        start(m, ctx, event, "b.desktop")
        type_query(m, ctx, event, "")
        assert ids(ctx) == [
            "kate.desktop", "b.desktop", "c.desktop", "a.desktop", "d.desktop", "firefox.desktop"
        ]  # fmt: skip
        rows = {r["id"]: r for r in ctx.sent["results"]}
        assert [i for i, r in rows.items() if r["recent"]] == ["b.desktop", "c.desktop"]
        assert rows["b.desktop"]["comment"] == "Recent, Web"  # in words, then the usual detail
        assert rows["a.desktop"]["comment"] == "Web" and rows["a.desktop"]["recent"] is False
        settle_file(ctx, _state, lambda d: d["apps"] == ["b.desktop", "c.desktop"])
    finally:
        m.stop()


def test_an_application_that_is_pinned_and_recent_shows_once_as_pinned() -> None:
    m, ctx, event, _, _ = launcher(providers="Applications, Pinned", pinned="c.desktop")
    try:
        start(m, ctx, event, "c.desktop")
        start(m, ctx, event, "d.desktop")
        type_query(m, ctx, event, "")
        assert ids(ctx)[:3] == ["c.desktop", "d.desktop", "a.desktop"]
        assert ids(ctx).count("c.desktop") == 1
        assert [r["id"] for r in ctx.sent["results"] if r["recent"]] == ["d.desktop"]
    finally:
        m.stop()


def test_recents_need_no_provider_and_the_count_limits_the_rows_shown_not_kept() -> None:
    m, ctx, event, _, _ = launcher(recents_count=2)
    try:
        for entry in ("a.desktop", "b.desktop", "c.desktop"):
            start(m, ctx, event, entry)
        type_query(m, ctx, event, "")
        assert ids(ctx)[:3] == ["c.desktop", "b.desktop", "a.desktop"]
        assert [r["recent"] for r in ctx.sent["results"]][:3] == [True, True, False]
        assert m.recents.apps == ["c.desktop", "b.desktop", "a.desktop"]  # all three are kept
        type_query(m, ctx, event, "d")  # a query: the index's own ranking
        assert not any(r["recent"] for r in ctx.sent["results"])
    finally:
        m.stop()


def test_with_show_comment_off_a_recent_row_still_says_recent() -> None:
    m, ctx, event, _, _ = launcher(show_comment=False)
    try:
        start(m, ctx, event, "b.desktop")
        type_query(m, ctx, event, "")
        assert ctx.sent["results"][0]["comment"] == "Recent"
    finally:
        m.stop()


def test_an_id_with_no_entry_is_skipped_silently_and_dropped_at_the_next_write(
    _state: Path,
) -> None:
    _state.parent.mkdir(parents=True)
    R.write(_state, ["ghost.desktop", "b.desktop"], [])
    m, ctx, event, logged, _ = launcher()
    try:
        assert ctx.drain(lambda: m.recents.apps)  # the worker read the file
        type_query(m, ctx, event, "")
        assert ids(ctx)[0] == "b.desktop" and "ghost.desktop" not in ids(ctx)
        assert not any("ghost" in line for line in logged)
        start(m, ctx, event, "d.desktop")
        settle_file(ctx, _state, lambda d: d["apps"] == ["d.desktop", "b.desktop"])
    finally:
        m.stop()


def test_a_corrupt_file_shows_no_recents_and_the_next_write_replaces_it(_state: Path) -> None:
    _state.parent.mkdir(parents=True)
    _state.write_text("{ not json")
    m, ctx, event, logged, _ = launcher()
    try:
        assert ctx.drain(lambda: any("recents file is ignored" in line for line in logged))
        type_query(m, ctx, event, "")
        assert ids(ctx) == IDS and not any(r["recent"] for r in ctx.sent["results"])
        assert not any("not json" in line for line in logged)
        start(m, ctx, event, "a.desktop")
        settle_file(ctx, _state, lambda d: d["apps"] == ["a.desktop"])
    finally:
        m.stop()


# -- what is recorded, and what never is -------------------------------------------------------


def test_count_zero_shows_nothing_keeps_nothing_and_writes_no_file(_state: Path) -> None:
    m, ctx, event, _, _ = launcher(recents_count=0)
    try:
        start(m, ctx, event, "b.desktop")
        type_query(m, ctx, event, "")
        assert ids(ctx) == IDS and m.recents.apps == [] and not _state.exists()
    finally:
        m.stop()


def test_a_failed_start_records_nothing(_state: Path) -> None:
    m, ctx, event, _, failing = launcher()
    try:
        failing.append("b.desktop")
        start(m, ctx, event, "b.desktop")
        assert m.recents.apps == [] and not _state.exists()
        assert ctx.sent["message"] == "Could not start B"
    finally:
        m.stop()


def test_a_desktop_action_records_its_application() -> None:
    m, ctx, event, _, _ = launcher()
    try:
        action = SimpleNamespace(
            id="act:c", app="c.desktop", app_name="C", name="New window", action="new"
        )
        m.start_app(ctx.use, action)
        ctx.drain()
        assert m.recents.apps == ["c.desktop"]
    finally:
        m.stop()


def test_a_calculator_result_a_command_a_web_search_and_a_dmenu_choice_record_nothing(
    _state: Path,
) -> None:
    clip = Clip()
    m, ctx, event, _, _ = launcher(
        providers="Applications, Calculator, Command, Web, Emoji",
        recents_emoji=True,
        web_engines="g=https://example.org/?q={q}",
    )
    ctx.clipboard = clip
    ctx.apps.run = lambda words: None
    ctx.apps.ready = True
    opened: list[str] = []
    m.opener = opened.append
    m.opener_there = True
    try:
        type_query(m, ctx, event, "=2+2")
        m.launch_selected(event)
        assert ctx.drain(lambda: bool(clip.written))  # the copy on the worker, then what it handed
        ctx.drain()
        type_query(m, ctx, event, ">sh -c true")
        m.launch_selected(event)
        m.states[ctx.use.key].ran_at = 0.0  # the guard against a queued key repeat is not tested
        type_query(m, ctx, event, "g cats")
        m.launch_selected(event)
        assert ctx.drain(lambda: bool(opened)) and opened
        ctx.drain()
        m.states[ctx.use.key].ran_at = 0.0
        chosen: list[str | None] = []
        assert m.dmenu_open(ctx.use.key, ["one", "two"], "pick", chosen.append)
        m.launch_selected(event)
        assert chosen == ["one"] and clip.written == ["4"]
        assert m.recents.apps == [] and m.recents.emoji == [] and not _state.exists()
    finally:
        m.stop()


def test_emoji_are_recorded_only_with_recents_emoji_and_only_after_a_copy(_state: Path) -> None:
    clip = Clip()
    m, ctx, event, _, _ = launcher(providers="Applications, Emoji")
    ctx.clipboard = clip
    try:
        type_query(m, ctx, event, ":smile")
        m.launch_selected(event)
        assert ctx.drain(lambda: bool(clip.written))
        ctx.drain()
        assert m.recents.emoji == [] and not _state.exists()  # opt-in: off
    finally:
        m.stop()
    clip2 = Clip(ok=False)
    on, ctx2, event2, _, _ = launcher(providers="Applications, Emoji", recents_emoji=True)
    ctx2.clipboard = clip2
    try:
        type_query(on, ctx2, event2, ":smile")
        on.launch_selected(event2)
        assert ctx2.drain(lambda: ctx2.sent["message"] == "Could not copy the emoji")
        assert on.recents.emoji == []  # the copy failed: nothing was chosen
        clip2.ok = True
        on.launch_selected(event2)
        assert ctx2.drain(lambda: len(clip2.written) == 2)
        ctx2.drain()
        first = E.search("smile")[0].char
        assert on.recents.emoji == [first]
        settle_file(ctx2, _state, lambda d: d["emoji"] == [first] and d["apps"] == [])
    finally:
        on.stop()


@pytest.mark.parametrize(
    ("params", "listed"),
    [
        ({"providers": "Applications, Emoji", "recents_emoji": True}, True),
        ({"providers": "Applications, Emoji"}, False),
        ({"providers": "Applications", "recents_emoji": True}, False),
        ({"providers": "Applications, Emoji", "recents_emoji": True, "recents_count": 0}, False),
    ],
)
def test_a_lone_colon_lists_the_recent_emoji_only_with_recents_emoji_and_the_provider(
    params: dict[str, Any], listed: bool
) -> None:
    chosen = [HEART, GRIN]
    m, ctx, event, _, _ = launcher(**params)
    try:
        m.recents.emoji = list(chosen)
        type_query(m, ctx, event, ":")
        rows = ctx.sent["results"]
        if listed:
            assert [r["name"].split()[0] for r in rows] == chosen and ctx.sent["mode"] == "EMOJI"
            assert all(r["recent"] and r["comment"] == "Recent" for r in rows)
        else:
            assert not any(r["kind"] == "EMOJI" for r in rows)
    finally:
        m.stop()


def test_a_recent_emoji_comes_first_among_equal_matches_and_is_marked() -> None:
    plain = [e.char for e in E.search("face", limit=50)]
    pick = plain[20]
    assert E.search("face", limit=50, prefer=[pick])[0].char == pick
    assert [e.char for e in E.search("face", limit=50)] == plain  # no preference: as before
    m, ctx, event, _, _ = launcher(providers="Applications, Emoji", recents_emoji=True)
    try:
        m.recents.emoji = [pick]
        type_query(m, ctx, event, ":face")
        rows = ctx.sent["results"]
        assert rows[0]["name"].startswith(pick) and rows[0]["recent"] is True
        assert [r["recent"] for r in rows[1:]] == [False] * (len(rows) - 1)
    finally:
        m.stop()


# -- clearing -----------------------------------------------------------------------------------


def test_clear_recents_empties_both_lists_and_the_file_at_once_and_says_so(_state: Path) -> None:
    m, ctx, event, logged, _ = launcher(providers="Applications, Emoji", recents_emoji=True)
    try:
        start(m, ctx, event, "b.desktop")
        m.recents.push_emoji(GRIN)
        m.save_recents()
        settle_file(ctx, _state, lambda d: d["apps"] == ["b.desktop"] and d["emoji"] == [GRIN])
        m.clear_recents(event)
        assert m.recents.apps == [] and m.recents.emoji == []  # at once, in memory
        assert ctx.drain(lambda: not _state.exists())  # and the file's content
        type_query(m, ctx, event, "")
        assert ids(ctx) == IDS and not any(r["recent"] for r in ctx.sent["results"])
        assert ctx.said[-1] == "Recents cleared" and "counts cleared" not in logged
    finally:
        m.stop()


def test_clear_history_also_forgets_the_start_counts() -> None:
    m, ctx, event, logged, _ = launcher()
    try:
        start(m, ctx, event, "b.desktop")
        m.clear_history(event)
        assert m.recents.apps == [] and "counts cleared" in logged
        assert ctx.said[-1] == "Recents and history cleared"
    finally:
        m.stop()


def test_a_file_read_that_began_before_a_clear_does_not_bring_the_list_back(_state: Path) -> None:
    _state.parent.mkdir(parents=True)
    R.write(_state, ["b.desktop"], [])
    m, ctx, event, _, _ = launcher()
    try:
        m.clear_recents(event)  # before the read's result is handed over
        ctx.drain()
        assert m.recents.apps == []
    finally:
        m.stop()


def test_lowering_the_count_to_zero_does_not_erase_what_is_stored(_state: Path) -> None:
    m, ctx, event, _, _ = launcher()
    try:
        start(m, ctx, event, "b.desktop")
        settle_file(ctx, _state, lambda d: d["apps"] == ["b.desktop"])
        ctx.use.params["recents_count"] = 0
        start(m, ctx, event, "c.desktop")
        assert stored(_state)["apps"] == ["b.desktop"]  # nothing new, nothing erased
        ctx.use.params["recents_count"] = 5
        type_query(m, ctx, event, "")
        assert ids(ctx)[0] == "b.desktop"
    finally:
        m.stop()


def test_a_write_that_fails_is_one_warning_and_the_list_stays_in_memory(_state: Path) -> None:
    _state.parent.parent.mkdir(parents=True)
    _state.parent.write_text("a file where the folder should be")
    m, ctx, event, logged, _ = launcher()
    try:
        start(m, ctx, event, "b.desktop")
        start(m, ctx, event, "c.desktop")
        assert ctx.drain(lambda: any("recents file not written" in line for line in logged))
        assert [line for line in logged if "not written" in line] == ["recents file not written"]
        assert m.recents.apps == ["c.desktop", "b.desktop"]
        type_query(m, ctx, event, "")
        assert ids(ctx)[:2] == ["c.desktop", "b.desktop"]
    finally:
        m.stop()


# -- params --------------------------------------------------------------------------------------


@pytest.mark.parametrize("count", [-1, 21, 2.5, True, "5", None])
def test_recents_count_is_a_whole_number_from_0_to_20(count: Any) -> None:
    m = A.Applications()
    params = {"max_results": 8, "icon_size": 24, "recents_count": count}
    with pytest.raises(ValueError, match="recents_count"):
        m.validate_use(SimpleNamespace(params=params))


@pytest.mark.parametrize("count", [0, 5, 20, 7.0])
def test_recents_count_in_range_and_recents_emoji_is_a_boolean(count: Any) -> None:
    m = A.Applications()
    params = {"max_results": 8, "icon_size": 24, "recents_count": count, "recents_emoji": True}
    m.validate_use(SimpleNamespace(params=params))
    params["recents_emoji"] = "yes"
    with pytest.raises(ValueError, match="recents_emoji"):
        m.validate_use(SimpleNamespace(params=params))


# -- nothing launched is logged --------------------------------------------------------------------


def test_nothing_started_or_chosen_is_in_any_log_line() -> None:
    clip = Clip()
    m, ctx, event, logged, failing = launcher(providers="Applications, Emoji", recents_emoji=True)
    ctx.clipboard = clip
    try:
        start(m, ctx, event, "firefox.desktop")
        type_query(m, ctx, event, ":smile")
        m.launch_selected(event)
        assert ctx.drain(lambda: bool(clip.written))
        ctx.drain()
        m.clear_recents(event)
        type_query(m, ctx, event, "")
        ctx.drain()
        text = "\n".join(logged)
        assert "firefox" not in text.lower() and clip.written[0] not in text
    finally:
        m.stop()


# -- the real Panel, the real service ------------------------------------------------------------


FILES = {
    "Firefox": {"Exec": "fake-app --new-window %u", "GenericName": "Web Browser"},
    "Files": {"Exec": "fake-app --files %F", "Comment": "Browse folders"},
    "Fire Dragon": {"Exec": "fake-app --dragon"},
    "Terminal": {"Exec": "fake-app --tui", "Terminal": "true"},
}


def test_in_the_panel_a_started_application_is_recent_in_words_and_logged_nowhere(
    tmp_path: Path,
) -> None:
    seen: list[str] = []
    sink = logger.add(lambda message: seen.append(str(message)), level="DEBUG")
    try:
        with launcher_desk(tmp_path, FILES) as d:
            d.toggle()
            assert d.names() == ["Files", "Fire Dragon", "Firefox", "Terminal"]
            d.type("firefox")
            d.press("enter")
            assert d.settle(lambda: d.runner.started and d.recents.exists())
            assert stat.S_IMODE(d.recents.stat().st_mode) == 0o600
            assert stored(d.recents)["apps"] == ["firefox.desktop"]
            assert d.settle(lambda: d.hidden)
            d.toggle()
            assert d.names()[0] == "Firefox"
            details = [
                str(n.get("text"))
                for key, n in d.panel.view.nodes.items()
                if key.split("/")[-1] == "Detail"
            ]
            assert details[0] == "Recent, Web Browser"
            assert d.w.warnings() == []
    finally:
        logger.remove(sink)
    assert not any("firefox.desktop" in line for line in seen)
