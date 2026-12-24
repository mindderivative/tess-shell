"""Up and Down between the list rows of a Popup, a slider that leaves them to the rows, and the
clipboard list's search field and Delete key."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from tess_shell.modules.clipboard_history import ClipMixin
from tests.test_clipboard_history import FakeClipboard, entries, event, inst, module, wait
from tests.widgets_live import running

LAYOUT = """
        FlexBox {
            Name: Root
            Flex: VERTICAL
            Children {
                TextInput { Name: Search, Label: "Search" }
                Slider { Name: Out, Label: "Out", Value: 50, Width: 100 }
                FlexBox {
                    Role: LIST
                    Flex: VERTICAL
                    Children {
                        FlexBox {
                            Role: LISTITEM
                            Children {
                                Button { Name: A, Text: "a" }
                                Slider { Name: A2, Value: 10 }
                            }
                        }
                        FlexBox {
                            Role: LISTITEM
                            Children {
                                Button { Name: B, Text: "b" }
                                Slider { Name: B2, Value: 20 }
                            }
                        }
                    }
                }
            }
        }
"""


def test_rows_and_slider() -> None:
    with running(LAYOUT) as r:
        view = r.view
        view.row_keys = True
        nodes = {
            key.split("/")[0].split(".")[-1]: node
            for key, node in view.nodes.items()
            if node.get("focusable")
        }

        def focused() -> str:
            return next(n for n, node in nodes.items() if node.get("focused"))

        def move(step: int) -> str:
            view.move_row(step)
            return focused()

        nodes["Search"].focus()
        assert move(1) == "A"
        assert move(1) == "B"
        assert move(1) == "B"  # the last row stays
        assert move(-1) == "A"
        assert move(-1) == "Out"  # back above the list
        r.window.simulate("key_down", key="arrow_down")  # the slider leaves Down alone
        assert view.controls[nodes["Out"]].value == 50
        view.row_keys = False
        r.window.simulate("key_down", key="arrow_down")  # without rows it is the slider's
        assert view.controls[nodes["Out"]].value == 49
        view.row_keys = True
        nodes["B2"].focus()
        assert move(-1) == "A2"  # the same control of the row


class Fake(ClipMixin):
    def __init__(self) -> None:
        super().__init__()
        self.sent: list[Any] = []

    def publish(self) -> None:
        self.sent.append(self.popup_data())

    def save(self) -> None:
        pass


def test_search_and_delete_key() -> None:
    clip = Fake()
    clip.history.add("Café au lait", 1.0)
    clip.history.add("tea", 2.0)
    clip.do_search(None, "cafe AU")
    data = clip.sent[-1]
    assert [e["preview"] for e in data["entries"]] == ["Café au lait"] and data["has_entries"]
    clip.do_search(None, "zzz")
    assert clip.sent[-1]["empty_label"] == "No entry matches"

    class Key:
        ctrl = alt = meta = shift = False
        key = "enter"

    ident = clip.history.ordered()[0].id
    clip.do_row_key(Key(), ident)
    assert len(clip.history.entries) == 2
    Key.key = "delete"
    clip.do_row_key(Key(), ident)
    assert len(clip.history.entries) == 1


def test_the_clipboard_popup_from_the_keyboard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clip = FakeClipboard()
    with module(clip, tmp_path, monkeypatch) as w:
        clip.copy("alpha")
        clip.copy("beta")
        assert wait(w, lambda: entries(w) == ["beta", "alpha"])
        inst(w).do_open(event(w))
        popups = w.manager.popups
        assert wait(w, lambda: popups.current is not None)
        op = popups.current

        def press(key: str) -> None:
            op.window.simulate("key_down", key=key)
            op.window.simulate("key_up", key=key)
            wait(w, lambda: False, 0.05)

        def focused() -> tuple[int, int] | None:
            held = op.view.row_focus()
            return None if held is None else held[1]  # (row, control)

        press("arrow_down")  # from the header's switch to the first entry
        assert focused() == (0, 0), focused()
        press("arrow_down")
        assert focused() == (1, 0), focused()
        press("enter")
        assert clip.written == ["alpha"]
        press("delete")  # the row goes and the focus stays on the list
        assert entries(w) == ["beta"]
        assert focused() == (0, 0), focused()
        press("escape")
        assert wait(w, lambda: popups.current is None)
