"""What a module sees of the D-Bus service layer (D-Bus Service Layer > Python Contract).

Standard library only: the module host and a module author import these names, and neither may
import ``dbus_fast``. The implementation is ``tess_shell.services.layer``.

Threads. ``Bus.proxy``, ``Proxy.on_property_changed`` and ``Proxy.on_signal`` are plain functions
for the loop thread (they return at once; the work happens on the ``dbus`` service thread).
``Proxy.get`` and ``Proxy.call`` are coroutines that run on the service thread: start one with
``Bus.run`` (a future, any thread, never blocks) or ``Bus.run_blocking`` (any thread except the loop
thread and the service thread, where it raises :class:`BlockingCallError`). A callback given to
``on_property_changed`` or ``on_signal`` runs on the service thread: short, never blocking; it
calls ``ctx.send``, which crosses to the loop.
"""

from __future__ import annotations

import concurrent.futures
import enum
from collections.abc import Callable, Coroutine, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

CALL_TIMEOUT = 5.0  # seconds; every call has one


class ServiceState(enum.Enum):
    """What the layer knows of a service. ``UNAVAILABLE``: the well-known name has no owner (or
    the bus is not reachable)."""

    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"


class ServiceError(Exception):
    """A call failed. ``service`` is the bus name; ``name`` the D-Bus error name, if the service
    sent one."""

    def __init__(self, service: str, message: str, name: str = "") -> None:
        super().__init__(f"{service}: {message}")
        self.service = service
        self.detail = message  # without the service's name in front
        self.name = name


class ServiceTimeout(ServiceError):
    """The call did not finish within its timeout (default 5 s)."""


class ShellCallTimeout(RuntimeError):
    """A module that runs in its own process asked the shell something that answers at once in the
    shell's own process (``update_popup``, ``is_popup_open``, ``focus``, ``surface.hide``,
    ``apps.search``, ``icons.*``) and the shell did not answer in time (2 s). The message names the
    module and the call. Never raised for a module that runs in the shell. A ``RuntimeError``."""


class ServiceUnavailable(ServiceError):
    """The service has no owner on the bus (``ServiceUnknown``, ``NameHasNoOwner``, ``NoReply``) or
    the bus is not reachable. The layer has set the service's state to ``UNAVAILABLE``."""

    state = ServiceState.UNAVAILABLE


class BlockingCallError(RuntimeError):
    """A blocking form was used on the loop thread (or on the service thread, where it would wait
    for itself)."""


PropertyCallback = Callable[[Mapping[str, Any]], None]
SignalCallback = Callable[..., None]


class Subscription(Protocol):
    def cancel(self) -> None:
        """Stop the callback. The match rule goes with the last subscriber. The shell also cancels
        every subscription of a module when the module stops."""


class Proxy(Protocol):
    """One object on a service: a bus name and a path, with an optional default interface."""

    async def get(self, prop: str, *, interface: str | None = None, fresh: bool = False) -> Any:
        """The value of a property. Read from the cache the layer keeps for the interface (filled
        by one ``GetAll`` when the interface is first used, kept current from
        ``PropertiesChanged``); ``fresh=True`` asks the service (for a property that does not emit
        changes). Plain Python values: a ``Variant`` is unwrapped."""
        ...

    async def call(
        self,
        method: str,
        args: Sequence[Any] = (),
        signature: str = "",
        *,
        interface: str | None = None,
        timeout: float = CALL_TIMEOUT,
    ) -> Any:
        """Call a method. ``signature`` is the D-Bus type string of ``args``; an argument of type
        ``v`` is written as a ``(signature, value)`` pair (``("s", "")``). The result is the
        reply's one value, ``None`` for no value, or a tuple for several. Raises
        :class:`ServiceTimeout`, :class:`ServiceUnavailable` or :class:`ServiceError`."""
        ...

    async def set(
        self,
        prop: str,
        value: Any,
        signature: str,
        *,
        interface: str | None = None,
        timeout: float = CALL_TIMEOUT,
    ) -> None:
        """Write a property (``org.freedesktop.DBus.Properties.Set``); ``signature`` is the D-Bus
        type of the value. The cache follows from the service's ``PropertiesChanged``, not from
        this call. Raises as :meth:`call` does."""
        ...

    def on_property_changed(
        self, callback: PropertyCallback, *, interface: str | None = None, initial: bool = True
    ) -> Subscription:
        """``callback(changed)`` with a mapping of property name to value, on the service thread.
        The first call (unless ``initial=False``) holds every property, once the layer has read
        them; later calls hold what ``PropertiesChanged`` reports. When the service returns after
        it left the bus, the callback gets every property again (before ``on_service_found``)."""
        ...

    def on_signal(
        self, member: str, callback: SignalCallback, *, interface: str | None = None
    ) -> Subscription:
        """``callback(*body)`` for each signal of ``member`` from this object, on the service
        thread."""
        ...


