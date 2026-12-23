# Examples

Every example in the guide is a real configuration folder, kept in the repository under `docs/guide/examples/<page>/<set>/`. A test runs each one through `tesserae-shell check`, so an example that stops being valid fails the build. This page lists them all, with the guide page that explains each.

Each set is a folder you can use as it is: copy it, then check it, and run it if you like.

```sh
cp -r docs/guide/examples/03-first-bar/clock /tmp/try
tesserae-shell check --config-dir /tmp/try
tesserae-shell run --config-dir /tmp/try
```

The files of a set are shown in full on the page that explains it. The paths below are relative to the repository's `docs/guide/examples/` folder. A set holds `settings.tdl` and `Shells/Main_Shell.tdl` unless the table lists other files.

## The starter

Explained in [Build your own shell](guide/build-your-own.md).

| Set | What it shows | Other files |
|---|---|---|
| `00-start/starter` | A complete shell to start from: the top bar with the meters, sound, network, battery, notes and the clock with its calendar, a bottom bar with a Run_Button and two homelab status fields, the volume and brightness displays and a drop-down terminal | |
| `00-start/step-01` | A bar with one line of text (no `settings.tdl`) | |
| `00-start/step-02` | The time (no `settings.tdl`) | |
| `00-start/step-03` | Settings and a stylesheet | |
| `00-start/step-04` | Desktops and windows | |
| `00-start/step-05` | Meters | |
| `00-start/step-06` | Sound, network and battery | |
| `00-start/step-07` | The launcher | |
| `00-start/step-08` | Notes and the calendar | |
| `00-start/step-09` | The volume and brightness displays | |
| `00-start/step-10` | A drop-down terminal | |

## The configuration folder and the first Bar

Explained in [The configuration folder](guide/configuration-folder.md) and [Your first Bar](guide/first-bar.md).

| Set | What it shows | Other files |
|---|---|---|
| `02-config-folder/my-config` | A folder with a module of your own, `Greeting`, used from the main shell | `Modules/Greeting/Greeting_Module.tdl`, `Greeting_Module.py` |
| `03-first-bar/minimal` | The smallest shell: one Bar with one line of text (no `settings.tdl`) | |
| `03-first-bar/clock` | One Bar along the top of every monitor with the time at its right end | |

## Tutorial

The five steps of the [tutorial](guide/tutorial.md); each builds on the last.

| Set | What it shows | Other files |
|---|---|---|
| `11-tutorial/step-1-bar` | One Bar with the time at its right end | |
| `11-tutorial/step-2-launcher` | A button in the Bar and a Panel named `Launcher` | |
| `11-tutorial/step-3-popup` | A Tray in the Bar and a Popup of your own | |
| `11-tutorial/step-4-style` | The clock in a chip, with a theme and a stylesheet of your own | `Themes/Mine_Theme.tdl`, `Stylesheets/Mine_Stylesheet.tdl` |
| `11-tutorial/step-5-module` | A module of your own, `Uptime`, beside the clock | `Modules/Uptime/Uptime_Module.tdl`, `Uptime_Module.py`, `Styles/Uptime_Style.tdl`, the theme and stylesheet |

## Writing a module

Explained in [Writing a module](guide/writing-a-module.md).

| Set | What it shows | Other files |
|---|---|---|
| `12-modules/tally` | A counter module: a click adds a step, a secondary click resets; the Python sends the count and the layout shows it | `Modules/Tally/Tally_Module.tdl`, `Tally_Module.py` |
| `12-modules/shortlist` | A row of names the user can put in another order: a drag or Alt and an arrow on an engine with Reorderable, Alt and an arrow on any other | `Modules/Shortlist/Shortlist_Module.tdl`, `Shortlist_Module.py` |

## Surfaces

Explained in [Surfaces](guide/surfaces.md).

| Set | What it shows | Other files |
|---|---|---|
| `04-surfaces/bars` | A Bar across the top that keeps its space free, and a short floating Bar at the bottom that lies above the windows' space by `Gap` | |
| `04-surfaces/monitors` | A slim Bar on the laptop screen picked by its connector, a taller one with the time on every other monitor (`Index: default`) | |
| `04-surfaces/panels` | A button in the Bar that shows and hides a Panel; `Volume_OSD`, an overlay that hides itself | |
| `04-surfaces/popups` | A Button that opens a Popup under itself, closed by its own button, a click outside or Escape | |
| `04-surfaces/run-command` | `Action: Run`: a button that starts a program at once, and one that asks first in a Popup | |
| `04-surfaces/desktop-widget` | A Panel on the bottom layer with a Clock that you can drag; the shell remembers its place | |
| `04-surfaces/terminal` | A drop-down terminal: a Panel at the top with a `Terminal` block, toggled by F12 and a button | |
| `04-surfaces/attached-panel` | A Panel placed against another surface with `Attach_To`: under the Bar, 8 pixels away, at its right end | |
| `04-surfaces/frame` | A Frame, a ring around the screen: a strip that holds a Clock, a thin line, and a Panel melded into the bottom edge as a dock that rests as a tab | |
| `04-surfaces/split` | A shell in several files: the dock is in its own file, brought in with `Import` on this Monitor | `Shells/Parts/Dock_Shell.tdl` |
| `04-surfaces/tooltips` | Three ways to a tooltip: the short form, an inline `Tooltip` block, and a Popup with `Tooltip: true` | |
| `04-surfaces/cut-tooltip` | `Tooltip_When_Cut`: a tooltip with the whole text that opens only while the text is cut short | |

