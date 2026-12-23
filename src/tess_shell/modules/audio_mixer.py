"""The Audio Mixer module (Audio Mixer Module): a popup with one volume row for each playing
application, the input devices, and a move of a stream to another output. It is built on
``ctx.audio``'s mixer layer (the sound server's native protocol; no D-Bus).

Privacy: a stream's ``media`` (often a track or page title) is shown only in this popup and only
with ``Show_Media`` (default off); it is never logged or announced. The module follows the
streams only while the popup is open or ``Show_Count`` is on; otherwise it holds no subscription
for them. The displayed values follow the server's events, never the module's own calls."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from tess_shell.modules.calls import caller_use, toggle_off

if TYPE_CHECKING:
    from tess_shell.modules.context import UseRecord
    from tess_shell.services.api import MixerState

POPUP = "Audio_Mixer_Popup"
MAX_STREAMS = 50
MAX_DEVICES = 20  # inputs and outputs listed
MAX_TEXT = 200  # the longest name or title shown
DRAG_EVERY = 0.05  # seconds between two sets of one slider: at most 20 a second
ANNOUNCE_EVERY = 1.0
DEFAULT_STEP = 5


def check_params(params: Any) -> None:
    step = params.get("Step", DEFAULT_STEP)
    if isinstance(step, bool) or not isinstance(step, (int, float)) or not 1 <= step <= 25:
        raise ValueError("Step is 1 to 25 percent")


class AudioMixerMixin:
    """State and actions; ``ctx`` is the module's context. One state for every use."""

    ctx: Any

    def __init__(self) -> None:
        self.mixer: MixerState | None = None
        self.mixer_sub: Any = None
        self.state_sub: Any = None
        self.default_volume = 0
        self.default_muted = False
        self.default_name = ""
        self.ready = False
        self.moving: int | None = None  # the stream whose output list is open
        self.error = ""
        self.stopped = False
        self.last_write: dict[str, float] = {}
        self.last_said = -1e9
        self.clock: Any = None

    # -- the lifecycle --

    def validate_use(self, use: UseRecord) -> None:
        check_params(use.params)

    def params(self) -> Any:
        use = next(iter(self.ctx.uses.values()), None)
        return use.params if use is not None else {}

    def now(self) -> float:
        import time

        return (self.clock or time.monotonic)()

    def start(self) -> None:
        self.stopped = False
        try:
            self.state_sub = self.ctx.audio.on_changed(
                lambda state: self.ctx.call_soon(lambda: self.audio_changed(state))
            )
        except Exception as exc:  # no sound client: the button stays hidden
            self.ctx.log.debug(f"audio mixer: no sound ({type(exc).__name__})")
        self.sync_subscription()
        self.publish()

    def reload(self) -> None:
        self.sync_subscription()
        self.publish()

    def use_added(self, use: UseRecord) -> None:
        self.publish()

    def stop(self) -> None:
        self.stopped = True
        self.drop_mixer()
        if self.state_sub is not None:
            self.state_sub.cancel()
            self.state_sub = None
        self.close_popup()

    # -- the subscriptions --

    def wanted(self) -> bool:
        return self.ctx.is_popup_open(POPUP) or bool(self.params().get("Show_Count", False))

    def sync_subscription(self) -> None:
        """Follow the streams only while the popup is open or the count is shown."""
        if self.stopped:
            return
        if self.wanted():
            if self.mixer_sub is None:
                try:
                    self.mixer_sub = self.ctx.audio.on_mixer_changed(
                        lambda state: self.ctx.call_soon(lambda: self.mixer_changed(state))
                    )
                except Exception as exc:  # no sound client
                    self.ctx.log.debug(f"audio mixer: no mixer ({type(exc).__name__})")
        else:
            self.drop_mixer()

    def drop_mixer(self) -> None:
        if self.mixer_sub is not None:
            self.mixer_sub.cancel()
            self.mixer_sub = None
        self.mixer = None  # nothing of the streams is kept

    def audio_changed(self, state: Any) -> None:
        if self.stopped:
            return
        self.ready = state is not None
        if state is None:
            self.moving = None
            self.close_popup()  # the server went away: the popup closes, the list is read again
            self.drop_mixer()
        else:
            self.default_volume, self.default_muted = state.volume, state.muted
            self.default_name = state.output.description if state.output else ""
        self.publish()

    def mixer_changed(self, state: Any) -> None:
        if self.stopped:
            return
        if self.mixer_sub is None or not self.wanted():
            self.drop_mixer()  # a late event after the subscription ended, or the popup was closed
            self.publish()
            return
        before = self.mixer
        self.mixer = state
        if state is not None:  # forget the throttle of streams that are gone
            alive = {f"s{s.id}" for s in state.streams} | {f"i{i.id}" for i in state.inputs}
            self.last_write = {k: v for k, v in self.last_write.items() if k in alive or k == "out"}
        self.error = ""
        if self.moving is not None and not any(s.id == self.moving for s in self.streams()):
            self.moving = None
        self.publish()
        self.announce_streams(before, state)

    def announce_streams(self, before: Any, now: Any) -> None:
        if before is None or now is None or not bool(self.params().get("Announce", False)):
            return
        t = self.now()
        if t - self.last_said < ANNOUNCE_EVERY:
            return
        old = {s.id for s in before.streams}
        new = {s.id for s in now.streams}
        if new - old:
            self.last_said = t
            self.ctx.announce("A stream started playing", politeness="polite")
        elif old - new:
            self.last_said = t
            self.ctx.announce("A stream stopped", politeness="polite")

    # -- what is shown --

    def streams(self) -> list[Any]:
        return list(self.mixer.streams)[:MAX_STREAMS] if self.mixer else []

    def popup_data(self) -> dict[str, Any]:
        params = self.params()
        show_media = bool(params.get("Show_Media", False))
        show_inputs = bool(params.get("Show_Inputs", True))
        mixer = self.mixer
        outputs = [
            {
                "name": o.name,
                "text": (o.description or o.name)[:MAX_TEXT],
            }
            for o in (list(mixer.outputs)[:MAX_DEVICES] if mixer else [])
        ]  # built once, marked per stream below
        rows = []
        for s in self.streams():
            rows.append(
                {
                    "id": s.id, "name": s.name[:MAX_TEXT],
                    "media": s.media[:MAX_TEXT] if show_media else "",
                    "has_media": bool(show_media and s.media), "volume": s.volume,
                    "text": f"{s.volume} %", "muted": s.muted,
                    "mute_icon": "mdi:volume-off" if s.muted else "mdi:volume-high",
                    "mute_label": f"{'Unmute' if s.muted else 'Mute'} {s.name}",
                    "slider_label": f"Volume of {s.name}",
                    "move_label": f"Move {s.name} to another output",
                    "moving": self.moving == s.id,
                    "outputs": [
                        {**o, "current": o["name"] == s.output,
                         "label": o["text"] + (", current" if o["name"] == s.output else "")}
                        for o in outputs
                    ],
                }
            )  # fmt: skip
        inputs = []
        if show_inputs and mixer:
            for i in list(mixer.inputs)[:MAX_DEVICES]:
                inputs.append(
                    {
                        "id": i.id, "name": i.name[:MAX_TEXT], "volume": i.volume,
                        "text": f"{i.volume} %",
                        "muted": i.muted, "default": i.default,
                        "mute_icon": "mdi:microphone-off" if i.muted else "mdi:microphone",
                        "mute_label": f"{'Unmute' if i.muted else 'Mute'} {i.name}",
                        "slider_label": f"Volume of {i.name}",
                        "radio_icon": "mdi:radiobox-marked" if i.default else "mdi:radiobox-blank",
                        "default_label": f"{i.name}, default input"
                        if i.default else f"Make {i.name} the default input",
                    }
                )  # fmt: skip
        more = max(0, len(mixer.streams) - MAX_STREAMS) if mixer else 0
        return {
            "header": self.default_name or "Output",
            "output_volume": self.default_volume,
            "output_text": f"{self.default_volume} %",
            "output_muted": self.default_muted,
            "output_icon": "mdi:volume-off" if self.default_muted else "mdi:volume-high",
            "streams": rows,
            "has_streams": bool(rows),
            "empty": "No application is playing sound",
            "inputs": inputs,
            "has_inputs": bool(inputs),
            "more": f"and {more} more" if more else "",
            "has_more": bool(more),
            "error": self.error,
            "has_error": bool(self.error),
            "step": int(params.get("Step", DEFAULT_STEP)),
        }

    def publish(self) -> None:
        count = len(self.mixer.streams) if self.mixer else 0
        show = bool(self.params().get("Show_Count", False))
        values: dict[str, Any] = {
            "ready": self.ready,
            "state": "OPEN" if self.ctx.is_popup_open(POPUP) else "CLOSED",
            "stream_count": count,
            "badge": str(count) if show and count else "",
            "error": self.error,
            "label": "Audio mixer",
            "tooltip": f"Audio mixer, {count} playing" if show else "Audio mixer",
        }
        for key, value in values.items():
            self.ctx.send(key, value)
        if self.ctx.is_popup_open(POPUP):
            self.ctx.update_popup(POPUP, self.popup_data())

    # -- the actions' work --

    def do_open(self, event: Any) -> None:
        use = caller_use(self.ctx, event)
        if use is None or not self.ready:
            return
        if self.ctx.is_popup_open(POPUP):
            toggle_off(self.ctx, event, use, POPUP)
            self.moving = None
            self.sync_subscription()
            return
        self.moving = None
        self.ctx.popup(POPUP, data=self.popup_data(), use=use)
        self.sync_subscription()  # the first read follows

    def do_close(self, event: Any) -> None:
        self.close_popup()
        self.sync_subscription()

    def close_popup(self) -> None:
        if self.ctx.is_popup_open(POPUP):
            use = next(iter(self.ctx.uses.values()), None)
            if use is not None:
                self.ctx.popup(POPUP, use=use)

    def allowed(self, key: str, final: bool) -> bool:
        """At most 20 sets a second per slider while dragging; the last value on release."""
        t = self.now()
        if final or t - self.last_write.get(key, -1e9) >= DRAG_EVERY:
            self.last_write[key] = t
            return True
        return False

    @staticmethod
    def percent_ok(percent: Any) -> bool:
        return (
            not isinstance(percent, bool)
            and isinstance(percent, (int, float))
            and math.isfinite(percent)
        )

    def do_set_stream_volume(self, event: Any, id: Any, percent: Any, final: bool = False) -> None:
        if not self.listed(id, "stream") or not self.percent_ok(percent):
            return
        if self.allowed(f"s{id}", bool(final)):
            self.run(self.ctx.audio.set_stream_volume(id, min(max(float(percent), 0), 100)))

    def do_toggle_stream_mute(self, event: Any, id: Any) -> None:
        stream = next((s for s in self.streams() if s.id == id), None)
        if stream is not None:
            self.run(self.ctx.audio.set_stream_muted(id, not stream.muted))

    def do_show_move(self, event: Any, id: Any) -> None:
        if self.listed(id, "stream"):
            self.moving = None if self.moving == id else id
            self.publish()

    def do_move_stream(self, event: Any, id: Any, output: Any) -> None:
        if not self.listed(id, "stream") or not isinstance(output, str):
            return
        if not self.mixer or output not in {o.name for o in self.mixer.outputs}:
            return
        self.moving = None
        self.run(self.ctx.audio.move_stream(id, output))
        self.publish()

    def do_set_input_volume(self, event: Any, id: Any, percent: Any, final: bool = False) -> None:
        if not self.listed(id, "input") or not self.percent_ok(percent):
            return
        if self.allowed(f"i{id}", bool(final)):
            self.run(self.ctx.audio.set_input_volume(id, min(max(float(percent), 0), 100)))

    def do_toggle_input_mute(self, event: Any, id: Any) -> None:
        item = next((i for i in (self.mixer.inputs if self.mixer else ()) if i.id == id), None)
        if item is not None:
            self.run(self.ctx.audio.set_input_muted(id, not item.muted))

    def do_set_default_input(self, event: Any, id: Any) -> None:
        if self.listed(id, "input"):
            self.run(self.ctx.audio.set_default_input(id))

    def do_set_output_volume(self, event: Any, percent: Any, final: bool = False) -> None:
        if self.percent_ok(percent) and self.allowed("out", bool(final)):
            self.run(self.ctx.audio.set_volume(min(max(float(percent), 0), 100)))

    def do_toggle_output_mute(self, event: Any) -> None:
        self.run(self.ctx.audio.toggle_mute())

    def listed(self, id: Any, kind: str) -> bool:
        """Is ``id`` one the last state lists? Nothing else is ever sent."""
        if isinstance(id, bool) or not isinstance(id, int) or not self.mixer:
            return False
        items = self.streams() if kind == "stream" else list(self.mixer.inputs)
        return any(x.id == id for x in items)

    def run(self, future: Any) -> None:
        """A setter's outcome: a failure shows an error and is said assertively; the row keeps the
        server's last value (the state only follows events)."""

        def done(f: Any) -> None:
            if f.cancelled():
                return
            exc = f.exception()
            if exc is not None:  # the kind of failure only: never a stream's name or title
                self.ctx.log.debug(f"audio mixer: a set failed ({type(exc).__name__})")
                self.ctx.call_soon(self.failed)

        future.add_done_callback(done)

    def failed(self) -> None:
        if self.stopped:
            return
        self.error = "Could not change the sound"
        self.ctx.announce(self.error, politeness="assertive")
        self.publish()