class Bus(Protocol):
    def proxy(
        self, name: str, path: str, interface: str | None = None, *, optional: bool = False
    ) -> Proxy:
        """A proxy for the object ``path`` of the service ``name``. The layer watches ``name`` from
        now on (a well-known name): when its owner goes away the module gets
        ``on_service_lost(name)`` and ``available`` false, and ``on_service_found(name)`` with
        ``available`` true when an owner returns. An ``optional`` service (a value the module can
        do without) still gets the hooks, but does not count in ``available``, and its absence is
        only a debug line in the log."""
        ...

    def watch_prefix(
        self, prefix: str, on_added: Callable[[str], None], on_removed: Callable[[str], None]
    ) -> Subscription:
        """Follow every well-known name that starts with ``prefix`` (``org.mpris.MediaPlayer2.``):
        ``on_added(name)`` for each that has an owner now and for each that appears later,
        ``on_removed(name)`` when one goes. One ``ListNames`` at the start and one
        ``NameOwnerChanged`` rule, no polling; the callbacks run on the service thread. The names
        are not made services of the module: make a proxy for each with ``optional=True`` (a
        player may leave at any time without the module being unavailable). ``available`` stays
        true while the bus can be reached."""
        ...

    def forget(self, name: str) -> None:
        """Let go of a name the module made a proxy for (a player that left): its watch and its
        cached properties. Cancel the subscriptions on it first."""
        ...

    def state(self, name: str) -> ServiceState:
        """The state of a service this module has made a proxy for (any thread)."""
        ...

    async def request(
        self,
        name: str,
        path: str,
        interface: str,
        method: str,
        args: Sequence[Any] = (),
        signature: str = "",
        options: Mapping[str, Any] | None = None,
        *,
        token: str,
        timeout: float = CALL_TIMEOUT,
    ) -> tuple[int, dict[str, Any]]:
        """A call to a portal that ends in a ``Request`` (``Screenshot``, ``OpenFile``...): ``args``
        of ``signature``, then the options ``a{sv}`` (each value a ``(signature, value)`` pair;
        ``handle_token`` is added from ``token``, a name of letters, digits and ``_`` that is unique
        for this module's requests). Returns ``(code, results)`` when the portal answers, however
        long the user takes: code 0 done, 1 the user canceled, 2 ended otherwise. ``timeout`` is for
        the call itself. The match for the answer is on the bus before the call goes out. Raises as
        :meth:`Proxy.call` does. Run it with :meth:`run`."""
        ...

    async def close_request(self, name: str, token: str) -> None:
        """End the request made with ``token`` (the portal then answers it with code 1). One that
        is over is not an error."""
        ...

    def run[T](self, coro: Coroutine[Any, Any, T]) -> concurrent.futures.Future[T]:
        """Run ``coro`` on the service thread. Never blocks; any thread. An exception that nobody
        reads from the future is logged with the module's name."""
        ...

    def run_blocking[T](self, coro: Coroutine[Any, Any, T], timeout: float | None = None) -> T:
        """Run ``coro`` on the service thread and wait for it. Raises :class:`BlockingCallError`
        on the loop thread and on the service thread. ``timeout`` is for the whole wait; the
        calls inside have their own."""
        ...


