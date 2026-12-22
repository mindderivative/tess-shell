"""Shortlist: a row of names the user can reorder."""

from __future__ import annotations

from tess_shell import Event, Module, action
from tess_shell.modules.context import UseRecord


class Shortlist(Module):
    def start(self) -> None:
        # one instance serves every use, so the order is kept by use key
        self.order: dict[str, list[str]] = {}
        for use in self.ctx.uses.values():
            self.show(use)

    def use_added(self, use: UseRecord) -> None:
        self.show(use)

    def use_removed(self, use: UseRecord) -> None:
        self.order.pop(use.key, None)

    def show(self, use: UseRecord) -> None:
        names = self.order.get(use.key)
        if names is None:
            text = str(use.params.get("items", ""))
            names = self.order[use.key] = [n.strip() for n in text.split(",") if n.strip()]
        self.ctx.send("entries", [{"name": n} for n in names], use=use)

    def put(self, use: UseRecord, name: str, to_index: int) -> None:
        """Move ``name`` to a place (0 is the first), say where it went and show the row."""
        names = self.order[use.key]
        if name not in names or not 0 <= to_index < len(names) or names.index(name) == to_index:
            return
        names.remove(name)
        names.insert(to_index, name)
        self.show(use)
        self.ctx.announce(f"{name}, position {to_index + 1} of {len(names)}", use=use)

    @action
    def move(self, event: Event, from_index: int, to_index: int) -> None:
        """The user dragged a name, or pressed Alt and an arrow on it (the engine did that):
        ``from_index`` and ``to_index`` count the names (0 is the first)."""
        use = self.ctx.uses.get(event.use)
        names = self.order.get(event.use, [])
        if use is not None and 0 <= from_index < len(names):
            self.put(use, names[from_index], to_index)

    @action
    def key(self, event: Event, name: str) -> None:
        """Alt and Left or Right on a name, on an engine that has no Reorderable (on one that has,
        the engine moves the name and calls ``move``, and this is not called for that key)."""
        use = self.ctx.uses.get(event.use)
        if use is None or not event.alt or event.ctrl or event.shift or event.meta:
            return
        step = {"arrow_left": -1, "arrow_right": 1}.get(event.key or "")
        names = self.order.get(event.use, [])
        if step is not None and name in names:
            self.put(use, name, names.index(name) + step)