## Modules

Explained in [Modules](guide/modules.md), one set for each module the shell ships. The set has the same name as the module's section; each uses the module with its parameters, in a Bar, a Panel or a Popup as the module needs.

| Set | The module |
|---|---|
| `05-modules/clock` | [Clock](guide/modules.md#clock): the local time with the date as its tooltip, and the time in Tokyo |
| `05-modules/label` | [Label](guide/modules.md#label) |
| `05-modules/icon` | [Icon](guide/modules.md#icon) |
| `05-modules/image` | [Image](guide/modules.md#image): a file beside the shell file (`Shells/logo.png`), and one with only a `Placeholder` color |
| `05-modules/badge` | [Badge](guide/modules.md#badge) |
| `05-modules/button` | [Button](guide/modules.md#button) |
| `05-modules/checkbox` | [Checkbox](guide/modules.md#checkbox) |
| `05-modules/toggle` | [Toggle](guide/modules.md#toggle) |
| `05-modules/slider` | [Slider](guide/modules.md#slider): the first sets the sound volume once, when you let go, through the Audio module's `set_volume` action |
| `05-modules/progressbar` | [ProgressBar](guide/modules.md#progressbar) |
| `05-modules/list` | [List](guide/modules.md#list): in a Panel, because a list is taller than a Bar |
| `05-modules/menu` | [Menu](guide/modules.md#menu): a Button in the Bar opens the Popup `File_Menu`, whose content is the Menu |
| `05-modules/textinput` | [TextInput](guide/modules.md#textinput): a Bar that holds a text field takes the keyboard when it is clicked |
| `05-modules/texteditor` | [TextEditor](guide/modules.md#texteditor): in a Panel that asks for the keyboard when clicked |
| `05-modules/textbox` | [TextBox](guide/modules.md#textbox) |
| `05-modules/marquee-text` | [Marquee_Text](guide/modules.md#marquee_text) |
| `05-modules/expander` | [Expander](guide/modules.md#expander): shows its children while `Expanded` is true, with a slide and a fade |
| `05-modules/battery` | [Battery](guide/modules.md#battery): hidden on a machine with no battery |
| `05-modules/workspaces` | [Workspaces](guide/modules.md#workspaces) |
| `05-modules/network` | [Network](guide/modules.md#network) |
| `05-modules/media` | [Media](guide/modules.md#media) |
| `05-modules/audio` | [Audio](guide/modules.md#audio): its secondary-click menu is the Popup `Audio_Outputs`, which the shell provides |
| `05-modules/audio-outputs` | [Audio_Outputs](guide/modules.md#audio_outputs): a Popup of the same name written on a Monitor replaces the shipped one whole |
| `05-modules/volume-osd` | [Volume_OSD](guide/modules.md#volume_osd): in a Panel that starts hidden, takes no pointer and no keyboard, on the overlay layer |
| `05-modules/brightness-osd` | [Brightness_OSD](guide/modules.md#brightness_osd): the screen brightness card, in the same kind of Panel as Volume_OSD | |
| `05-modules/mic-osd` | [Mic_OSD](guide/modules.md#mic_osd): "Microphone muted" or "Microphone on" when the default input's mute changes; needs no Audio module | |
| `05-modules/layout-osd` | [Layout_OSD](guide/modules.md#layout_osd): the new keyboard layout as a code, with `show_variant: false` | |
| `05-modules/lock-keys-osd` | [Lock_Keys_OSD](guide/modules.md#lock_keys_osd): Caps Lock and Num Lock cards from the keyboards' LEDs, with `interval: 300` (the default is 1000 ms; range 100 to 2000) | |
| `05-modules/media-osd` | [Media_OSD](guide/modules.md#media_osd): the player's state and track as a card, from the player's events (no polling), with `show_track: true`, `show_art: false` | |
| `05-modules/clock-calendar` | [Clock](guide/modules.md#clock) with `Calendar: true`: a press opens a month with week numbers | |
| `05-modules/meters` | [CPU, Memory and Disk](guide/modules.md#cpu): three resource meters in a Bar, text and bar, with thresholds | |
| `05-modules/monitor` | [Monitor](guide/modules.md#monitor): fields of a JSON status document of a server, with booleans, a string, an age and a share of memory | |
| `05-modules/run-button` | [Run_Button](guide/modules.md#run_button): a button that runs a command and shows done or failed, and one that asks first | |
| `05-modules/screenshot` | [Screenshot](guide/modules.md#screenshot): a button with a three second countdown | |
| `05-modules/weather` | [Weather](guide/modules.md#weather): the weather of one place, with the details and the next days in a popup | |
| `05-modules/wifi-list` | [Wifi_List](guide/modules.md#wifi_list): the switch, the networks in range and a join of saved ones; absent with no Wi-Fi device | |
| `05-modules/clipboard-history` | [Clipboard_History](guide/modules.md#clipboard_history): the recent copied text, text only; absent without clipboard access | |
| `05-modules/keep-awake` | [Keep_Awake](guide/modules.md#keep_awake): keep the screen and the machine awake, optionally for a time | |
| `05-modules/peripherals` | [Peripherals](guide/modules.md#peripherals): the battery of wireless devices, shown only while low |
| `05-modules/processes` | [Processes](guide/modules.md#processes): the busiest processes by memory or CPU, and ending one of yours after a question | |
| `05-modules/keyboard-layout` | [Keyboard_Layout](guide/modules.md#keyboard_layout): the active layout as a code, a switch and a list; hidden with one layout | |
| `05-modules/brightness` | [Brightness](guide/modules.md#brightness): the screen brightness with a wheel step and a slider popup; absent without PowerDevil | |
| `05-modules/audio-mixer` | [Audio_Mixer](guide/modules.md#audio_mixer): a volume row for each playing application, the inputs and the output; absent without a sound server | |
| `05-modules/bluetooth` | [Bluetooth](guide/modules.md#bluetooth): the adapter switch and the paired devices; absent with no adapter | |
| `05-modules/quick-settings` | [Quick_Settings](guide/modules.md#quick_settings): a status cluster and a panel of switches, profile and sliders | |
| `05-modules/stopwatch-timer` | [Stopwatch](guide/modules.md#stopwatch) and [Timer](guide/modules.md#timer): a stopwatch and two countdowns, one without a notification | |
| `05-modules/power-menu` | [Power_Menu](guide/modules.md#power_menu): a full power menu and a short one where Shut down asks first | |
| `05-modules/notification-mirror` | [Notification_Mirror](guide/modules.md#notification_mirror): a bell with the unread count and the list, and one that keeps no body text and leaves two applications out | |
| `05-modules/notes` | [Notes](guide/modules.md#notes): a Bar button that opens a note pad saved to a file by itself | |
| `05-modules/tray` | [Tray](guide/modules.md#tray) |
| `05-modules/tasks` | [Tasks](guide/modules.md#tasks) |

## Styling

Explained in [Styling and themes](guide/styling.md).

| Set | What it shows | Other files |
|---|---|---|
| `06-styling/dusk` | A theme of your own and a stylesheet that uses its tokens | `Themes/Dusk_Theme.tdl`, `Stylesheets/Mine_Stylesheet.tdl` |
| `06-styling/effects` | Shadows, and a change that is animated: a tile's fill eases when the pointer comes and goes (instant with reduced motion) | `Stylesheets/Tiles_Stylesheet.tdl` |
| `06-styling/icons` | Icons: a name from the shipped `mdi` set, a name from a set of your own, and a plain SVG file | `Icons/mine.json`, `Shells/dot.svg` |

## Settings

Explained in [`settings.tdl`](guide/settings.md).

| Set | What it shows |
|---|---|
| `07-settings/every-key` | A `settings.tdl` that writes every key, with the shell file it names |

## Keyboard

Explained in [Keyboard and shortcuts](guide/keyboard.md).

| Set | What it shows |
|---|---|
| `08-keyboard/focus` | Tab and Shift+Tab through the focusable blocks of a surface: `Tab_Index`, `Focusable` and `Enabled` |
| `08-keyboard/shortcuts` | The surfaces that global shortcuts name, and a surface that carries its own key |
| `08-keyboard/shortcut-mode` | Shortcut mode, which walks the surfaces with the keyboard |
| `08-keyboard/launcher` | The Launcher the shell provides, and the shortcut that opens it |
| `08-keyboard/custom-launcher` | A Panel written as `Launcher`, which replaces the shipped one whole |
| `08-keyboard/launcher-extras` | The Launcher with every provider on: pinned favorites, desktop actions, `=` calculator, `>` command, `:` emoji, and web search keywords |
| `08-keyboard/launcher-files-grid` | The Launcher as a grid (`layout: GRID`, `grid_columns: 4`) with `/` file names under `files_dirs` and `#` categories on |

## Keeping the list true

New sets are added with the page that explains them, and `tests/test_guide_examples.py` checks that every set passes `tesserae-shell check`. The pages that explain a set show it between `<!-- BEGIN generated: example-set:<page>/<set> -->` markers, written by `tests/guide_tables.py` ([Contributing](contributing.md#the-documentation)).