class ModuleDBus(Protocol):
    """``ctx.dbus``. Nothing connects until a proxy is used; the system bus opens on the first
    use that needs it."""

    @property
    def available(self) -> bool:
        """True while every service this module made a proxy for has an owner (any thread). A
        service that is not read yet counts as absent, so this is false right after ``proxy()``;
        the layer sends ``available`` with ``ctx.send`` each time this value changes (the
        empty-state convention: ``Children`` wrap in ``If: available``). A module that also
        needs a condition of its own (a battery that is not present) sends a key of its own and
        combines the two in its layout; it does not send ``available`` itself."""
        ...

    def session(self) -> Bus: ...

    def system(self) -> Bus: ...

    def close(self) -> None:
        """End every subscription and watch of the module (the shell calls it when the module
        stops)."""
        ...


class ServiceHooks(Protocol):
    """The module's hooks, called on the loop thread."""

    def lost(self, name: str) -> None: ...

    def found(self, name: str) -> None: ...


class DBusPort(Protocol):
    """What the module host needs of the layer: one helper per module."""

    def for_module(
        self,
        module: str,
        send: Callable[[str, object], None],
        hooks: ServiceHooks,
    ) -> ModuleDBus: ...


# -- the sound server (Audio Module, ADR-0021 Audio Access) ---------------------------------------


class AudioError(Exception):
    """A call to the sound server failed (the server said no, or it did not answer)."""


class AudioUnavailable(AudioError):
    """There is no sound server to call (none is running, or it went away)."""


@dataclass(frozen=True, slots=True)
class Output:
    """One output (a sink) of the sound server."""

    name: str  # the sink's name: what ``set_output`` takes
    description: str
    kind: str  # SPEAKER, HEADPHONES, HDMI, BLUETOOTH or OTHER (Audio Module > Kind and Icon)


@dataclass(frozen=True, slots=True)
class AudioState:
    """What the Audio module shows. ``volume`` is the mean of the default output's channels in
    percent, as the server reports it (above 100 stays above 100)."""

    output: Output | None  # the default output; ``None`` when the server has no sink
    volume: int
    muted: bool
    has_mic: bool  # a default input exists
    mic_muted: bool
    outputs: tuple[Output, ...]  # every output, in the server's order


AudioCallback = Callable[[AudioState | None], None]


@dataclass(frozen=True, slots=True)
class MixerStream:
    """One playing application stream (Audio Mixer Module). ``media`` is the stream's own name
    (often a track or page title): private, shown only in the module's own popup."""

    id: int  # the server's index of the stream; only ids of the last state are ever sent back
    name: str  # the application's name ("Unnamed stream" when it has none)
    media: str
    icon: str  # the application's icon name, "" when it has none
    volume: int  # mean of the channels in percent
    muted: bool
    output: str  # the name of the output it plays on


@dataclass(frozen=True, slots=True)
class MixerInput:
    """One input device (a microphone; monitors are left out)."""

    id: int
    name: str
    volume: int
    muted: bool
    default: bool


@dataclass(frozen=True, slots=True)
class MixerState:
    streams: tuple[MixerStream, ...]  # in the order of the server's stream index
    inputs: tuple[MixerInput, ...]
    outputs: tuple[Output, ...]
    default_output: str  # the name of the default output, "" when none


MixerCallback = Callable[[MixerState | None], None]


