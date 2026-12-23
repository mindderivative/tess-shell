"""The launcher's optional Files, Categories and grid (Launcher Extras > Files, Categories and
Grid): the walk and its limits, the match, the categories, the grid's index math, and the module on
a stub context over a TEMPORARY tree (nothing outside ``tmp_path`` is read, nothing is started)."""

from __future__ import annotations

import os
import sys
import threading
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from tess_shell.module import Event
from tess_shell.modules import launcher_categories as C
from tess_shell.modules import launcher_files as F
from tess_shell.modules import launcher_grid as G
from tests.test_launcher_calculator import A, module

# -- the walk ---------------------------------------------------------------------------------


def tree(root: Path, names: list[str]) -> None:
    for name in names:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if name.endswith("/"):
            path.mkdir(exist_ok=True)
        else:
            path.write_text("x")


def walked(root: Path, depth: int = 3, hidden: bool = False, scan: int = 20_000) -> F.Listing:
    listing = F.Listing()
    F.walk(listing, [str(root)], depth, hidden, scan, lambda: None)
    return listing


def found(listing: F.Listing, text: str, limit: int = 50) -> list[str]:
    return [h.name for h in F.search(listing, text, limit)]


def test_parse_dirs_takes_absolute_and_home_paths_and_names_a_bad_entry() -> None:
    assert F.parse_dirs("~/Documents, /srv/files/,~/Documents", "/home/u") == [
        "/home/u/Documents",
        "/srv/files",
    ]
    assert F.parse_dirs("", "/home/u") == [] and F.parse_dirs(" , ", "/home/u") == []
    for bad in ("/", "/proc", "/sys/", "/dev", "docs", "~", "$HOME/x", "/a/*", "/a/../proc"):
        with pytest.raises(ValueError, match="files_dirs"):
            F.parse_dirs(bad, "/home/u")
    with pytest.raises(ValueError, match="'docs'"):
        F.parse_dirs("~/ok, docs", "/home/u")
    with pytest.raises(ValueError):
        F.parse_dirs(3)


