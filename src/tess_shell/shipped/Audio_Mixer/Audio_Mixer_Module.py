"""The Audio Mixer button (Audio Mixer Module); the work is in ``modules.audio_mixer``."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tess_shell import Module, action
from tess_shell.modules.audio_mixer import AudioMixerMixin

if TYPE_CHECKING:
    from tess_shell.module import Event


class Audio_Mixer(AudioMixerMixin, Module):
    @action
    def open(self, event: Event) -> None:
        """Open the mixer popup (or close it when it is open)."""
        self.do_open(event)

    @action
    def toggle(self, event: Event) -> None:
        """Open the mixer popup, or close it when it is open."""
        self.do_open(event)

    @action
    def close(self, event: Event) -> None:
        """Close the popup."""
        self.do_close(event)

    @action
    def set_stream_volume(self, event: Event, id: int, percent: float, final: bool = False) -> None:
        """Set the volume of a listed stream, 0 to 100."""
        self.do_set_stream_volume(event, id, percent, final)

    @action
    def toggle_stream_mute(self, event: Event, id: int) -> None:
        """Mute or unmute a listed stream."""
        self.do_toggle_stream_mute(event, id)

    @action
    def show_move(self, event: Event, id: int) -> None:
        """Show or hide the list of outputs a stream can be moved to."""
        self.do_show_move(event, id)

    @action
    def move_stream(self, event: Event, id: int, output: str) -> None:
        """Move a listed stream to an output; the default output does not change."""
        self.do_move_stream(event, id, output)

    @action
    def set_input_volume(self, event: Event, id: int, percent: float, final: bool = False) -> None:
        """Set the volume of a listed input device, 0 to 100."""
        self.do_set_input_volume(event, id, percent, final)

    @action
    def toggle_input_mute(self, event: Event, id: int) -> None:
        """Mute or unmute a listed input device."""
        self.do_toggle_input_mute(event, id)

    @action
    def set_default_input(self, event: Event, id: int) -> None:
        """Make a listed input device the default input."""
        self.do_set_default_input(event, id)

    @action
    def set_output_volume(self, event: Event, percent: float, final: bool = False) -> None:
        """Set the volume of the default output (as the Audio module does)."""
        self.do_set_output_volume(event, percent, final)

    @action
    def toggle_output_mute(self, event: Event) -> None:
        """Mute or unmute the default output."""
        self.do_toggle_output_mute(event)