class ModuleAudio(Protocol):
    """``ctx.audio``: the sound server, through the shell's own client of the PulseAudio native
    protocol. Nothing connects until it is first used. Everything runs on the ``dbus`` service
    thread's loop: a callback runs there (short, never blocking: it calls ``ctx.send``), and a
    setter returns a future at once from any thread. The shell cancels a module's subscription
    when the module stops."""

    @property
    def available(self) -> bool:
        """True while a sound server is connected (any thread)."""
        ...

    @property
    def state(self) -> AudioState | None:
        """The last state, or ``None`` while there is no server (any thread)."""
        ...

    def on_changed(self, callback: AudioCallback) -> Subscription:
        """``callback(state)`` on the service thread: once with the current state (``None`` while
        there is no server) as soon as it is known, then each time the state differs from the
        last one handed over. ``None`` means the server went away; it comes back as a state."""
        ...

    def set_volume(self, percent: float) -> concurrent.futures.Future[None]:
        """Set every channel of the default output so that their mean is ``percent`` (clamped to 0
        to 100); a balance between the channels is kept by scaling them."""
        ...

    def step(self, delta: float) -> concurrent.futures.Future[None]:
        """``set_volume`` of the volume plus ``delta``, clamped to 0 to 100. Steps that follow each
        other before the server's event arrives add up (the base is what the last call wrote)."""
        ...

    def set_muted(self, muted: bool) -> concurrent.futures.Future[None]: ...

    def toggle_mute(self) -> concurrent.futures.Future[None]: ...

    def toggle_mic(self) -> concurrent.futures.Future[None]:
        """Toggle the default input's mute."""
        ...

    def set_output(self, name: str) -> concurrent.futures.Future[None]:
        """Make the output ``name`` the default. Raises :class:`AudioError` in the future if the
        server has no such output."""
        ...

    def on_mixer_changed(self, callback: MixerCallback) -> Subscription:
        """``callback(state)`` on the service thread with the playing streams, the inputs and the
        outputs: once as soon as they are read, then when they differ from the last one handed
        over; ``None`` while there is no server. The server's stream events are followed only while
        a mixer subscription exists, and nothing of the streams is kept after the last one is
        canceled."""
        ...

    def set_stream_volume(self, stream: int, percent: float) -> concurrent.futures.Future[None]:
        """Scale every channel of a stream (an id of the last mixer state) to ``percent``, 0 to
        100. :class:`AudioError` in the future for an id that is not listed."""
        ...

    def set_stream_muted(self, stream: int, muted: bool) -> concurrent.futures.Future[None]: ...

    def move_stream(self, stream: int, output: str) -> concurrent.futures.Future[None]:
        """Move a stream to the output named ``output``; the default output does not change."""
        ...

    def set_input_volume(self, source: int, percent: float) -> concurrent.futures.Future[None]: ...

    def set_input_muted(self, source: int, muted: bool) -> concurrent.futures.Future[None]: ...

    def set_default_input(self, source: int) -> concurrent.futures.Future[None]: ...

    def close(self) -> None:
        """Cancel every subscription of the module."""
        ...


class AudioPort(Protocol):
    """What the module host needs of the sound service: one helper per module."""

    def for_module(self, module: str) -> ModuleAudio: ...


# -- icons from the desktop's theme and the tray host (Tray Module) --------------------------------


class ModuleIcons(Protocol):
    """``ctx.icons``: icon names and pixmaps become something a block's ``Icon:`` shows (Tray Module
    > Icons). A reference is an SVG document (text that starts with ``<``) or ``pixels:...``, the
    name of decoded pixels the shell holds for the engine; never a path. The calls read files
    (a theme's ``index.theme``, the icon, a png's bytes) and may build the index of a theme chain
    the first time (under 100 ms): call them from the ``dbus`` thread or a worker, never the loop
    thread. A lookup after that reads no folder; its result is cached by (name, size, theme path)
    and the file's modification time."""

    def theme_icon(self, name: str, size: int, theme_path: str | None = None) -> str | None:
        """``name`` as the freedesktop icon theme spec finds it: in ``theme_path`` (an item's
        ``IconThemePath``, when set), then in the user's theme, the themes it inherits and
        ``hicolor``, then in ``/usr/share/pixmaps``. A scalable SVG is preferred; otherwise the png
        whose size is nearest above ``size``. ``None`` when no theme has it. An absolute path to an
        image file is read as it is."""
        ...

    def pixmap_icon(
        self, pixmaps: Sequence[Sequence[Any]], size: int, source: str = ""
    ) -> str | None:
        """The pixmap of ``pixmaps`` (``(width, height, bytes)``: ARGB32, network byte order, the
        StatusNotifierItem way) nearest above ``size`` (else the largest), as RGBA. A pixmap whose
        length is not width times height times 4 is ignored, with one warning naming ``source``.
        ``None`` when none is usable."""
        ...

    def png_icon(self, data: bytes, source: str = "") -> str | None:
        """The pixels of png (or other image) ``data``, as a reference; ``None`` (with one warning
        naming ``source``) when it cannot be decoded."""
        ...

    def app_icon(self, app: str, size: int) -> str:
        """The icon of the application whose desktop file is ``app`` (``org.kde.dolphin``, with or
        without ``.desktop``; a window's class is tried as a last name): the desktop entry's
        ``Icon=`` through :meth:`theme_icon`, else ``app`` as an icon name, else the shipped
        ``mdi:application-outline``. Always a reference an ``Icon:`` shows. The entries come from
        the ``applications`` folders of ``XDG_DATA_HOME`` and ``XDG_DATA_DIRS``, read once and kept
        (the launcher uses the same index). Same threading as :meth:`theme_icon`."""
        ...

    def app_name(self, app: str) -> str:
        """The ``Name`` of the application whose desktop file is ``app`` (as :meth:`app_icon`
        takes it), in the user's language: what a person calls it, for an accessible name. ``app``
        itself when no desktop entry is found. Same index and same threading as
        :meth:`app_icon`."""
        ...

    def on_theme_changed(self, callback: Callable[[], None]) -> Subscription:
        """Call ``callback()`` when the desktop's icon theme changed (the Settings portal's
        ``icon-theme``): every reference made before it came from the old theme, so make the
        icons again. It runs on the thread that learned of the change: do no blocking work in it.
        The shell cancels the subscription when the module stops."""
        ...

    def close(self) -> None:
        """Cancel every subscription of the module."""
        ...


