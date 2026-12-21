"""The launcher's Emoji provider (Launcher Extras > Emoji): the shipped table, the search, the rows,
and Enter copying the emoji as text. No network: nothing here opens a socket."""

from __future__ import annotations

from typing import Any

import pytest

from tess_shell.modules import emoji as E
from tests.test_launcher_calculator import A, Clip, module, type_query


def test_the_table_is_shipped_data_with_names_and_no_skin_tones() -> None:
    items = E.table()
    assert 1000 < len(items) < 3000
    names = {i.name for i in items}
    assert "grinning face" in names and not any("skin tone" in n for n in names)
    assert any(i.name == "red heart" for i in items)


def test_the_search_ranks_name_starts_first_and_every_word_must_match_and_is_capped() -> None:
    found = E.search("smile")
    assert 0 < len(found) <= E.LIMIT
    assert "smil" in found[0].folded_name
    assert E.search("red heart")[0].name == "red heart"
    assert E.search("zzzzqqq") == [] and E.search("   ") == []
    assert len(E.search("face")) == E.LIMIT
    assert E.search("HEART") == E.search("heart")  # no case


@pytest.mark.parametrize(
    ("query", "words"),
    [(":smile", "smile"), (":red heart", "red heart"), (":  ", None), (":", None), ("smile", None),
     (":=1", None), (":sm\x00", None), (":" + "a" * 60, None), (": smile", None)],
)  # fmt: skip
def test_which_queries_are_emoji_queries(query: str, words: str | None) -> None:
    assert E.query_of(query) == words


def emoji_module(clip: Clip | None = None, **params: Any) -> tuple[Any, Any, Any]:
    params.setdefault("providers", "Applications, Emoji")
    return module(clip, **params)


def test_a_colon_query_shows_only_emoji_rows_and_enter_copies_the_first_as_text() -> None:
    clip = Clip()
    m, ctx, event = emoji_module(clip)
    type_query(m, ctx, event, ":smile")
    rows = ctx.sent["results"]
    assert 0 < len(rows) <= 8 and {r["kind"] for r in rows} == {"EMOJI"}
    assert ctx.sent["mode"] == "EMOJI"
    assert ":smile" not in ctx.searches  # no application search for an emoji query
    first = E.search("smile")[0]
    assert rows[0]["name"] == f"{first.char}  {first.name}"
    m.launch_selected(event)
    assert ctx.drain(lambda: bool(clip.written))
    assert clip.written == [first.char]
    assert ctx.hidden == 1 and ctx.sent["query"] == ""


def test_a_click_on_a_row_copies_that_emoji_and_a_failed_copy_says_so() -> None:
    clip = Clip(ok=False)
    m, ctx, event = emoji_module(clip)
    type_query(m, ctx, event, ":heart")
    second = E.search("heart")[1]
    m.launch(event, "emoji:" + second.char)
    assert ctx.drain(lambda: ctx.sent.get("message") == "Could not copy the emoji")
    assert ctx.hidden == 0


def test_a_lone_colon_without_the_provider_and_a_query_with_no_match_show_no_emoji() -> None:
    m, ctx, event = emoji_module()
    type_query(m, ctx, event, ":")
    assert ctx.sent["mode"] == "SEARCH"
    type_query(m, ctx, event, ":zzzzqqq")
    assert ctx.sent["results"] == [] and ctx.sent["mode"] == "EMOJI"
    off, ctx2, event2 = emoji_module(providers="Applications")
    type_query(off, ctx2, event2, ":smile")
    assert ctx2.sent["mode"] == "SEARCH" and ctx2.searches[-1] == ":smile"


def test_emoji_is_a_provider_name() -> None:
    assert A.providers_of("Applications, Emoji") == ["Applications", "Emoji"]
