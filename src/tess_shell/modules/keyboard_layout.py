"""The Keyboard Layout module (Keyboard Layout Module): the active keyboard layout as a short code,
a switch to the next one, and a menu to choose one. A front for KWin's keyboard layouts interface
(``org.kde.keyboard``, ``/Layouts``) on the session bus; the layouts themselves stay in the system
settings.

The label changes only when ``layoutChanged`` arrives, never from the return of a call, so it cannot
disagree with the compositor (a keyboard shortcut changes the layout too). Idle there is no timer,
no poll and no traffic beyond two signals."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from tess_shell.modules.calls import caller_use, toggle_off

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord

KBD = "org.kde.keyboard"
KBD_PATH = "/Layouts"
KBD_INTERFACE = "org.kde.KeyboardLayouts"
POPUP = "Keyboard_Layout_Popup"
CALL_TIMEOUT = 5.0
CASES = ("Upper", "Lower", "Keep")
MAX_LAYOUTS = 64  # more than KDE allows: a bound on what an answer can make us hold
MAX_TEXT = 64  # the longest name or code kept


def check_params(params: Any) -> None:
    """Reject a use's bad params at load (``ValueError``)."""
    if params.get("Case", "Upper") not in CASES:
        raise ValueError("Case is Upper, Lower or Keep")


def parse_list(raw: Any) -> list[tuple[str, str, str]]:
    """``(short, variant, long)`` for each layout of a ``getLayoutsList`` answer; anything that is
    not a list of three strings is left out."""
    out: list[tuple[str, str, str]] = []
    for item in list(raw or [])[:MAX_LAYOUTS]:
        try:
            short, variant, long = (str(x)[:MAX_TEXT] for x in item)
        except TypeError, ValueError:
            continue
        out.append((short, variant, long))
    return out


def short_label(layout: tuple[str, str, str], case: str, show_variant: bool) -> str:
    text = layout[0] + (f"-{layout[1]}" if show_variant and layout[1] else "")
    return text.upper() if case == "Upper" else text.lower() if case == "Lower" else text


