"""The Layout_OSD: the keyboard layout on-screen display (SH-12). It follows KDE's keyboard layouts
interface (``org.kde.keyboard``, ``/Layouts``: ``getLayoutsList``, ``getLayout`` and the
``layoutChanged`` and ``layoutListChanged`` signals, as the Keyboard_Layout module does) and, when
the active layout changes, shows the Panel that holds it for ``duration`` milliseconds
(``ctx.surface.show``; the Panel's own ``Hide_After`` is replaced by it for that show).

Nothing is shown for the first reading, for the service appearing or coming back, for a change of
the list of layouts (the layout that is active then is the baseline), or while there is a single
layout. A layout is compared by its names, not by its place in the list, so a list that is only
reordered shows nothing. With no keyboard service on the bus the module has nothing to show.

Keys sent: ``layout`` (the short name, ``"US"``, with ``-variant`` when ``show_variant``), ``name``
(the long name, ``"English (US)"``), ``readout`` (the long name again: the text under the code) and
``label`` (the accessible name of the group, ``"Keyboard layout, English (US)"``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from tess_shell import Module
from tess_shell.modules.keyboard_layout import (
    CALL_TIMEOUT,
    KBD,
    KBD_INTERFACE,
    KBD_PATH,
    parse_list,
    short_label,
)
from tess_shell.modules.osd import OsdMixin

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord

Layout = tuple[str, str, str]  # (short, variant, long), as the keyboard service lists it


def values(layout: Layout, show_variant: bool) -> dict[str, Any]:
    return {
        "layout": short_label(layout, "Upper", show_variant),
        "name": layout[2],
        "readout": layout[2],
        "label": f"Keyboard layout, {layout[2]}",
    }


class Layout_OSD(OsdMixin, Module):
    NAME = "Layout_OSD"

    def __init__(self) -> None:
        super().__init__()
        self.layouts: list[Layout] = []
        self.baseline: Layout | None = None  # the active layout; None until the first reading
        self.stopped = False
        self.subs: list[Any] = []
        self.proxy: Any = None

    def start(self) -> None:
        self.stopped = False
        self.ctx.send("layout", "")
        self.ctx.send("name", "")
        self.ctx.send("readout", "")
        self.ctx.send("label", "Keyboard layout")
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
                lambda *body: self.ctx.call_soon(lambda: self.reread(False)),
                interface=KBD_INTERFACE,
            )
        )
        bus.run(self.read(False))

    def stop(self) -> None:
        self.stopped = True
        for sub in self.subs:
            sub.cancel()
        self.subs.clear()

    def reload(self) -> None:
        self.publish()

    def use_added(self, use: UseRecord) -> None:
        super().use_added(use)
        self.publish()

    def on_service_found(self, name: str) -> None:
        if name == KBD:
            self.ctx.call_soon(lambda: self.reread(False))  # its layout is the new baseline

    def on_service_lost(self, name: str) -> None:
        if name == KBD:
            self.ctx.call_soon(self.gone)

    def gone(self) -> None:
        self.layouts, self.baseline = [], None

    # -- reading (service thread, then the loop) --------------------------------------------------

    def reread(self, show: bool) -> None:
        self.ctx.dbus.session().run(self.read(show))

    async def read(self, show: bool) -> None:
        """The list and the active index. The bus is asked first whether anybody owns the name, so
        nothing is started by activation. ``show``: a change of the active layout is shown."""
        bus = self.ctx.dbus.session()
        daemon = bus.proxy("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus")
        try:
            owned = await daemon.call("NameHasOwner", [KBD], "s", timeout=CALL_TIMEOUT)
            if owned is not True:
                self.ctx.call_soon(self.gone)
                return
            raw = await self.proxy.call("getLayoutsList", interface=KBD_INTERFACE)
            index = await self.proxy.call("getLayout", interface=KBD_INTERFACE)
        except Exception as exc:  # no keyboard service (or it left): nothing to show
            self.ctx.log.debug(f"the keyboard layout could not be read ({type(exc).__name__})")
            self.ctx.call_soon(self.gone)
            return
        layouts = parse_list(raw)
        self.ctx.call_soon(lambda: self.read_done(layouts, index, show))

    # -- the layout (loop thread) -----------------------------------------------------------------

    def active(self, layouts: list[Layout], index: Any) -> Layout | None:
        if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(layouts):
            return None
        return layouts[index]

    def read_done(self, layouts: list[Layout], index: Any, show: bool) -> None:
        if self.stopped:
            return
        self.layouts = layouts
        self.settle(self.active(layouts, index), show)

    def layout_changed(self, index: Any) -> None:
        """The signal; an index the list does not have means the list is old: read it again once,
        then compare."""
        if self.stopped or isinstance(index, bool) or not isinstance(index, int):
            return
        if 0 <= index < len(self.layouts):
            self.settle(self.layouts[index], True)
        else:
            self.reread(True)

    def settle(self, now: Layout | None, show: bool) -> None:
        before, self.baseline = self.baseline, now
        if now is None:
            return
        self.publish()
        if show and before is not None and before != now and len(self.layouts) > 1:
            self.reveal()

    def publish(self) -> None:
        if self.baseline is None:
            return
        for use in list(self.ctx.uses.values()):
            variant = bool(use.params.get("show_variant", False))
            for key, value in values(self.baseline, variant).items():
                self.ctx.send(key, value, use)