class IconsPort(Protocol):
    """What the module host needs of the icon service."""

    def for_module(self, module: str) -> ModuleIcons: ...


HostCallback = Callable[[bool], None]


class ModuleTray(Protocol):
    """``ctx.tray``: the shell as a StatusNotifier host. The shell owns the bus name
    ``org.kde.StatusNotifierHost-<pid>`` and registers it with the watcher
    (``RegisterStatusNotifierHost``), again whenever the watcher comes back or the bus does. A
    module cannot take any other name: the name is the service's own."""

    def on_host(self, callback: HostCallback) -> Subscription:
        """``callback(hosted)`` on the service thread: ``True`` once the shell is registered with
        a watcher, ``False`` while it is not (no watcher on the bus, or the host name could not be
        had). Called when the state is known and each time it changes. The first subscription
        starts the host; the last one canceled gives the name up."""
        ...

    def close(self) -> None:
        """Cancel every subscription of the module."""
        ...


class TrayPort(Protocol):
    """What the module host needs of the tray host service."""

    def for_module(self, module: str) -> ModuleTray: ...


# -- the window list from the shell's KWin script (Tasks Module) -----------------------------------


@dataclass(frozen=True, slots=True)
class WindowInfo:
    """One window of the script's list (Tasks Module > What the script sends)."""

    id: str  # the window's UUID, bare
    title: str
    app: str  # the desktop file name, else the resource class
    active: bool
    minimized: bool
    desktops: tuple[str, ...]  # ids of the virtual desktops the window is on; empty: all of them
    output: str  # the name of the output the window is on
    attention: bool  # the window wants attention


class ModuleWindows(Protocol):
    """``ctx.windows``: the open windows, from the shell's KWin script. The list is turned on while
    at least one module is subscribed (``on_changed``) and off when the last one cancels; with no
    subscriber the script sends no title, class or id. Loop thread only. Nothing connects until
    the first subscription."""

    @property
    def available(self) -> bool:
        """KWin's script is loaded and answering (false on another compositor, with the script
        off or refused, or silent)."""
        ...

    @property
    def ready(self) -> bool:
        """The first list has arrived since the list was turned on."""
        ...

    def list(self) -> tuple[WindowInfo, ...]:
        """The last list, in the order the windows were opened; empty until ``ready``."""
        ...

    def on_changed(self, callback: Callable[[], None]) -> Subscription:
        """``callback()`` on the loop thread when the list changed (read it with :meth:`list`) and
        when ``available`` changed. A burst of lists is one call. The first subscription turns
        the list on."""
        ...

    def activate(self, window_id: str) -> concurrent.futures.Future[bool]:
        """Activate the window (un-minimizing it): a one-shot KWin script, started at once. The
        future is whether KWin loaded the script; the list changes when KWin has acted."""
        ...

    def minimize(self, window_id: str) -> concurrent.futures.Future[bool]: ...

    def close_window(self, window_id: str) -> concurrent.futures.Future[bool]:
        """Ask the window to close (the application may ask the user first)."""
        ...

    def close_windows(self, window_ids: Sequence[str]) -> concurrent.futures.Future[bool]:
        """Ask every window of ``window_ids`` (UUIDs, at most 64) to close, in ONE one-shot KWin
        script. Never forced: a window that asks to save or refuses stays open, and nothing is
        tried again. The future is whether KWin loaded the script."""
        ...

    def close(self) -> None:
        """Cancel every subscription of the module."""
        ...