class KeyboardLayoutMixin:
    """State and actions; ``ctx`` is the module's context. One list for every use."""

    ctx: Any

    def __init__(self) -> None:
        self.layouts: list[tuple[str, str, str]] = []
        self.index = -1
        self.owner = False
        self.error = ""
        self.first = True  # the first read is not a change to announce
        self.rereading = False
        self.stopped = False
        self.subs: list[Any] = []
        self.proxy: Any = None

    # -- the lifecycle --

    def validate_use(self, use: UseRecord) -> None:
        check_params(use.params)

    def params(self) -> Any:
        use = next(iter(self.ctx.uses.values()), None)
        return use.params if use is not None else {}

    def start(self) -> None:
        self.stopped = False
        bus = self.ctx.dbus.session()
        self.proxy = bus.proxy(KBD, KBD_PATH, KBD_INTERFACE, optional=True)
        self.subs.append(
            self.proxy.on_signal(
                "layoutChanged",
                lambda index: self.ctx.call_soon(lambda: self.layout_changed(index)),
                interface=KBD_INTERFACE,
            )
        )
        self.subs.append(
            self.proxy.on_signal(
                "layoutListChanged",
                lambda *body: self.ctx.call_soon(self.reread),
                interface=KBD_INTERFACE,
            )
        )
        bus.run(self.read_all())
        self.publish()

    def reread(self) -> None:
        self.ctx.dbus.session().run(self.read_all())

    def reload(self) -> None:
        self.publish()

    def use_added(self, use: UseRecord) -> None:
        self.publish()

    def stop(self) -> None:
        self.stopped = True  # a read or a call still on its way changes nothing any more
        for sub in self.subs:
            sub.cancel()
        self.subs.clear()
        self.close_popup()
        self.owner = False
        self.layouts, self.index = [], -1

    def on_service_found(self, name: str) -> None:
        if name == KBD:
            self.ctx.call_soon(self.reread)

    def on_service_lost(self, name: str) -> None:
        if name == KBD:
            self.ctx.call_soon(self.gone)

    def gone(self) -> None:
        if self.stopped:
            return
        self.rereading = False
        self.owner = False
        self.layouts, self.index = [], -1
        self.publish()

    # -- reading (service thread, then the loop) --

    async def read_all(self) -> None:
        """The list and the active index. The bus is asked first whether anybody owns the name, so
        nothing is started by activation."""
        bus = self.ctx.dbus.session()
        daemon = bus.proxy("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus")
        try:
            owned = await daemon.call("NameHasOwner", [KBD], "s", timeout=CALL_TIMEOUT)
            if owned is not True:
                self.ctx.call_soon(self.gone)
                return
            raw = await self.proxy.call("getLayoutsList", interface=KBD_INTERFACE)
            index = await self.proxy.call("getLayout", interface=KBD_INTERFACE)
        except Exception as exc:
            self.ctx.log.debug(f"keyboard layout: could not read ({type(exc).__name__})")
            self.ctx.call_soon(self.gone)
            return
        layouts = parse_list(raw)
        self.ctx.call_soon(lambda: self.read_done(layouts, index))

    def read_done(self, layouts: list[tuple[str, str, str]], index: Any) -> None:
        if self.stopped:
            return
        old = self.index
        self.owner = True
        self.layouts = layouts
        self.rereading = False
        self.index = index if isinstance(index, int) and not isinstance(index, bool) else -1
        self.error = ""
        if not layouts:
            self.ctx.log.warning("keyboard layout: the desktop lists no layout")
        elif not 0 <= self.index < len(layouts):
            self.error = "The active layout is not in the list"
        self.publish()
        self.announce_change(old)

    def layout_changed(self, index: Any) -> None:
        """The signal: the only thing that changes the shown layout."""
        if self.stopped:
            return
        if isinstance(index, bool) or not isinstance(index, int):
            return
        old = self.index
        if not 0 <= index < len(self.layouts):
            if not self.rereading:  # the list may have changed: read it once more
                self.rereading = True
                self.reread()
            return
        self.index = index
        self.error = ""
        self.publish()
        self.announce_change(old)

    def announce_change(self, old: int) -> None:
        if self.first:
            self.first = False
            return
        now = self.current()
        if old != self.index and now is not None and bool(self.params().get("Announce", False)):
            self.ctx.announce(f"Keyboard layout {now[2]}", politeness="polite")

    # -- what is shown --

    def current(self) -> tuple[str, str, str] | None:
        return self.layouts[self.index] if 0 <= self.index < len(self.layouts) else None

    def visible(self) -> bool:
        if not self.owner or not self.layouts:
            return False
        return len(self.layouts) > 1 or not bool(self.params().get("Hide_When_Single", True))

    def label(self) -> str:
        params = self.params()
        now = self.current()
        if now is None:
            return ""
        return short_label(now, str(params.get("Case", "Upper")), bool(params.get("Show_Variant")))

    def popup_data(self) -> dict[str, Any]:
        params = self.params()
        case, variant = str(params.get("Case", "Upper")), bool(params.get("Show_Variant"))
        rows = []
        for i, layout in enumerate(self.layouts):
            code = short_label(layout, case, variant)
            rows.append(
                {
                    "index": i, "name": layout[2], "code": code, "active": i == self.index,
                    "label": f"{layout[2]}, {code}" + (", active" if i == self.index else ""),
                }
            )  # fmt: skip
        return {"layouts": rows, "error": self.error, "has_error": bool(self.error)}

    def publish(self) -> None:
        now = self.current()
        long = now[2] if now else ""
        label = self.label()
        values: dict[str, Any] = {
            "present": self.visible(),
            "layout": label,
            "variant": now[1] if now else "",
            "name": long,
            "index": self.index,
            "count": len(self.layouts),
            "error": self.error,
            "tooltip": long or "Keyboard layout",
            "can_act": len(self.layouts) > 1,
            "description": f"Keyboard layout, {long}" if long else "Keyboard layout",
        }
        for key, value in values.items():
            self.ctx.send(key, value)
        if self.ctx.is_popup_open(POPUP):
            self.ctx.update_popup(POPUP, self.popup_data())

    # -- the actions' work --

    def do_activate(self, event: Any) -> None:
        """A press: the menu with ``Menu``, else the next layout. A single layout has no action."""
        if len(self.layouts) < 2:
            return
        if bool(self.params().get("Menu", False)):
            self.do_open(event)
        else:
            self.call("switchToNextLayout")

    def do_next(self, event: Any) -> None:
        if len(self.layouts) > 1:
            self.call("switchToNextLayout")

    def do_previous(self, event: Any) -> None:
        if len(self.layouts) > 1:
            self.call("switchToPreviousLayout")

    def do_scroll(self, event: Any, delta: Any) -> None:
        if not bool(self.params().get("Scroll", True)) or not isinstance(delta, (int, float)):
            return
        if delta > 0:
            self.do_next(event)
        elif delta < 0:
            self.do_previous(event)

    def do_choose(self, event: Any, index: Any) -> None:
        """Choose a layout of the list; an index that is not one is never sent."""
        if isinstance(index, bool) or not isinstance(index, int):
            return
        if not 0 <= index < len(self.layouts):
            return
        self.close_popup()
        self.call("setLayout", index, "u")

    def do_open(self, event: Any) -> None:
        use = caller_use(self.ctx, event)
        if use is None or len(self.layouts) < 2:
            return
        if self.ctx.is_popup_open(POPUP):
            toggle_off(self.ctx, event, use, POPUP)
            return
        self.ctx.popup(POPUP, data=self.popup_data(), use=use)

    def do_close(self, event: Any) -> None:
        self.close_popup()

    def close_popup(self) -> None:
        if self.ctx.is_popup_open(POPUP):
            use = next(iter(self.ctx.uses.values()), None)
            if use is not None:
                self.ctx.popup(POPUP, use=use)

    def call(self, method: str, argument: Any = None, signature: str = "") -> None:
        """One call to the interface; a failure (or ``setLayout`` answering false) is shown and said
        assertively. The shown layout is not touched: only the signal does that."""
        if not self.owner or self.stopped:
            return  # nobody to ask: a call to a name nobody owns could start a service
        args = [] if argument is None else [argument]

        async def go() -> None:
            try:
                result = await self.proxy.call(
                    method, args, signature, interface=KBD_INTERFACE, timeout=CALL_TIMEOUT
                )
            except Exception:
                self.ctx.call_soon(self.call_failed)
                return
            if method == "setLayout" and result is False:
                self.ctx.call_soon(self.call_failed)

        self.ctx.dbus.session().run(go())

    def call_failed(self) -> None:
        if self.stopped:
            return
        self.error = "Could not change the keyboard layout"
        self.ctx.announce(self.error, politeness="assertive")
        self.publish()