def test_the_walk_lists_names_to_the_depth_skips_hidden_and_follows_no_link(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    tree(outside, ["secret.txt"])
    root = tmp_path / "root"
    tree(root, ["a.txt", ".hidden", ".dot/in.txt", "one/b.txt", "one/two/c.txt", "one/two/three/d"])
    (root / "link").symlink_to(outside)
    (root / "filelink").symlink_to(outside / "secret.txt")
    assert sorted(walked(root, depth=1).names) == ["a.txt", "one"]
    assert sorted(walked(root, depth=3).names) == ["a.txt", "b.txt", "c.txt", "one", "three", "two"]
    assert "secret.txt" not in walked(root, depth=6).names  # a link is neither entered nor listed
    assert "link" not in walked(root).names and "filelink" not in walked(root).names
    assert ".hidden" in walked(root, hidden=True).names
    assert "in.txt" in walked(root, hidden=True).names and "in.txt" not in walked(root).names
    listing = walked(root, depth=6)
    assert listing.done and not listing.cut and not listing.failed


def test_a_walk_stops_at_the_scan_limit_and_says_it_was_cut(tmp_path: Path) -> None:
    tree(tmp_path, [f"f{i:05d}" for i in range(1_001)])
    listing = walked(tmp_path, scan=1_000)
    assert listing.size() == 1_000 and listing.cut and listing.done
    exact = tmp_path / "exact"
    tree(exact, [f"f{i}" for i in range(10)])
    assert not walked(exact, scan=10).cut  # as many names as the limit is not a cut walk


def test_a_walk_stops_at_the_wall_clock_cap_and_a_missing_folder_is_skipped(tmp_path: Path) -> None:
    tree(tmp_path, [f"d{i}/x" for i in range(5)])
    now = [0.0]

    def clock() -> float:
        now[0] += 0.6  # every look at the clock costs 0.6 s: a slow mount
        return now[0]

    listing = F.Listing()
    F.walk(listing, [str(tmp_path)], 3, False, 20_000, lambda: None, clock=clock, seconds=1.5)
    assert listing.done and listing.cut and listing.size() < 10
    gone = F.Listing()
    F.walk(gone, [str(tmp_path / "nope"), str(tmp_path)], 3, False, 20_000, lambda: None)
    assert gone.done and gone.skipped == 1 and not gone.failed and "d0" in gone.names


def test_a_walk_that_hits_an_error_keeps_the_rows_and_says_it_stopped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tree(tmp_path, ["a", "b/c"])
    real = os.scandir
    calls = [0]

    def flaky(path: str) -> Any:
        calls[0] += 1
        if calls[0] == 2:
            raise RuntimeError("boom")
        return real(path)

    monkeypatch.setattr(os, "scandir", flaky)
    listing = walked(tmp_path)
    assert listing.done and listing.failed and "a" in listing.names


def test_a_dropped_listing_stops_the_walk_and_holds_nothing(tmp_path: Path) -> None:
    tree(tmp_path, ["a", "b"])
    listing = F.Listing()
    listing.drop()
    F.walk(listing, [str(tmp_path)], 3, False, 20_000, lambda: None)
    assert not listing.done and F.search(listing, "a", 5) == []
    full = walked(tmp_path)
    full.drop()
    assert full.names == [] and full.dirs == []


def test_the_match_is_on_the_name_with_every_word_ranked_like_the_applications() -> None:
    listing = F.Listing()
    listing.add(["/h/a", "/h/a/deeper"], [])
    listing.add(
        [],
        [
            ("annual report.odt", 0, False),
            ("Report", 0, True),
            ("my-report.txt", 0, False),
            ("xreport", 1, False),
            ("notes", 0, False),
            ("report notes", 1, False),
        ],
    )
    assert found(listing, "report") == [
        "Report",  # the start of the name; the shorter path first
        "report notes",  # the start of the name too, a longer path
        "my-report.txt",  # the start of a word; the shorter path first
        "annual report.odt",
        "xreport",  # anywhere
    ]
    assert found(listing, "report notes") == ["report notes"]  # every word must match
    assert found(listing, "  ") == [] and found(listing, "zzz") == []
    assert len(found(listing, "o", limit=2)) == 2
    hit = F.search(listing, "xreport", 1)[0]
    assert (hit.folder, hit.path, hit.is_dir) == ("/h/a/deeper", "/h/a/deeper/xreport", False)


def test_the_home_folder_is_written_with_a_tilde() -> None:
    assert F.shown_folder("/home/u", "/home/u") == "~"
    assert F.shown_folder("/home/u/Docs", "/home/u") == "~/Docs"
    assert F.shown_folder("/home/user2/x", "/home/u") == "/home/user2/x"


# -- categories and the grid ---------------------------------------------------------------------


def test_an_entry_is_under_every_category_it_names_or_other() -> None:
    assert C.of_entry(["Audio", "AudioVideo", "Player"]) == ["Audio and Video"]
    assert C.of_entry(["Game", "Network", "X-Foo"]) == ["Games", "Internet"]
    assert C.of_entry(["Utility", "X-KDE-Foo", "TextEditor"]) == ["Utilities"]
    assert C.of_entry([]) == ["Other"] and C.of_entry(["X-Only"]) == ["Other"]
    assert C.NAMES == sorted(C.NAMES) and "Other" in C.NAMES


def test_a_hash_query_is_category_rows_or_the_applications_of_one() -> None:
    assert C.parse("firefox") is None
    assert C.parse("#") == ("rows", None, "")
    assert C.parse("#gam") == ("rows", None, "gam")
    assert C.parse("#games") == ("rows", None, "games")  # no space yet: still the rows
    assert C.parse("#games ") == ("apps", "Games", "")
    assert C.parse("#Games  chess ") == ("apps", "Games", "chess")
    assert C.parse("#audioandvideo x") == ("apps", "Audio and Video", "x")
    assert C.parse("#nonsense x") == ("rows", None, "nonsense x")
    counts = {"Games": 2, "Audio and Video": 1, "Office": 0}
    assert C.narrowed(counts, "") == ["Audio and Video", "Games"]
    assert C.narrowed(counts, "gam") == ["Games"] and C.narrowed(counts, "vid") == [
        "Audio and Video"
    ]
    assert C.narrowed(counts, "office") == []  # none of them has applications


def test_the_grid_chunks_into_rows_and_moves_over_the_cells() -> None:
    assert G.chunk(list(range(7)), 3) == [[0, 1, 2], [3, 4, 5], [6]]
    assert G.chunk([], 4) == []
    # 7 cells in rows of 3: 0 1 2 / 3 4 5 / 6
    step = lambda i, key: G.step(i, 7, key, 3)  # noqa: E731
    assert [step(2, "arrow_right"), step(6, "arrow_right"), step(0, "arrow_left")] == [3, 6, 0]
    assert [step(3, "arrow_left"), step(1, "arrow_up"), step(4, "arrow_up")] == [2, 1, 1]
    assert [step(0, "arrow_down"), step(3, "arrow_down"), step(6, "arrow_down")] == [3, 6, 6]
    assert step(5, "arrow_down") == 6  # from above a shorter last row: its last cell
    assert step(4, "arrow_down") == 6 and step(2, "arrow_down") == 5
    assert [step(4, "home"), step(1, "end"), step(3, "x")] == [0, 6, 3]
    assert G.step(0, 0, "arrow_down", 3) == 0


# -- the module ----------------------------------------------------------------------------------


def app(entry: str, name: str, *categories: str) -> Any:
    return SimpleNamespace(
        id=entry,
        name=name,
        generic_name="",
        comment="a comment",
        categories=tuple(categories),
        keywords=(),
    )


APPS = [
    app("chess.desktop", "Chess", "Game", "BoardGame"),
    app("fire.desktop", "Firefox", "Network", "WebBrowser"),
    app("gimp.desktop", "GIMP", "Graphics"),
    app("kate.desktop", "Kate", "Utility", "TextEditor"),
    app("mpv.desktop", "mpv", "AudioVideo", "Player"),
    app("odd.desktop", "Odd One"),
    app("tetris.desktop", "Tetris", "Game"),
]


class Rig:
    def __init__(self, **params: Any) -> None:
        params.setdefault("max_results", 8)
        params.setdefault("icon_size", 24)
        self.m, self.ctx, self.event = module(**params)
        self.logged: list[str] = []
        self.ctx.log = SimpleNamespace(
            debug=self.logged.append, warning=self.logged.append, error=self.logged.append
        )
        self.opened: list[str] = []
        self.m.opener = self.opened.append
        self.m.opener_there = True
        self.hidden_cbs: list[Any] = []
        self.ctx.surface.on_hidden = lambda cb: (
            self.hidden_cbs.append(cb) or SimpleNamespace(cancel=lambda: None)
        )

        def search(query: str, limit: int) -> list[Any]:
            words = query.casefold().split()
            return [a for a in APPS if all(w in a.name.casefold() for w in words)][:limit]

        self.ctx.apps.search = search
        self.launched: list[str] = []

        def launch(entry: str, *, use: Any = None, action: str = "", on_done: Any = None) -> None:
            self.launched.append(entry)
            self.ctx.call_soon(lambda: on_done(SimpleNamespace(ok=True, error="")))

        self.ctx.apps.launch = launch
        self.m.list_changed()
        self.ctx.drain()

    def type(self, text: str) -> None:
        self.m.search(self.event, text)
        self.ctx.drain()

    def key(self, name: str) -> None:
        self.m.key(Event("key", "Apps@1", key=name))
        self.ctx.drain()

    def names(self) -> list[str]:
        return [r["name"] for r in self.ctx.sent["results"]]

    def kinds(self) -> set[str]:
        return {r["kind"] for r in self.ctx.sent["results"]}

    def until(self, check: Any) -> bool:
        return self.ctx.drain(check, 5.0)


@pytest.fixture
def rig() -> Any:
    made: list[Rig] = []

    def make(**params: Any) -> Rig:
        r = Rig(**params)
        made.append(r)
        return r

    yield make
    for r in made:
        r.m.stop()


def test_with_the_default_params_none_of_the_new_code_is_imported_or_started(rig: Any) -> None:
    for name in ("launcher_files", "launcher_categories", "launcher_grid"):
        sys.modules.pop(f"tess_shell.modules.{name}", None)
    r = rig(providers="Applications")
    before = threading.active_count()
    for text in ("", "/report", "#games", "#", "kate", "/"):
        r.type(text)
        assert r.ctx.sent["mode"] == "SEARCH" and r.ctx.sent["as_grid"] is False
    r.key("arrow_left")
    assert r.ctx.sent["layout"] == "LIST" and r.ctx.sent["grid"] == []
    assert not [n for n in sys.modules if n.startswith("tess_shell.modules.launcher_")]
    assert threading.active_count() == before and r.hidden_cbs == []
    assert r.m.groups is None and r.m.hidden_sub is None
    import ast

    top = ast.parse(Path(A.__file__).read_text()).body
    imported = {a.name for n in top if isinstance(n, ast.ImportFrom) for a in n.names} | {
        a.name for n in top if isinstance(n, ast.Import) for a in n.names
    }
    assert not imported & {"launcher_files", "launcher_categories", "launcher_grid"}


def test_the_new_params_are_checked_at_load_and_name_the_param() -> None:
    m = A.Applications()
    base: dict[str, Any] = {"max_results": 8, "icon_size": 24}
    m.validate_use(SimpleNamespace(params=base))
    ok = {**base, "providers": "Applications, Files, Categories", "files_dirs": "~/a, /srv/b"}
    m.validate_use(SimpleNamespace(params={**ok, "layout": "GRID", "grid_columns": 5}))
    m.validate_use(SimpleNamespace(params={**ok, "layout": "grid", "files_hidden": True}))
    cases = {
        "layout": ["TILES", 3, ""],
        "grid_columns": [1, 9, 2.5, "4", True],
        "files_depth": [0, 7, 2.5, True, "3"],
        "files_scan_max": [999, 200_001, 1000.5, False],
        "files_hidden": ["yes", 1],
        "files_dirs": ["/", "docs", "/proc", "$HOME/x", 3],
    }
    for name, values in cases.items():
        for value in values:
            with pytest.raises(ValueError, match="files_dirs|" + name):
                m.validate_use(SimpleNamespace(params={**base, name: value}))
    assert A.providers_of("Files, Categories") == ["Files", "Categories"]


def make_files(tmp_path: Path) -> Path:
    root = tmp_path / "docs"
    tree(root, ["report.odt", "Reports/summary.txt", "notes/old report.txt", "other.txt"])
    return root


def test_a_slash_query_lists_matching_names_with_their_folder_and_opens_one_on_enter(
    rig: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = make_files(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    r = rig(providers="Applications, Files", files_dirs=str(root))
    r.type("/report")
    assert r.until(lambda: r.ctx.sent.get("message") == "" and len(r.names()) == 3)
    assert set(r.names()) == {"Reports", "report.odt", "old report.txt"}
    assert r.kinds() == {"FILE"} and r.ctx.sent["mode"] == "FILES"
    folders = {row["name"]: row["comment"] for row in r.ctx.sent["results"]}
    assert folders["report.odt"] == "~/docs" and folders["old report.txt"] == "~/docs/notes"
    icons = {row["name"]: row["icon"] for row in r.ctx.sent["results"]}
    assert icons["Reports"] != icons["report.odt"]
    assert r.ctx.sent["selected_id"].startswith("file:") and "/" not in r.ctx.sent["selected_id"]
    r.type("/report.odt")
    assert r.until(lambda: r.names() == ["report.odt"])
    r.m.launch_selected(r.event)
    assert r.until(lambda: r.opened)
    assert r.opened == [str(root / "report.odt")]
    r.ctx.drain()
    assert r.ctx.hidden == 1 and r.ctx.sent["query"] == ""
    assert r.m.recents.apps == [] and not any("report" in line for line in r.logged)


def test_a_slash_alone_shows_nothing_and_applications_are_not_mixed_in(
    rig: Any, tmp_path: Path
) -> None:
    root = make_files(tmp_path)
    r = rig(providers="Applications, Files", files_dirs=str(root))
    r.type("/")
    assert r.names() == [] and r.ctx.sent["mode"] == "FILES"
    r.type("/zzzz")
    assert r.until(lambda: r.ctx.sent["message"] == "No results")
    r.type("kate")
    assert r.ctx.sent["mode"] == "SEARCH"


def test_files_on_with_no_folder_says_so_in_one_row_and_starts_no_walk(rig: Any) -> None:
    r = rig(providers="Applications, Files")
    before = threading.active_count()
    r.type("/x")
    assert r.names() == [F_NONE] and r.ctx.sent["mode"] == "FILES"
    r.m.launch_selected(r.event)  # Enter on the note does nothing
    assert r.opened == [] and r.ctx.hidden == 0
    assert threading.active_count() == before and r.m.hidden_sub is None


F_NONE = "No folders to search: set files_dirs"


def test_a_cut_walk_says_so_and_the_list_goes_when_the_panel_hides(
    rig: Any, tmp_path: Path
) -> None:
    root = tmp_path / "many"
    tree(root, [f"file{i:04d}.txt" for i in range(1_100)])
    r = rig(providers="Applications, Files", files_dirs=str(root), files_scan_max=1_000)
    r.type("/file")
    assert r.until(lambda: r.ctx.sent["message"] == A.FILES_CUT)
    assert len(r.names()) == 8 and r.kinds() == {"FILE"}
    state = r.m.states["Apps@1"]
    listing = state.listing
    assert listing is not None and listing.size() == 1_000
    assert len(r.hidden_cbs) == 1
    r.hidden_cbs[0](r.ctx.use)  # the Panel closed
    r.ctx.drain()
    assert state.listing is None and listing.names == [] and listing.cancel.is_set()
    assert r.ctx.sent["query"] == "" and r.kinds() == {"APP"}
    r.type("/file")  # the next opening walks again
    assert r.until(lambda: len(r.names()) == 8)
    assert r.m.states["Apps@1"].listing is not listing


def test_a_second_slash_query_reuses_the_one_walk(rig: Any, tmp_path: Path) -> None:
    root = make_files(tmp_path)
    r = rig(providers="Applications, Files", files_dirs=str(root))
    r.type("/r")
    assert r.until(lambda: state_done(r))
    first = r.m.states["Apps@1"].listing
    r.type("/re")
    r.type("/rep")
    assert r.m.states["Apps@1"].listing is first


def state_done(r: Rig) -> bool:
    listing = r.m.states["Apps@1"].listing
    return bool(listing is not None and listing.done)


def test_no_opener_hides_the_file_rows_with_one_warning(rig: Any, tmp_path: Path) -> None:
    r = rig(providers="Applications, Files", files_dirs=str(make_files(tmp_path)))
    r.m.opener_there = False
    r.type("/report")
    r.type("/reports")
    assert r.ctx.sent["mode"] == "SEARCH" and r.m.states["Apps@1"].listing is None
    assert [line for line in r.logged if "Files provider is off" in line] == [
        "the Files provider is off: xdg-open is not installed"
    ]


def test_a_failed_open_keeps_the_panel_and_says_so(rig: Any, tmp_path: Path) -> None:
    r = rig(providers="Applications, Files", files_dirs=str(make_files(tmp_path)))

    def fail(path: str) -> None:
        raise OSError("no opener")

    r.m.opener = fail
    r.type("/report.odt")
    assert r.until(lambda: r.names() == ["report.odt"])
    r.m.launch_selected(r.event)
    assert r.until(lambda: r.ctx.sent["message"] == "Could not open the file")
    assert r.ctx.hidden == 0


def test_hash_lists_the_categories_with_counts_and_a_category_lists_its_applications(
    rig: Any,
) -> None:
    r = rig(providers="Applications, Categories")
    r.type("#")
    assert r.names() == ["Audio and Video", "Games", "Graphics", "Internet", "Other", "Utilities"]
    counts = {row["name"]: row["comment"] for row in r.ctx.sent["results"]}
    assert counts["Games"] == "2 applications" and counts["Graphics"] == "1 application"
    assert r.kinds() == {"CATEGORY"} and r.ctx.sent["mode"] == "CATEGORY"
    r.type("#gam")
    assert r.names() == ["Games"] and r.ctx.sent["selected_id"] == "cat:games"
    r.m.launch_selected(r.event)  # Enter puts the category in the field
    assert r.ctx.sent["query"] == "#games "
    assert r.names() == ["Chess", "Tetris"] and r.kinds() == {"APP"}
    assert r.ctx.hidden == 0
    r.type("#games tet")
    assert r.names() == ["Tetris"]
    r.type("#games")  # Backspace past the space: the rows again
    assert r.names() == ["Games"]
    r.type("#audioandvideo ")
    assert r.names() == ["mpv"]
    r.type("#other ")
    assert r.names() == ["Odd One"]
    r.type("#games ")
    r.m.launch_selected(r.event)  # an application row of a category launches as any other
    r.ctx.drain()
    assert r.launched == ["chess.desktop"] and r.ctx.sent["query"] == ""


def test_the_category_grouping_is_made_once_and_again_when_the_index_changes(rig: Any) -> None:
    r = rig(providers="Applications, Categories")
    calls: list[str] = []
    real = r.ctx.apps.search
    r.ctx.apps.search = lambda q, n: calls.append(q) or real(q, n)
    r.type("#")
    r.type("#g")
    assert calls.count("") == 1
    r.m.index_changed()
    r.type("#gr")
    assert calls.count("") == 2


def grid_cells(r: Rig) -> list[list[str]]:
    return [[c["name"] for c in line["cells"]] for line in r.ctx.sent["grid"]]


def test_grid_chunks_the_application_rows_and_only_those(rig: Any) -> None:
    r = rig(
        providers="Applications, Calculator, Categories, Files",
        layout="GRID",
        grid_columns=3,
        max_results=7,
    )
    r.type("")
    assert r.ctx.sent["as_grid"] is True and r.ctx.sent["layout"] == "GRID"
    assert r.ctx.sent["columns"] == 3 and r.ctx.sent["cell_width"] == (456 - 2 * 4) // 3
    assert grid_cells(r) == [["Chess", "Firefox", "GIMP"], ["Kate", "mpv", "Odd One"], ["Tetris"]]
    chosen = [c["name"] for line in r.ctx.sent["grid"] for c in line["cells"] if c["selected"]]
    assert chosen == ["Chess"] and r.ctx.sent["selected_id"] == "chess.desktop"
    assert len(r.ctx.sent["results"]) == 7 and r.ctx.sent["row_count"] == 7
    assert r.ctx.sent["grid_height"] == 3 * (r.ctx.sent["cell_height"] + 4)
    r.type("=1+1")
    assert r.ctx.sent["as_grid"] is False and r.ctx.sent["grid"] == []
    r.type("#")
    assert r.ctx.sent["as_grid"] is False and r.ctx.sent["mode"] == "CATEGORY"
    r.type("#games ")
    assert r.ctx.sent["as_grid"] is True and grid_cells(r) == [["Chess", "Tetris"]]
    r.type("/x")
    assert r.ctx.sent["as_grid"] is False
    r.type("t")
    assert r.ctx.sent["as_grid"] is True


def test_grid_keys_move_over_the_cells_and_the_selection_is_said(rig: Any) -> None:
    r = rig(layout="GRID", grid_columns=3, max_results=7)
    r.type("")

    def at() -> str:
        return str(r.ctx.sent["selected_id"])

    r.key("arrow_right")
    r.key("arrow_right")
    r.key("arrow_right")  # past the end of the row: the next row
    assert at() == "kate.desktop"
    r.key("arrow_down")
    assert at() == "tetris.desktop"  # from above the shorter last row: its last cell
    r.key("arrow_down")
    assert at() == "tetris.desktop"  # no wrap
    r.key("arrow_up")
    r.key("arrow_up")
    assert at() == "chess.desktop"  # 6 -> 3 (Kate) -> 0 (Chess)
    r.key("end")
    assert at() == "tetris.desktop"
    r.key("home")
    r.key("arrow_left")
    assert at() == "chess.desktop"  # no wrap at the first cell
    r.key("arrow_up")
    assert at() == "chess.desktop"
    r.key("arrow_down")
    assert at() == "kate.desktop" and r.ctx.said[-1] == "Kate, 4 of 7"
    r.m.launch_selected(r.event)  # Enter starts the selected cell's application
    r.ctx.drain()
    assert r.launched == ["kate.desktop"] and r.ctx.hidden == 1


def test_in_list_layout_left_right_home_end_move_nothing(rig: Any) -> None:
    r = rig(layout="LIST")
    r.type("")
    for name in ("arrow_right", "end", "arrow_left", "home"):
        r.key(name)
        assert r.ctx.sent["selected_id"] == "chess.desktop" and r.ctx.sent["as_grid"] is False
    r.key("arrow_down")
    assert r.ctx.sent["selected_id"] == "fire.desktop"


# -- the real Panel ------------------------------------------------------------------------------


def test_the_panel_draws_the_grid_in_rows_and_the_arrows_and_enter_work(tmp_path: Path) -> None:
    from tests.launcher_rig import launcher_desk

    entries = {f"App {n}": {"Exec": "fake-app"} for n in range(7)}
    with launcher_desk(tmp_path, entries, params="layout: GRID, grid_columns: 3") as d:
        d.toggle()
        cells = [k for k in d.panel.view.nodes if k.split("/")[-1] == "Cell"]
        rows = [k for k in d.panel.view.nodes if k.split("/")[-1] == "Grid_Row"]
        assert len(cells) == 7 and len(rows) == 3 and d.rows() == []  # no list row is drawn
        titles = [
            str(n.get("text"))
            for k, n in d.panel.view.nodes.items()
            if k.split("/")[-1] == "Cell_Title"
        ]
        assert titles == [f"App {n}" for n in range(7)]
        d.press("arrow_down")
        d.press("arrow_right")
        d.press("enter")
        assert d.settle(lambda: d.runner.started)
        assert len(d.runner.started) == 1  # App 4: row 2, column 2


def test_the_panel_in_list_layout_draws_no_grid(tmp_path: Path) -> None:
    from tests.launcher_rig import launcher_desk

    with launcher_desk(tmp_path, {"One": {"Exec": "fake-app"}}) as d:
        d.toggle()
        assert [k for k in d.panel.view.nodes if k.split("/")[-1] in ("Cell", "Grid_Row")] == []
        assert len(d.rows()) == 1