class WindowsPort(Protocol):
    """What the module host needs of the window service: one helper per module."""

    def for_module(self, module: str) -> ModuleWindows: ...


# -- the applications (Applications Module) --------------------------------------------------------


@dataclass(frozen=True, slots=True)
class AppInfo:
    """One application of the index, as a module sees it (Applications Module > The Application
    Index): the desktop entry's keys the launcher shows."""

    id: str  # the desktop file's id, ``org.kde.dolphin.desktop``
    name: str
    generic_name: str
    comment: str
    icon: str  # the entry's ``Icon=`` (a theme name or a path): ``ctx.icons.app_icon(id, size)``
    keywords: tuple[str, ...]
    terminal: bool
    path: str  # the ``.desktop`` file
    categories: tuple[str, ...] = ()  # the entry's ``Categories=`` (the Categories provider)


@dataclass(frozen=True, slots=True)
class ActionInfo:
    """One desktop action of an application (``[Desktop Action <action>]``), as the launcher lists
    it: ``name`` is the action's own (localized) name, ``app_name`` the application's."""

    app: str  # the desktop file's id
    app_name: str
    action: str
    name: str

    @property
    def id(self) -> str:
        return f"{self.app}#{self.action}"


@dataclass(frozen=True, slots=True)
class LaunchResult:
    """How a start ended: ``ok``, else ``error`` says why; ``name`` is the application's."""

    ok: bool
    error: str
    name: str


@dataclass(frozen=True, slots=True)
class ClipboardChange:
    """One change of a selection, as the engine reports it: the MIME types on offer (untrusted
    text, never used as a path or a command), whether it is the primary selection, whether this
    process made it, and the opaque event the data is read through. No data, no source."""

    mimes: tuple[str, ...]
    primary: bool = False
    own: bool = False
    event: object = None


class ClipboardPort(Protocol):
    """``ctx.clipboard`` (Clipboard History Module): the engine's clipboard, with no data until it
    is asked for. ``available`` is False when the desktop offers no data-control protocol (or the
    engine has no clipboard); ``reason`` says why. Callbacks run on the loop thread."""

    @property
    def available(self) -> bool: ...

    @property
    def reason(self) -> str: ...

    def on_change(self, callback: Callable[[ClipboardChange], None]) -> Subscription:
        """``callback(change)`` for each change of either selection (your own writes too)."""
        ...

    def read_text(self, change: ClipboardChange) -> str | None:
        """The plain text of ``change`` (UTF-8), or ``None`` when there is none or the selection
        has changed since. Blocks up to half a second: call it from a worker thread."""
        ...

    def write_text(self, text: str) -> bool:
        """Offer ``text`` as plain text (and no secret flag); False when it could not be."""
        ...

    def write_image(self, png: bytes) -> bool:
        """Offer ``png`` (a PNG file's bytes) as ``image/png`` and nothing else; False when it is
        not a PNG, is over 64 MiB, or could not be offered. May block up to two seconds: call it
        from a worker thread."""
        ...


class AppsPort(Protocol):
    """What the module host needs of the application service (``services.apps.AppService``)."""

    @property
    def ready(self) -> bool: ...

    @property
    def watching(self) -> bool: ...

    def start(self) -> None:
        """Build the list on a worker thread (the first use); safe to call again."""
        ...

    def search(self, query: str, limit: int = ...) -> list[AppInfo]: ...

    def search_actions(self, query: str, limit: int = ...) -> list[ActionInfo]: ...

    def get(self, entry_id: str) -> AppInfo | None: ...

    def clear_counts(self) -> None: ...

    def launch(
        self,
        entry_id: str,
        token: str | None = ...,
        on_done: Callable[[LaunchResult], None] | None = ...,
        action: str = ...,
    ) -> None: ...

    def run(self, argv: Sequence[str], cwd: str | None = ..., origin: str = ...) -> None: ...

    def on_changed(self, callback: Callable[[], None]) -> Subscription: ...

    def refresh(self) -> None: ...


class ModuleApps(Protocol):
    """``ctx.apps``: the installed applications. The list is built on a worker thread on the first
    use (``ready``); ``search`` reads it from memory and may run on the loop thread; ``launch`` asks
    the surface the module is on for an activation token, starts the application on a worker and
    calls ``on_done(result)`` on the loop thread. Loop thread only."""

    @property
    def ready(self) -> bool:
        """The list is built."""
        ...

    def search(self, query: str, limit: int = 8) -> list[AppInfo]:
        """The applications that match ``query``, best first, at most ``limit``: every word of the
        query (compared without case and accents) must match; a word ranks by the start of the
        name, the start of a word of the name, anywhere in the name, the start of a word of the
        generic name or a keyword, anywhere in the generic name, a keyword or the comment. Equal
        ranks: the most started first, then by name. An empty query lists the most started first,
        then the rest by name."""
        ...

    def search_actions(self, query: str, limit: int = 8) -> list[ActionInfo]:
        """The desktop actions that match ``query``, at most ``limit``: every word must match the
        application's name or the action's name, and at least one the action's name (so a query that
        names only an application lists none). Most started application first, then by name."""
        ...

    def get(self, app: str) -> AppInfo | None:
        """The application with this desktop id (with or without ``.desktop``), or ``None``."""
        ...

    def clear_counts(self) -> None:
        """Forget how often each application was started (the start counts the ranking uses; the
        launcher's ``clear_history``). The listeners of ``on_changed`` are told."""
        ...

    def launch(
        self,
        app: str,
        *,
        use: str | None = None,
        action: str = "",
        on_done: Callable[[LaunchResult], None] | None = None,
    ) -> None:
        """Start the application detached from the shell, or with ``action`` (an id of its
        ``Actions``) that action's command in the same way. ``use`` is the use whose surface asks
        for the activation token (default: ``ctx.caller``); with none, or when the surface cannot
        get one, it starts without a token."""
        ...

    def run(self, argv: Sequence[str]) -> None:
        """Start a command the user typed: ``argv`` as it is (no shell, no expansion), the program
        on the path or an executable file, from the user's home folder, detached and in its own
        scope like an application. Nothing is returned and no output is kept: a failure is one
        warning that names the program and never the arguments. There is no user-action gating
        here: a
        module that may call it may start any program as the user (a module process is not a
        sandbox, ``Security Model``)."""
        ...

    def on_changed(self, callback: Callable[[], None]) -> Subscription:
        """``callback()`` on the loop thread when the list was built or built again (an entry file
        came or went, or a start changed the order). The shell cancels it when the module stops."""
        ...

    def refresh(self) -> None:
        """Build the list again when the folders are not watched (a no-op while they are)."""
        ...

    def close(self) -> None:
        """Cancel every subscription of the module."""
        ...


class SurfacePort(Protocol):
    """What the module host needs of the surface manager for ``ctx.surface``."""

    def hide_use(self, use_key: str) -> bool: ...

    def show_use(self, use_key: str, hide_after: float | None = ...) -> bool: ...

    def watch_shown(self, callback: Callable[[tuple[str, ...]], None]) -> Subscription: ...

    def watch_hidden_uses(self, callback: Callable[[tuple[str, ...]], None]) -> Subscription: ...

    def focus_block(self, use_key: str, name: str, select_all: bool = ...) -> bool: ...

    def request_token(self, use_key: str, callback: Callable[[str | None], None]) -> None: ...

    def announce(self, use_keys: Sequence[str], text: str, politeness: str) -> bool: ...

    def emit_module_event(self, use_key: str, name: str, data: Mapping[str, Any]) -> bool: ...
