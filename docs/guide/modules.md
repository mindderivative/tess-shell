# Modules

A **module** is a ready-made piece of a Bar, Panel or Popup: a clock, a battery indicator, a button, a launcher. The shell ships the ones on this page. You use one by writing its name as a block, with its parameters as keys:

```tdl
Clock { format: "%H:%M", timezone: "Europe/Berlin" }
```

Each section below says what the module shows, lists its parameters (generated from the shell's schema, with their defaults), and gives a configuration folder that you can copy.

<!-- BEGIN generated: module-index -->
| Module | What it is |
|---|---|
| [Applications](#applications) | The launcher: |
| [Audio](#audio) | The default sound output: |
| [Audio_Mixer](#audio_mixer) | A button that opens a mixer: |
| [Audio_Mixer_Panel](#audio_mixer_panel) | The content of the Audio_Mixer Popup: |
| [Audio_Outputs](#audio_outputs) | The content of the Audio module's outputs Popup: |
| [Badge](#badge) | A pill with a count, or a dot, in the error color |
| [Battery](#battery) | The battery's charge as an icon and a number, with a tooltip; |
| [Bluetooth](#bluetooth) | A button for Bluetooth (BlueZ): |
| [Bluetooth_List](#bluetooth_list) | The content of the Bluetooth Popup: |
| [Brightness](#brightness) | A button for the screen brightness: |
| [Brightness_OSD](#brightness_osd) | The screen brightness on-screen display: |
| [Brightness_Panel](#brightness_panel) | The content of the Brightness Popup: |
| [Button](#button) | A pressable control with an optional icon and text |
| [CPU](#cpu) | The processor load as a meter: |
| [Calendar](#calendar) | The month of the Clock's calendar: |
| [Checkbox](#checkbox) | A box that is checked or not, with an optional text beside it |
| [Clipboard_History](#clipboard_history) | The recent plain text you copied, in a popup to copy back, pin, delete or clear |
| [Clipboard_History_List](#clipboard_history_list) | The content of the Clipboard_History Popup: |
| [Clock](#clock) | The time, with a tooltip that shows the date and, with Calendar: |
| [Disk](#disk) | The used share of the file system of a folder as a meter, sampled on a thread of its own; |
| [Expander](#expander) | A block that shows or hides its content with an animation |
| [GPU](#gpu) | How busy the graphics card is as a meter (AMD: |
| [Icon](#icon) | An icon from an icon set or a file, sized by one number |
| [Image](#image) | A picture from a file, with a placeholder while it loads |
| [Keep_Awake](#keep_awake) | A button that keeps the screen from blanking or locking and the machine from sleeping while it is on, optionally for a set time |
| [Keyboard_Layout](#keyboard_layout) | A button that shows the active keyboard layout as a short code and switches to the next one, or opens a list to choose one (KWin's keyboard layouts) |
| [Keyboard_Layout_List](#keyboard_layout_list) | The content of the Keyboard_Layout Popup: |
| [Label](#label) | A line of text in the theme's body type |
| [Layout_OSD](#layout_osd) | The keyboard layout on-screen display: |
| [List](#list) | A list of entries of which one, or a set, can be chosen |
| [Lock_Keys_OSD](#lock_keys_osd) | The Caps Lock and Num Lock on-screen display: |
| [Marquee_Text](#marquee_text) | A line of text that scrolls when it is wider than its box |
| [Media](#media) | What a media player plays, with previous, play or pause and next buttons |
| [Media_OSD](#media_osd) | The media player on-screen display: |
| [Memory](#memory) | The memory in use as a meter (what the kernel says is not available), sampled on a thread of its own; |
| [Menu](#menu) | The content of a Popup: |
| [MenuItem](#menuitem) | A row of a menu: |
| [Meter_Face](#meter_face) | The look of the resource meters; |
| [Mic_OSD](#mic_osd) | The microphone on-screen display: |
| [Monitor](#monitor) | One field of a JSON source: |
| [Network](#network) | How the machine is connected, as NetworkManager reports it |
| [Network_Speed](#network_speed) | The network speed as a meter: |
| [Notes](#notes) | A quick note: |
| [Notes_Editor](#notes_editor) | The content of the Notes Popup: |
| [Notification_Mirror](#notification_mirror) | A button with the unread count that opens a list of the desktop's notifications, read only (no Do Not Disturb: |
| [Notification_Mirror_List](#notification_mirror_list) | The content of the Notification_Mirror Popup: |
| [Peripherals](#peripherals) | The battery of wireless devices UPower knows (mouse, keyboard, headset, gamepad): |
| [Peripherals_List](#peripherals_list) | The content of the Peripherals Popup: |
| [Power_Menu](#power_menu) | A button that opens a menu of session and power actions (lock, log out, suspend, hibernate, restart, shut down) that the machine can do, asking first for the ones that end the session or the machine |
| [Power_Menu_List](#power_menu_list) | The content of the Power_Menu Popup: |
| [Processes](#processes) | A button that opens a popup of the busiest processes by CPU or memory, read from /proc, with an End button that asks first and then sends one SIGTERM to that PID |
| [Processes_List](#processes_list) | The content of the Processes Popup: |
| [ProgressBar](#progressbar) | A bar that shows a value between a minimum and a maximum |
| [Quick_Settings](#quick_settings) | One button for the state of the system (network, sound, battery) that opens a panel of switches (Wi-Fi, Bluetooth, Airplane mode, Night Light), a power profile choice and volume and brightness sliders |
| [Quick_Settings_List](#quick_settings_list) | The content of the Quick_Settings Popup: |
| [Run_Button](#run_button) | A button that runs a command written in the file (one string, run with no shell) and shows how it went: |
| [Screenshot](#screenshot) | A button that takes a screenshot through the desktop's screenshot portal, with an optional countdown, and saves it to a folder; |
| [Slider](#slider) | A control that sets a value between a minimum and a maximum by dragging |
| [Stopwatch](#stopwatch) | A stopwatch: |
| [Task_Item](#task_item) | One button of the Tasks row: |
| [Tasks](#tasks) | The open windows as a row of buttons, from the shell's KWin script; |
| [Tasks_Menu](#tasks_menu) | The content of the Tasks Popup: |
| [Temperature](#temperature) | One temperature as a meter: |
| [TextBox](#textbox) | Several lines of text that can wrap, be cut and be selected |
| [TextEditor](#texteditor) | A multi-line text field |
| [TextInput](#textinput) | A single-line text field |
| [Timer](#timer) | A countdown timer: |
| [Toggle](#toggle) | A switch that is on or off |
| [Tray](#tray) | The system tray: |
| [Tray_Item](#tray_item) | One icon of the Tray, with a tooltip |
| [Tray_Menu](#tray_menu) | The content of the Popups that draw a tray item's menu, one level of it |
| [Volume_OSD](#volume_osd) | The volume on-screen display: |
| [Weather](#weather) | The weather of one place from Open-Meteo: |
| [Weather_List](#weather_list) | The content of the Weather Popup: |
| [Wifi_List](#wifi_list) | A button for Wi-Fi (NetworkManager): |
| [Wifi_List_Panel](#wifi_list_panel) | The content of the Wifi_List Popup: |
| [Workspace_Item](#workspace_item) | One button of the Workspaces row: |
| [Workspaces](#workspaces) | The virtual desktops as buttons: |

<!-- END generated: module-index -->

## Using a module

* **Parameters** are written as keys. The names are case-sensitive, and the display modules use two styles: lower case (`show_percent`) for the ones that read a service, and capitalised (`Text`, `Value`) for the widgets. An unknown parameter is an error, with a hint naming the nearest ones. A parameter with no default must be given.
* **Common keys.** Every module use also takes the keys listed below the list: they size, place and describe it.
* **Events.** A module use may handle the events listed in its section, written inside it: `On_Click { Action: Toggle, Target: Notes }`, `On_Changed { Action: Call, Target: "Module.action", name: value }`. See [Surfaces](surfaces.md#showing-hiding-and-toggling) for the actions. In a handler's arguments a `<| event.value |>` slot is replaced by the value when the event fires.
* **Modules that depend on a service hide themselves** when the service is not there: Battery without a battery or UPower, Workspaces without KWin, Network without NetworkManager, Media without a player, Audio without a sound server, Tray without a StatusNotifier watcher or items, Tasks without KWin's script or windows. A hidden module takes no space in the Bar, not even the `Spacing` beside it, and shows no placeholder. It returns when the service does.
* **Look.** The modules are styled by the `Default` stylesheet (name it in `settings.tdl`, as the examples do) and the theme's tokens, so they follow light and dark. A stylesheet rule addresses a module by name (`Button`), a part of it (`Slider::handle`) and a state (`Button:hovered`); see [Styling and themes](styling.md). A module of your own with the same name in your `Modules/` folder replaces the shipped one.
* **Accessibility.** The modules name themselves and carry their state for assistive technology (a Toggle says whether it is checked, a Slider its value). `Media`, `Audio` and `Tasks` can also make polite spoken announcements with `announce: true`; `Network`, `Battery` and `Applications` announce without a parameter.
* **Added after 0.1.1** (not in the package on PyPI at 0.1.1; Volume_OSD needs 0.2.0): the [Tasks](#tasks), [Applications](#applications) and [Volume_OSD](#volume_osd) modules, the `announce` parameters, `Value_Text` of the Slider and the `Label` of TextInput and TextEditor ([Install and start](install.md#what-needs-a-recent-release)).

The common keys of every module use are:

<!-- BEGIN generated: module-common-keys -->
`Density`, `Key`, `Visible`, `Enabled`, `Width`, `Height`, `Min_Width`, `Min_Height`, `Max_Width`, `Max_Height`, `Aspect_Ratio`, `Margin`, `Flex_Grow`, `Flex_Shrink`, `Align_Self`, `Z_Index`, `Label`, `Tooltip_When_Disabled`, `Tooltip_When_Cut`, `A11y_Hidden`, `Opacity`, `Position`, `Left`, `Top`, `Right`, `Bottom`, `Translate_X`, `Translate_Y`, `Scale`, `Rotation`, `Clip_Children`, `Role`, `Description`, `Live`, `Focusable`, `Tab_Index`, `Reorder_Row`, `Reorder_Exempt`, `Reorder_Handle`, `Class`

<!-- END generated: module-common-keys -->

`Width`, `Height`, `Margin`, `Flex_Grow`, `Position` and the like size and place the module among its siblings (a `Label { Width: 120 }` is 120 pixels wide). `Label` here is the accessible name that assistive technology reads; it is not the `Label` module. `Key` names a list entry. `Tooltip: "text"` also works on a module use.

## Clock

The time, with a tooltip that shows the date. With no `format` the shell uses `%H:%M`, or `%I:%M %p` when `hour_cycle` is `12`; `desktop` (the default) follows the locale: 12 hours when the time format of the Clock's locale counts to 12 (`en_US` does, `de_DE` and `en_GB` do not), else 24. The locale is the `locale` param, or, when that is empty, the one the environment names (`LC_ALL`, then `LC_TIME`, then `LANG`); with none set, `C` or one the system lacks, it is 24 hours. The shell reads no 12/24-hour switch of System Settings (the Settings portal values it follows are appearance ones: color scheme, accent, fonts, icon theme, animations). A `locale` the system lacks is warned about once and ignored (see `locale -a` for the ones you have). A format with seconds (`%S`) makes it update every second, otherwise once a minute.

**A calendar.** With `Calendar: true` a press (or Enter) on the clock opens the Popup `Clock_Calendar`, which the shell provides: the month as six weeks of seven days, a previous and a next month button, and the weekday names from the first day of the week (`Week_Start`: `AUTO` follows the locale, or `MONDAY`, `SUNDAY`, `SATURDAY`; `Show_Week_Numbers` adds a column of ISO week numbers). It opens on today. Today has a ring and the word *today* in its name, the day the keys are on is a filled circle and *selected*; days of the neighboring months are dimmed and still days. The keys: the arrows move a day or a week, Home and End the ends of the week, Page Up and Page Down a month (with Shift a year), Enter or Space picks the day and closes the Popup, Escape closes it. The calendar shows dates and picks none for anything yet: it is a quick look. Not built: events, a year list and a typed date.

**The picked day.** Picking a day (Enter, Space or a press on it) raises the event `Day_Picked` with `event.data.date`, the day as plain text `YYYY-MM-DD`, so a handler on the call can use it: `On_Day_Picked { Action: Run, Command: "..." }` or a module action of your own. Moving the keys, changing the month and Escape raise nothing. The calendar keeps and logs no date.

<!-- BEGIN generated: module:Clock -->
The time, with a tooltip that shows the date and, with Calendar: true, a month calendar that a press opens.

| Param | Type | Default | What it does |
|---|---|---|---|
| `format` | string | `""` | A strftime pattern; empty is chosen by hour_cycle. |
| `locale` | string | `""` | A locale name such as de_DE for month and day names; empty is the process's own. The system must have it; a missing one is warned about and ignored. |
| `hour_cycle` | string | `"desktop"` | desktop, 12 or 24. desktop is 12 hours when the time format of the locale (the locale param, else LC_ALL, LC_TIME or LANG) counts to 12, as en_US does, and 24 otherwise or when no locale is set. |
| `timezone` | string | `""` | An IANA zone such as Europe/Berlin; empty is the local zone. |
| `tooltip_format` | string | `"%A, %d %B %Y"` | A strftime pattern for the text of the tooltip the pointer opens on the clock. |
| `Calendar` | boolean | `false` | A press on the clock opens a calendar of the month (the Popup Clock_Calendar). |
| `Week_Start` | string | `"AUTO"` | The first day of the calendar's week: AUTO (by the locale), MONDAY, SUNDAY or SATURDAY. |
| `Show_Week_Numbers` | boolean | `false` | A column with the number of each week in the calendar. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`, `On_Day_Picked`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Clock.cal_key(key, shift?)` | A key in the Popup: the grid keys move the day, Enter or Space picks it, Escape closes. |
| `Clock.cal_month(step)` | The previous or next month button: the month moves, the day the keys are on with it. |
| `Clock.cal_pick(day)` | A day pressed: it is the day the keys are on, and the Popup closes. |
| `Clock.show_calendar()` | A press on the clock: the Popup opens on today (or closes when it is open). |

<!-- END generated: module:Clock -->

<!-- BEGIN generated: example-set:05-modules/clock -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# The Clock twice: the local time with the date as its tooltip, and the time in Tokyo.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 16
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Clock { format: "%a %d %b  %H:%M", tooltip_format: "%A, %d %B %Y" }
                            Clock { timezone: "Asia/Tokyo", format: "Tokyo %H:%M" }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/clock -->

## Label

One line of text in the theme's body type, not editable. A text wider than the Label is cut; give it a `Width` to make it narrower than its text. The text is its accessible name. `Label:disabled` styles it while `Enabled: false`.

<!-- BEGIN generated: module:Label -->
A line of text in the theme's body type.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Text` | string | `""` | The words. |

Events a use may handle: .

<!-- END generated: module:Label -->

<!-- BEGIN generated: example-set:05-modules/label -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 16
                        Padding: [12, 0, 12, 0]
                        Children {
                            Label { Text: "Hello from a Label" }
                            Label { Text: "A long text that is cut at the width of the Label", Width: 120 }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/label -->

## Icon

An icon, sized by one number. `Icon` is a name (`mdi:home`, from the shell's `mdi` set, then the desktop's icon theme, then your `Icons/` folder) or a file written relative to the file that names it: an `.svg` (it takes the text color) or a `.png`, `.jpg`, `.gif` or `.webp` (drawn as it is). A name that no set has shows the broken-image icon, with one warning in the log. An icon is decoration and hidden from assistive technology unless the use has a `Label`. See [Styling and themes](styling.md#icons).

<!-- BEGIN generated: module:Icon -->
An icon from an icon set or a file, sized by one number.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Icon` | icon | `""` | An icon name such as mdi:account, or a file path relative to the file. |
| `Size` | number | `0` | The width and the height, in pixels. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Icon -->

<!-- BEGIN generated: example-set:05-modules/icon -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 16
                        Padding: [12, 0, 12, 0]
                        Children {
                            Icon { Icon: "mdi:home", Size: 20 }
                            Icon { Icon: "mdi:wifi", Size: 20, Label: "Wi-Fi" }
                            Icon { Icon: "mdi:battery-charging-80", Size: 24, Label: "Battery charging" }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/icon -->

## Image

A picture from a `.png`, `.jpg`, `.gif` or `.webp` file (the first frame of a gif). The shell decodes it and caches it by path and modification time. A file larger than 4096 by 4096 pixels, or one that cannot be read, shows an error picture and logs one warning. The box is 96 by 96 pixels unless the use writes a `Width` or `Height`. `Fit` is `CONTAIN` (all of it, inside the box), `COVER` (the box is full, the picture cropped), `FILL` (stretched) or `NONE` (its own size). `Placeholder` shows while there is no `Source`: a color such as `"#334455"` or an icon name.

<!-- BEGIN generated: module:Image -->
A picture from a file, with a placeholder while it loads.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Source` | path | `""` | The file to show, relative to the file that names it. |
| `Fit` | string | `"CONTAIN"` | How the picture fits its box: CONTAIN, COVER, FILL or NONE. |
| `Placeholder` | icon | `""` | A color or an icon shown while the picture loads or fails. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Image -->

<!-- BEGIN generated: example-set:05-modules/image -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# logo.png sits beside this file; the second Image has no Source and shows its Placeholder color.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 16
                        Padding: [12, 0, 12, 0]
                        Children {
                            Image { Source: "logo.png", Width: 32, Height: 32 }
                            Image { Placeholder: "#334455", Width: 32, Height: 32 }
                        }
                    }
                }
            }
        }
    }
}
```

The folder also holds `Shells/logo.png`, which are not shown.

<!-- END generated: example-set:05-modules/image -->

## Badge

A count, or a dot, in the error color, to sit on the corner of something else. `Count` shows nothing when it is 0 (unless `Show_Zero`), and a count above `Max` reads `99+`. Place it with the common keys: `Position: ABSOLUTE, Right: 0, Top: 0` inside a box. A Badge is decoration, hidden from assistive technology: put the information in the name of the thing it sits on (`Label: "Mail, 3 unread"`). Parts: `Badge::dot`.

<!-- BEGIN generated: module:Badge -->
A pill with a count, or a dot, in the error color.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Count` | number | `0` | The number shown; 0 shows nothing unless Show_Zero is true. |
| `Show_Zero` | boolean | `false` | Shows the badge for a count of 0. |
| `Max` | number | `99` | The largest number shown; above it the badge reads that number and a plus. |
| `Dot` | boolean | `false` | Shows a dot with no number. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Badge -->

<!-- BEGIN generated: example-set:05-modules/badge -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 16
                        Padding: [12, 0, 12, 0]
                        Children {
                            Box {
                                Width: 28
                                Height: 24
                                Children {
                                    Icon { Icon: "mdi:email-outline", Size: 24, Label: "Mail, 3 unread" }
                                    Badge { Count: 3, Position: ABSOLUTE, Right: 0, Top: 0 }
                                }
                            }
                            Box {
                                Width: 28
                                Height: 24
                                Children {
                                    Icon { Icon: "mdi:bell-outline", Size: 24, Label: "Notifications" }
                                    Badge { Dot: true, Position: ABSOLUTE, Right: 2, Top: 0 }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/badge -->

## Button

A pressable control with an optional icon and text. A press that starts on the button and ends outside it is not a click. Enter and Space press a focused button. `Enabled: false` dims it and makes it ignore the pointer. An icon-only button needs a `Label`, its accessible name: the shell warns at load when it has none. A button that controls an [Expander](#expander) says so with `Expandable: true, Expanded: ...`. Parts: `Button::icon`, `Button::label`; states `:hovered`, `:pressed`, `:disabled`, `:focused`.

<!-- BEGIN generated: module:Button -->
A pressable control with an optional icon and text.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Text` | string | `""` | The words on the button. |
| `Icon` | icon | `""` | An icon name such as mdi:home, or a file path, shown beside the text. |
| `Icon_Position` | string | `"START"` | Where the icon sits: START (before the text) or END (after it). |
| `Label` | string | `""` | The name assistive technology reads aloud; the text when it is empty. |
| `Expandable` | boolean | `false` | True when the button controls an Expander: it then carries the accessibility state expanded, with the value of Expanded. |
| `Expanded` | boolean | `false` | Whether the Expander the button controls is open; read only when Expandable is true. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Button -->

<!-- BEGIN generated: example-set:05-modules/button -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 16
                        Padding: [12, 0, 12, 0]
                        Children {
                            Button { Text: "Open", Icon: "mdi:folder-open-outline" }
                            Button { Icon: "mdi:cog", Label: "Settings" }
                            Button { Text: "Disabled", Enabled: false }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/button -->

## Checkbox

A box with a check mark and, if `Text` is written, a label beside it; a click on the label flips it too. A click flips it and raises `On_Changed` once, with `event.old`, `event.new` and `event.value` (true or false). Setting `Checked` from outside raises nothing. There is no mixed state. Space flips a focused checkbox; Enter does nothing. Parts: `Checkbox::box`, `Checkbox::mark`, `Checkbox::label`; states `:checked`, `:hovered`, `:pressed`, `:disabled`.

<!-- BEGIN generated: module:Checkbox -->
A box that is checked or not, with an optional text beside it.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Checked` | boolean | `false` | Whether the box is checked; set from outside. |
| `Text` | string | `""` | A label beside the box; a click on it flips the checkbox too. |
| `Label` | string | `""` | The name assistive technology reads aloud; the text when it is empty. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Changed`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Checkbox -->

<!-- BEGIN generated: example-set:05-modules/checkbox -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 16
                        Padding: [12, 0, 12, 0]
                        Children {
                            Checkbox { Text: "Remember me" }
                            Checkbox { Text: "Already checked", Checked: true }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/checkbox -->

## Toggle

A switch that is on or off, with a thumb that slides. It works like a Checkbox: a click or Space flips it and raises `On_Changed` once. Give it a `Label` to name it. Parts: `Toggle::track`, `Toggle::thumb`; states `:checked`, `:hovered`, `:pressed`, `:disabled`. It is 40 by 22 pixels.

<!-- BEGIN generated: module:Toggle -->
A switch that is on or off.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Checked` | boolean | `false` | Whether the switch is on; set from outside. |
| `Label` | string | `""` | The name assistive technology reads aloud for the switch. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Changed`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Toggle -->

<!-- BEGIN generated: example-set:05-modules/toggle -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 16
                        Padding: [12, 0, 12, 0]
                        Children {
                            Toggle { Label: "Do not disturb" }
                            Toggle { Label: "Night light", Checked: true }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/toggle -->

## Slider

A value between `Min` and `Max`, set by dragging. A press on the track jumps the handle there and a drag moves it in steps of `Step`, also when the pointer leaves the slider sideways. `On_Changed` fires for each new value the user makes; `On_Released` fires once when the press ends, with the final value in `event.value`: use it for something that must happen once, such as a seek. A value the module sets from outside raises neither. It is 160 by 20 pixels (20 by 160 when `Orientation: VERTICAL`, with `Max` at the top) unless you write a `Width` or `Height`. Keys: Left and Down take a step off, Right and Up put one on, Page Up and Page Down ten steps, Home and End go to `Min` and `Max`. Give it a `Label`, and a `Value_Text` to have the value said in words. Parts: `Slider::track`, `Slider::fill`, `Slider::handle`.

<!-- BEGIN generated: module:Slider -->
A control that sets a value between a minimum and a maximum by dragging.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Value` | number | `0` | The value, set from outside. |
| `Min` | number | `0` | The least value. |
| `Max` | number | `100` | The greatest value. |
| `Step` | number | `1` | The increment; a drag snaps to it. |
| `Orientation` | string | `"HORIZONTAL"` | The direction: HORIZONTAL or VERTICAL. |
| `Label` | string | `""` | The name assistive technology reads aloud for the slider. |
| `Value_Text` | string | `""` | The value in words for assistive technology ('45 percent'); without one it reads the number. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Changed`, `On_Released`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Slider -->

<!-- BEGIN generated: example-set:05-modules/slider -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# The first Slider sets the sound volume, once, when you let go of it: On_Released calls the Audio module's set_volume action.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 16
                        Padding: [12, 0, 12, 0]
                        Children {
                            Slider {
                                Label: "Volume"
                                Value: 30
                                Width: 140
                                On_Released { Action: Call, Target: "Audio.set_volume", percent: <| event.value |> }
                            }
                            Audio { show_percent: true }
                            Slider { Label: "Steps of ten", Value: 50, Step: 10, Min: 0, Max: 100, Value_Text: "50 percent" }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/slider -->

## ProgressBar

A read-only bar whose fill is as wide as the value is far from `Min` to `Max`. A change of `Value` eases the fill (instantly with reduced motion). It is 160 by 8 pixels unless you write a `Width` or `Height`. Give it a `Label`. Parts: `ProgressBar::track`, `ProgressBar::fill`.

<!-- BEGIN generated: module:ProgressBar -->
A bar that shows a value between a minimum and a maximum.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Value` | number | `0` | The progress, between Min and Max. |
| `Min` | number | `0` | The value at which the bar is empty. |
| `Max` | number | `100` | The value at which the bar is full. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:ProgressBar -->

<!-- BEGIN generated: example-set:05-modules/progressbar -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 16
                        Padding: [12, 0, 12, 0]
                        Children {
                            ProgressBar { Value: 65, Label: "Download" }
                            ProgressBar { Value: 12, Min: 0, Max: 20, Width: 80, Label: "Disk quota" }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/progressbar -->

## List

A scrolling list of entries, one of which can be chosen. The entries are the use's children; each has a `Key`, and a `For` over your own data makes them from a module. The wheel scrolls it; it is 240 by 200 pixels unless you write a size. A click chooses an entry (`Selection: SINGLE`) and raises `On_Changed` with the old and new keys; with `Selection: NONE` it chooses nothing, and with `Selection: MULTIPLE` it chooses a set as the Selection pattern says: Shift+click a range, Ctrl+click a toggle, Shift+Up and Down extend, Ctrl+Space toggles, Ctrl+A chooses all, a disabled entry is skipped, and a screen reader hears "N selected" once. A List you can choose from (`SINGLE`, `MULTIPLE`) is a `listbox` of `option` entries to assistive technology (`multiselectable` for MULTIPLE); with `Selection: NONE` it is a `list`. `Selected` and the event's `old`, `new` and `value` are then the keys of the chosen entries joined by a comma (a key has no comma). `Selected` marks an entry from outside and raises nothing. The chosen entry takes the style state `:selected`: give the entries a class and style `.list_item:selected`, as the `Default` stylesheet does for the class `list_item`. Keys: one Tab stop, then Up and Down move the choice, Page Up and Page Down by a page, Home and End to the ends, and letters typed jump to the next entry starting with them.

<!-- BEGIN generated: module:List -->
A list of entries of which one, or a set, can be chosen.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Selected` | string | `""` | The Key of the chosen entry, set from outside; empty is none. With MULTIPLE, the Keys of the chosen entries joined by a comma (a Key has no comma). |
| `Selection` | string | `"SINGLE"` | SINGLE lets one entry be chosen; MULTIPLE lets a set be chosen; NONE does not. |
| `Label` | string | `""` | The name assistive technology reads aloud for the list. |
| `Empty` | string | `""` | The text the list shows when it has no entries and Count is 0. |
| `Count` | number | `-1` | How many entries the caller puts in the list; -1, the default, is unknown, so no empty text shows. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Changed`, `On_Reorder`.

<!-- END generated: module:List -->

<!-- BEGIN generated: example-set:05-modules/list -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# A Panel holds the List: a list is taller than a Bar.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Panel {
                Name: Pick_One
                Layer: TOP
                Anchor: [TOP, LEFT]
                Inset: [24, 24, 0, 0]
                Width: 260
                Height: 160
                Style { Background: $color.surface, Corner_Radius: 8 }
                Children {
                    List {
                        Label: "Colors"
                        Selected: "green"
                        Width: 240
                        Height: 140
                        Margin: 10
                        Children {
                            FlexBox { Class: list_item, Key: red, Height: 28, Align_Items: CENTER, Padding: [8, 0, 8, 0], Children { Text { Text: "Red" } } }
                            FlexBox { Class: list_item, Key: green, Height: 28, Align_Items: CENTER, Padding: [8, 0, 8, 0], Children { Text { Text: "Green" } } }
                            FlexBox { Class: list_item, Key: blue, Height: 28, Align_Items: CENTER, Padding: [8, 0, 8, 0], Children { Text { Text: "Blue" } } }
                            FlexBox { Class: list_item, Key: amber, Height: 28, Align_Items: CENTER, Padding: [8, 0, 8, 0], Children { Text { Text: "Amber" } } }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/list -->

## Menu

The content of a [Popup](surfaces.md#popup): a column of `MenuItem`s. A button opens the Popup (`On_Click { Action: Toggle, Target: File_Menu }`). A click on an item runs its handler and closes the whole menu. Keys: a menu opened from the keyboard takes the focus; Up and Down move the lit row (round the ends, over disabled rows), Home and End go to the ends, Enter and Space run the row, Right opens the submenu of the lit row, Left closes a submenu, and Escape closes the innermost level (Escape on the first menu closes it and gives the focus back to the block it was opened from). A Menu is at least 160 pixels wide.

<!-- BEGIN generated: module:Menu -->
The content of a Popup: a column of menu items.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Label` | string | `""` | The name assistive technology reads aloud for the menu. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Menu -->

### MenuItem

One row of a Menu: an icon, the text, a key hint at the end (`Shortcut_Text`, display only), an arrow when it opens a submenu, or a rule between groups (`Separator: true`, which takes no events). `Submenu` is the `Name` of a Popup that opens to the right of the row (to the left when there is no room) when the pointer rests on the row for a quarter of a second, or at a click; one submenu is open at a time, up to three levels deep. Parts: `MenuItem::icon`, `::label`, `::shortcut`, `::arrow`, `::rule`.

<!-- BEGIN generated: module:MenuItem -->
A row of a menu: text, an icon, a key hint, a rule or a submenu.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Text` | string | `""` | The words of the row. |
| `Icon` | icon | `""` | An icon name or a file path shown before the text. |
| `Shortcut_Text` | string | `""` | A key hint shown at the end of the row; display only. |
| `Separator` | boolean | `false` | Makes the row a rule between groups; it takes no events. |
| `Submenu` | string | `""` | The Name of the Popup that opens beside the row as its submenu; empty has none. |
| `Label` | string | `""` | The name assistive technology reads aloud; the text when it is empty. |
| `Id` | string | `""` | A text the row carries for the code that built the menu; shown nowhere. A submenu reads it as caller.use.params.Id. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:MenuItem -->

<!-- BEGIN generated: example-set:05-modules/menu -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# A Button in the Bar opens the Popup File_Menu; the Menu is the Popup's content.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Padding: [12, 0, 12, 0]
                        Children {
                            Button {
                                Text: "File"
                                Icon: "mdi:menu-down"
                                Icon_Position: END
                                On_Click { Action: Toggle, Target: File_Menu }
                            }
                        }
                    }
                }
            }
            Popup {
                Name: File_Menu
                Gap: 4
                Style { Background: $color.surface_raised, Corner_Radius: 8, Elevation: 20% }
                Children {
                    Menu {
                        Label: "File"
                        Children {
                            MenuItem { Text: "New", Icon: "mdi:file-plus-outline", Shortcut_Text: "Ctrl+N" }
                            MenuItem { Text: "Open", Shortcut_Text: "Ctrl+O" }
                            MenuItem { Separator: true }
                            MenuItem { Text: "Share", Submenu: Share_Menu }
                            MenuItem { Text: "Print", Enabled: false }
                        }
                    }
                }
            }
            Popup {
                Name: Share_Menu
                Gap: 4
                Style { Background: $color.surface_raised, Corner_Radius: 8, Elevation: 20% }
                Children {
                    Menu {
                        Children {
                            MenuItem { Text: "Mail" }
                            MenuItem { Text: "Chat" }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/menu -->

## TextInput

A single-line text field. It is a field of the engine, so it follows the theme. Typing, the arrows, Home and End, Shift to select, Ctrl+A, Ctrl+C, Ctrl+X and Ctrl+V work as usual; Enter raises `On_Submit`; Tab leaves the field. Every edit raises `On_Changed` (`event.old`, `event.new`); a typed, pasted or input-method character raises `On_Text_Commit` (`event.text`) first. `On_Key_Down` reports a key before the field acts on it. `Text` is data in: setting it raises nothing. The field's accessible name is its `Label`, else its `Placeholder`: give it one. A Bar or Panel that holds a text field takes the keyboard on demand, so a click on the field gives it the keyboard.

<!-- BEGIN generated: module:TextInput -->
A single-line text field.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Text` | string | `""` | The value, set from outside; edits come out through On_Changed. |
| `Placeholder` | string | `""` | The text shown while the field is empty. |
| `Label` | string | `""` | The name assistive technology reads aloud for the field; without one it is the Placeholder. |
| `Read_Only` | boolean | `false` | The text can be selected and copied but not changed. |
| `Max_Length` | number | `0` | The most characters the field takes; 0 is no limit. |
| `Password` | boolean | `false` | Shows dots instead of the text and blocks copy and cut. |
| `Enabled` | boolean | `true` | False disables the field. |
| `Width` | number | `240` | The width in pixels. |
| `Active_Descendant` | string | `""` | The Name of a List called in the same layout: a screen reader reads that List's chosen entry as the current item of the field while the keyboard stays in it. Empty: none. |
| `Helper` | string | `""` | A line of help under the field; the error replaces it. |
| `Error` | string | `""` | A refusal message under the field, with an alert icon, in the error color. It marks the field invalid and is its accessible description. Empty: none. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`, `On_Changed`, `On_Submit`, `On_Text_Commit`.

<!-- END generated: module:TextInput -->

<!-- BEGIN generated: example-set:05-modules/textinput -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# A Bar that holds a text field takes the keyboard when the field is clicked.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 16
                        Padding: [12, 0, 12, 0]
                        Children {
                            TextInput { Placeholder: "Search", Width: 200 }
                            TextInput { Label: "Password", Placeholder: "Password", Password: true, Width: 160 }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/textinput -->

## TextEditor

A multi-line text field: it works like TextInput, but Enter adds a line and there is no `On_Submit`. `Wrap: WORD` wraps at the width, `NONE` keeps each line whole and scrolls sideways; `Lines` is the height in lines when you write no `Height`. Tab and Shift+Tab leave the field (the shell sets the engine's `tab_navigates`), so a tab character cannot be typed.

<!-- BEGIN generated: module:TextEditor -->
A multi-line text field.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Text` | string | `""` | The value, set from outside; edits come out through On_Changed. |
| `Placeholder` | string | `""` | The text shown while the editor is empty. |
| `Label` | string | `""` | The name assistive technology reads aloud for the editor; without one it is the Placeholder. |
| `Read_Only` | boolean | `false` | The text can be selected and copied but not changed. |
| `Max_Length` | number | `0` | The most characters the editor takes; 0 is no limit. |
| `Wrap` | string | `"WORD"` | WORD wraps at the width by word; NONE does not wrap and scrolls sideways. |
| `Lines` | number | `4` | The height in lines, when the height is AUTO. |
| `Enabled` | boolean | `true` | False disables the editor. |
| `Width` | number | `320` | The width in pixels. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Changed`, `On_Submit`, `On_Text_Commit`, `On_Key_Down`.

<!-- END generated: module:TextEditor -->

<!-- BEGIN generated: example-set:05-modules/texteditor -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# The Panel asks for the keyboard when it is clicked, so the editor can be typed into.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Panel {
                Name: Notes
                Layer: TOP
                Anchor: [TOP, RIGHT]
                Inset: [0, 48, 24, 0]
                Width: 360
                Height: 160
                Keyboard: ON_DEMAND
                Style { Background: $color.surface, Corner_Radius: 8 }
                Children {
                    TextEditor {
                        Label: "Notes"
                        Placeholder: "Write a note"
                        Width: 340
                        Lines: 6
                        Margin: 10
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/texteditor -->

## TextBox

Several lines of text that wrap by word at the width, are not editable, and can be selected. Give it a `Width`, or put it in a column that has one. `Wrap: NONE` keeps each line as written and cuts it at the box; `Max_Lines` shows at most that many lines.

<!-- BEGIN generated: module:TextBox -->
Several lines of text that can wrap, be cut and be selected.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Text` | string | `""` | The words. |
| `Wrap` | string | `"WORD"` | WORD wraps at word ends; NONE keeps the lines as written. |
| `Max_Lines` | number | `0` | Cuts the text after this many lines; 0 is no limit. |
| `Selectable` | boolean | `false` | Lets the user select the text. |

Events a use may handle: .

<!-- END generated: module:TextBox -->

<!-- BEGIN generated: example-set:05-modules/textbox -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 16
                        Padding: [12, 0, 12, 0]
                        Children {
                            TextBox { Text: "TextBox wraps at word ends when it has a width and stops after Max_Lines lines, however long the text is.", Width: 220, Max_Lines: 2 }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/textbox -->

## Marquee_Text

A long text that scrolls in a small space. It scrolls only while the text is wider than its box (160 pixels unless you write a `Width`), at `Speed` pixels a second, waiting `Pause` milliseconds at each end; the engine does the moving, with no work in Python for each frame. `Loop: RESTART` jumps back to the start, `BOUNCE` scrolls back. When it is disabled, or with the desktop's reduced-motion setting, it does not scroll: a text that does not fit ends with an ellipsis and the tooltip shows the whole text. The whole text is its accessible name.

<!-- BEGIN generated: module:Marquee_Text -->
A line of text that scrolls when it is wider than its box.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Text` | string | `""` | The words; they scroll when wider than the box. |
| `Speed` | number | `30` | How fast the text scrolls, in pixels a second. |
| `Pause` | number | `1500` | How long the text waits at each end, in milliseconds. |
| `Direction` | string | `"LEFT"` | The way the text moves: LEFT or RIGHT. |
| `Loop` | string | `"RESTART"` | RESTART jumps back to the start; BOUNCE scrolls back. |
| `tooltip` | boolean | `true` | False turns off the tooltip with the whole cut text: write it when the Marquee is inside a control that has its own tooltip. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`.

<!-- END generated: module:Marquee_Text -->

<!-- BEGIN generated: example-set:05-modules/marquee-text -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 16
                        Padding: [12, 0, 12, 0]
                        Children {
                            Marquee_Text { Text: "A long title that does not fit in its box and so scrolls to the left", Width: 160, Speed: 40, Loop: BOUNCE }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/marquee-text -->

## Expander

Shows or hides its children with an animation. `Direction` is the edge the content grows from: `DOWN` (the default) and `UP` size its height, `LEFT` and `RIGHT` its width. A change of `Expanded` eases the size and the opacity of the content together over `Duration` milliseconds (`-1` takes the theme's medium duration; nothing eases with reduced motion), and an animation that is interrupted turns round from where it is. A use may write `On_Changed`, raised when an opening or closing has finished (`event.value` true when open). It has no keys of its own: Enter and Space on the [Button](#button) that controls it toggle it. In a shell file `Expanded` is a fixed value; a module of your own can drive it from a slot.

<!-- BEGIN generated: module:Expander -->
A block that shows or hides its content with an animation.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Expanded` | boolean | `false` | Whether the content is shown; set from outside. |
| `Direction` | string | `"DOWN"` | The edge the content grows from: DOWN, UP, LEFT or RIGHT. |
| `Duration` | number | `-1` | The animation time in milliseconds; -1 takes the theme's. |
| `Content_Fade` | boolean | `true` | Whether the content's opacity follows the animation. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Changed`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Expander -->

<!-- BEGIN generated: example-set:05-modules/expander -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# An Expander shows its children while Expanded is true, with a slide and a fade.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Panel {
                Name: Details
                Layer: TOP
                Anchor: [TOP, LEFT]
                Inset: [24, 48, 0, 0]
                Width: 260
                Height: 120
                Style { Background: $color.surface, Corner_Radius: 8 }
                Children {
                    FlexBox {
                        Flex: VERTICAL
                        Padding: 12
                        Spacing: 8
                        Children {
                            Label { Text: "Details" }
                            Expander {
                                Expanded: true
                                Direction: DOWN
                                Children {
                                    Label { Text: "These lines are the Expander's content." }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/expander -->

## Battery

The charge of the machine's battery: an icon, an optional number (`82 %`) and a tooltip with the state and the time left. It reads UPower's display device on the system bus, with no timer. At UPower's own low and critical warning levels the icon, a dot beside it and the number take the theme's warning and error colors, and the icon changes shape (color is never the only sign). It hides itself when there is no battery or no UPower, so on a desktop machine both Batteries in the example are hidden.

<!-- BEGIN generated: module:Battery -->
The battery's charge as an icon and a number, with a tooltip; hides without one.

| Param | Type | Default | What it does |
|---|---|---|---|
| `show_percent` | boolean | `true` | Shows the charge as a number next to the icon. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Battery -->

<!-- BEGIN generated: example-set:05-modules/battery -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# Both are hidden on a machine with no battery.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 16
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Battery { }
                            Battery { show_percent: false }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/battery -->

> The low and critical look was restructured after a problem seen on the maintainer's KWin, where the icon was not drawn; it has not been checked on KWin again yet.

## Workspaces

KWin's virtual desktops as a row of buttons. The current desktop's button is marked (the style state `:selected`, which the `Default` stylesheet colors with the theme's primary color) and a click on another switches to it. `label: name` shows each desktop's name (its number when it has none), `label: number` shows 1, 2, 3. It follows KWin's own signals, with no timer, and hides itself when KWin is not on the session bus. **A click really switches your desktop.**

<!-- BEGIN generated: module:Workspaces -->
The virtual desktops as buttons: the current one is marked, a click switches.

| Param | Type | Default | What it does |
|---|---|---|---|
| `label` | string | `"name"` | name shows each desktop's name (its number when it has none); number shows 1, 2, 3. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Workspaces.switch()` | A click on a desktop's button: set KWin's `current` to its id. The call runs on the `dbus` thread; the mark moves when KWin's `PropertiesChanged` says so. |

<!-- END generated: module:Workspaces -->

<!-- BEGIN generated: example-set:05-modules/workspaces -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 16
                        Padding: [12, 0, 12, 0]
                        Children {
                            Workspaces { }
                            Workspaces { label: number }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/workspaces -->

### Workspace_Item

The button of one desktop in the Workspaces row. It carries the tooltip (the desktop's full name), because a tooltip belongs to the control and the module is called in the `For` of the Workspaces module, where each entry's button has its own tooltip.

<!-- BEGIN generated: module:Workspace_Item -->
One button of the Workspaces row: a desktop's number or name.

| Param | Type | Default | What it does |
|---|---|---|---|
| `face` | string | `""` | The text of the button: the desktop's number or its name. |
| `label` | string | `""` | The name assistive technology reads aloud and the tooltip text. |
| `current` | boolean | `false` | The desktop is the current one: the block takes the :selected look. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Workspace_Item -->

## Monitor

One **field** of a JSON document: a label and a value read from a URL or a file, for a number you want to see at a glance (a server's load, a build queue, a temperature). Write one `Monitor` for each value:

* `Source` is where it reads: a URL (`https`, or plain `http` for a loopback, private or link-local address such as a status page on your own network; GET only, no redirect, the whole request within 5 seconds, at most 256 KB, the answer must be sent as JSON, and the proxy variables of your environment are not used) or the path of a file. It is **written in your file only**: nothing a module, the clipboard or a network reply produces can change it, and `tesserae-shell check` lists every source (`info: Monitor reads the URL ... every 10 s`). Fields with the same `Source` share one request each `Interval`.
* `Source_Path` is a [JSON pointer](https://www.rfc-editor.org/rfc/rfc6901) into the document: `/cpu/percent`, `/disks/root/used_percent`, `/cpu/per_core_percent/0`. A number is written as it is (whole when it is whole, else one place; `Decimals` and `Divisor` change that), a JSON `true` or `false` is `True_Text` or `False_Text` (`Yes` and `No`), a string stands, and `Format: AGE` shows a Unix time as its age (`12 min ago`) and `Format: DURATION` seconds as `3 d 4 h`.

The field is **quiet** when things go wrong and never raises an alert, a toast or a dialog. It is `OK`; or `STALE` when the last successful read is older than `Stale_After_Ms` (the last value stays, with a clock glyph and its age); or `OFFLINE` when the source cannot be read (an en dash). The tooltip, in every state, on the label and on the value (hover either), says its label and value, the status, how long ago the last read was and where the source is (the host of a URL, the file name of a file, never more of the path): `CPU: 42 %`, `Status: OK`, `Last read 10 s ago`, `Source: monitor.example.invalid:9100`. In `STALE` and `OFFLINE` the description read by a screen reader says why (`Last value 2 min ago`, `No data from CPU for 3 min`). Neither state is told by color alone: the glyph and the age, or the dash, and the words in the accessible name (`CPU: 62 %, stale`, `CPU: no value, offline`). Going offline and coming back are each said once, politely (`Monitor CPU offline`, `Monitor CPU back`), at most once a minute, and not at all for a field that never showed a value.

<!-- BEGIN generated: module:Monitor -->
One field of a JSON source: a label and a value read from a URL or a file by a JSON pointer, quiet when the source goes stale or offline; fields with one source share one request.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Source` | string | `""` | A URL (http or https, GET only, no redirect) or the path of a JSON file; written in your file only (tesserae-shell check lists it). |
| `Source_Path` | string | `""` | A JSON pointer into the document, for example /cpu/percent. |
| `Label` | string | `""` | The name shown before the value; empty shows the value alone. |
| `Unit` | string | `""` | Shown after the value, for example % or MB. |
| `Format` | string | `"AUTO"` | AUTO writes a number, a true or false and a string as they are; AGE shows a Unix time as its age (12 min ago); DURATION shows seconds as 3 d 4 h. |
| `Divisor` | number | `1` | A number is divided by this before it is written. |
| `Decimals` | number | `-1` | Places after the point; -1 is none for a whole number, else one. |
| `True_Text` | string | `"Yes"` | What a JSON true is shown as. |
| `False_Text` | string | `"No"` | What a JSON false is shown as. |
| `Interval` | number | `10` | Seconds between two requests of the source (at least 1). |
| `Stale_After_Ms` | number | `30000` | Milliseconds after which the last read value is stale; 0 is never. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Monitor -->

<!-- BEGIN generated: example-set:05-modules/monitor -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
# The volume keys change the volume through the Audio module in the Bar; the on-screen display
# shows for a moment each time the volume or the mute changes, whatever changed it.
Settings {
    Appearance { Stylesheets: [Default] }
    Shortcuts {
        Volume_Up { Keys: "AudioRaiseVolume", Action: Call, Target: "Audio.step", delta: 5 }
        Volume_Down { Keys: "AudioLowerVolume", Action: Call, Target: "Audio.step", delta: -5 }
        Mute { Keys: "AudioMute", Action: Call, Target: "Audio.toggle_mute" }
    }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# Fields of a server's JSON status document (the same URL: one request every 15 seconds serves all
# of them). Write your own host; `tesserae-shell check` lists the source. The pointers are the
# document's own: /cpu/percent, /memory/used_percent, /forgejo_up (a boolean), /state (a string)
# and /generated_at (a Unix time, shown as its age).
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 40
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 4
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Monitor { Source: "http://homelab.lan:9100/status.json", Source_Path: "/cpu/percent", Label: "CPU", Unit: "%", Interval: 15 }
                            Monitor { Source: "http://homelab.lan:9100/status.json", Source_Path: "/memory/used_percent", Label: "RAM", Unit: "%", Interval: 15 }
                            Monitor { Source: "http://homelab.lan:9100/status.json", Source_Path: "/uptime_seconds", Format: DURATION, Label: "Up", Interval: 15 }
                            Monitor { Source: "http://homelab.lan:9100/forgejo.json", Source_Path: "/forgejo_up", Label: "Forgejo", True_Text: "up", False_Text: "down", Interval: 15 }
                            Monitor { Source: "http://homelab.lan:9100/forgejo.json", Source_Path: "/last_run/finished_at", Format: AGE, Label: "Last CI", Interval: 15 }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/monitor -->

## Network

How the machine is connected, as NetworkManager reports it, read only, from the system bus. An icon for the kind of connection (Ethernet, Wi-Fi with four signal steps, mobile, Bluetooth, other) and its state, a second icon while a VPN is up, an optional connection name, and a tooltip such as `Home-WiFi, Wi-Fi 70 %, connected`. A connection with no internet or one that wants a sign-in takes the theme's warning color; disconnected or networking off takes the muted color, and the icon changes shape too. It stays visible when disconnected and hides only when NetworkManager is absent. It announces a change between connected and not connected.

<!-- BEGIN generated: module:Network -->
How the machine is connected, as NetworkManager reports it.

| Param | Type | Default | What it does |
|---|---|---|---|
| `show_name` | boolean | `false` | Shows the connection's name (or the Wi-Fi network's) next to the icon. |
| `show_vpn` | boolean | `true` | Shows a second icon while a VPN is up. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Network -->

<!-- BEGIN generated: example-set:05-modules/network -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 16
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Network { show_name: true, show_vpn: true }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/network -->

## Media

What an MPRIS media player (a browser, Elisa, VLC, mpv and the like) plays: previous, play or pause and next as buttons, the title in a scrolling text, optionally the cover and a position slider, and a tooltip with the title, artist, player and state. One player is shown: the one that plays, else the one shown last, else the paused one that changed last; a browser's integration player counts once. With no player the module hides. **The buttons and the slider act on the real player**; the icon changes only when the player says so. The cover is shown only from a `file://` address; a web address is never fetched. `show_position` adds a slider and, while the player plays, a one-second tick.

<!-- BEGIN generated: module:Media -->
What a media player plays, with previous, play or pause and next buttons.

| Param | Type | Default | What it does |
|---|---|---|---|
| `show_art` | boolean | `false` | Shows the artwork, 24 px (a file:// URL of the player's; a placeholder icon otherwise). |
| `show_title` | boolean | `true` | Shows the title, scrolling when it is wider than max_width. |
| `show_controls` | boolean | `true` | Shows the previous, play or pause and next buttons. |
| `show_position` | boolean | `false` | Shows the seek slider; it turns on the one-second tick while the player plays. |
| `max_width` | number | `240` | The title's width in pixels. |
| `announce` | boolean | `false` | Says aloud, politely, a new track after one that was shown (off by default). |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Media.drag(position)` | The slider's handle moved by the user: nothing goes to the player until the release. |
| `Media.next()` |  |
| `Media.play_pause()` |  |
| `Media.previous()` |  |
| `Media.release(position)` | The press on the slider ended (`On_Released`, `position` is its final value): ask the player for that position and wait for its `Seeked` (the module moves nothing itself). A press that moved nothing (a touch on the handle) seeks nowhere. |
| `Media.seek(position)` | Ask the player to go to `position` seconds. |

<!-- END generated: module:Media -->

<!-- BEGIN generated: example-set:05-modules/media -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 16
                        Padding: [12, 0, 12, 0]
                        Children {
                            Media { show_title: true, show_controls: true, show_position: false, max_width: 220 }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/media -->

## Audio

The default sound output, through the shell's own client of the PulseAudio protocol (`pipewire-pulse` or PulseAudio): an icon for the kind of output (speaker, headphones, HDMI, Bluetooth) and the level, in the muted color and shape when muted, and a crossed microphone while the input is muted. A **click mutes**, the **wheel** changes the volume by `step` percent (up for a scroll up), and a **secondary click** opens a menu of outputs, the [Popup `Audio_Outputs`](#audio_outputs). The slider writes at most 20 times a second while you drag. Hidden when there is no sound server, back when it starts. Its actions are what the [volume shortcuts](keyboard.md#global-shortcuts) call.

<!-- BEGIN generated: module:Audio -->
The default sound output: an icon for its kind and level, mute on a click, the volume on the wheel, an optional percent and slider, and a menu of outputs.

| Param | Type | Default | What it does |
|---|---|---|---|
| `show_percent` | boolean | `false` | Shows the volume as a number next to the icon. |
| `show_slider` | boolean | `false` | Shows a volume slider. |
| `show_mic` | boolean | `true` | Shows a microphone mark while the default input is muted. |
| `step` | number | `5` | The percent one wheel step changes the volume by. |
| `announce` | boolean | `false` | Says aloud, politely, mute and unmute and a new volume once it has settled (off by default). |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Audio.drag(percent)` | The slider's handle moved by the user: write at most every 50 ms; the release writes the final value. |
| `Audio.key(step)` | A key on the focused mute button: Up and Down change the volume by one step, Menu or Shift+F10 opens the list of outputs (the keyboard twins of the wheel and the secondary click). |
| `Audio.set_output(id)` |  |
| `Audio.set_volume(percent)` | Set the volume (clamped to 0 to 100); a slider's release sends its final value here. |
| `Audio.show_outputs()` | Open the Popup `Audio_Outputs` with the outputs as they are now. |
| `Audio.step(delta)` | Change the volume by `delta` percent (the layout gives `step` times the way). |
| `Audio.toggle_mic()` |  |
| `Audio.toggle_mute()` |  |

<!-- END generated: module:Audio -->

<!-- BEGIN generated: example-set:05-modules/audio -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# The secondary-click menu of outputs is the Popup Audio_Outputs, which the shell provides.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 16
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Audio { show_percent: true, show_slider: false, step: 5 }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/audio -->

### Audio_Outputs

The content of the Popup that the Audio module's secondary click opens: one row for each output, with the icon of its kind and a dot on the default one; a click makes it the default and closes the menu. The shell provides the Popup `Audio_Outputs` (see [Popups](surfaces.md#popup)); write one of that name to change its look.

<!-- BEGIN generated: module:Audio_Outputs -->
The content of the Audio module's outputs Popup: one row per output.

This module has no params of its own.

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Audio_Outputs.pick(id)` |  |

<!-- END generated: module:Audio_Outputs -->

<!-- BEGIN generated: example-set:05-modules/audio-outputs -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# The shell provides the Popup Audio_Outputs by itself. Write one of the same name on a Monitor
# to change how it looks: it replaces the shipped one whole.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Audio { }
                        }
                    }
                }
            }
            Popup {
                Name: Audio_Outputs
                Attach: BOTTOM
                Alignment: END
                Gap: 6
                Style { Background: $color.surface_raised, Corner_Radius: 12, Elevation: 30% }
                Children { Audio_Outputs { } }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/audio-outputs -->

## Volume_OSD

The volume on-screen display: when the default output's **volume or mute changes**, a small card appears for a moment with an icon, the output's name, a bar and the percent (or the word *Muted*), and goes away by itself. It reads the sound server itself, so it shows what changed the volume (a volume key, the Audio module's wheel, `pavucontrol`, another program) and needs no Audio module beside it. It shows **nothing at start**, for the first reading of the server, when the default output is switched (the new output's volume is the starting point) or when the microphone or the list of outputs changes. Muted is told by the word, by the icon's shape (a crossed speaker) and by the dimmed bar, never by color alone.

The module goes in a **Panel** that you write: `Visible: false` (it starts hidden), `Input_Region: []` (clicks pass through it) and `Keyboard: NONE` (it never takes the keyboard), on `Layer: OVERLAY` so it shows over other windows. The module shows that Panel when something changes and hides it `duration` milliseconds after the last change (a change in that time starts the time again); this `duration` replaces the Panel's own `Hide_After`. The Panel gives the size, the place and the card (`Style`); the module fills it. A `Volume_OSD` in a Bar has no Panel to show: the shell says so once in its log. In a Panel that does not start hidden the card is on screen from the start until the first change and the time after it.

The module **says nothing aloud**, so a screen reader is not told twice: set `announce: true` on an [Audio](#audio) module if you want the changes spoken. To assistive technology the card is a group named for example "Volume, Razer Leviathan V2 X, 45 %" (or "..., muted") that holds one progress bar named "Volume"; the icon and the two texts are hidden from it because the name already says them.  For the screen brightness there is [Brightness_OSD](#brightness_osd).

<!-- BEGIN generated: module:Volume_OSD -->
The volume on-screen display: the output, a bar and the percent (or Muted) for a moment when the default output's volume or mute changes; it goes in a click-through Panel.

| Param | Type | Default | What it does |
|---|---|---|---|
| `duration` | number | `1500` | Milliseconds the Panel stays after the last change of the volume or mute (more than 0, at most 60000). |
| `show_name` | boolean | `true` | Shows the output's name above the bar. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Volume_OSD -->

<!-- BEGIN generated: example-set:05-modules/volume-osd -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
# The volume keys change the volume through the Audio module in the Bar; the on-screen display
# shows for a moment each time the volume or the mute changes, whatever changed it.
Settings {
    Appearance { Stylesheets: [Default] }
    Shortcuts {
        Volume_Up { Keys: "AudioRaiseVolume", Action: Call, Target: "Audio.step", delta: 5 }
        Volume_Down { Keys: "AudioLowerVolume", Action: Call, Target: "Audio.step", delta: -5 }
        Mute { Keys: "AudioMute", Action: Call, Target: "Audio.toggle_mute" }
    }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# Volume_OSD goes in a Panel that starts hidden (Visible: false), takes no pointer (Input_Region: [])
# and no keyboard (Keyboard: NONE) and sits on the overlay layer. The module shows the Panel when the
# volume or mute changes and the Panel hides itself after `duration` milliseconds.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Audio { }
                        }
                    }
                }
            }
            Panel {
                Name: Volume_Panel
                Layer: OVERLAY
                Keyboard: NONE
                Input_Region: []
                Visible: false
                Anchor: [BOTTOM]
                Inset: [0, 0, 0, 80]
                Width: 300
                Height: 64
                Style { Background: $color.surface_raised, Corner_Radius: 12, Elevation: 20% }
                Children {
                    Volume_OSD { duration: 1500, show_name: true }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/volume-osd -->

## Brightness_OSD

The screen brightness on-screen display: when the **brightness changes**, a small card appears for a moment with a sun icon (one of three, for low, middle and high), a bar and the percent, and goes away by itself. It follows KDE's power management (`org.kde.Solid.PowerManagement`, the `BrightnessControl` actions) on the session bus, so it shows what changed the brightness (a brightness key, the desktop's own slider, `brightnessctl` through PowerDevil). It shows **nothing at start**, for the first reading, when the maximum changes, or when power management comes back on the bus; with no power management on the bus (another desktop) it never shows and says nothing. Only a change of the level shows it, so the same level sent again does not.

It goes in a **Panel** you write, exactly as [Volume_OSD](#volume_osd) does: `Visible: false`, `Input_Region: []`, `Keyboard: NONE`, `Layer: OVERLAY`. `duration` replaces the Panel's own `Hide_After`, and a change in that time starts the time again. The module says nothing aloud; to assistive technology the card is a group named for example "Brightness, 45 %" that holds one progress bar named "Brightness".

<!-- BEGIN generated: module:Brightness_OSD -->
The screen brightness on-screen display: an icon, a bar and the percent for a moment when KDE's power management reports a new brightness; it goes in a click-through Panel.

| Param | Type | Default | What it does |
|---|---|---|---|
| `duration` | number | `1500` | Milliseconds the Panel stays after the last change of the brightness (more than 0, at most 60000). |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Brightness_OSD -->

<!-- BEGIN generated: example-set:05-modules/brightness-osd -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
# The brightness keys change the brightness in the desktop's own power management; the on-screen
# display shows for a moment each time it changes, whatever changed it.
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# Brightness_OSD goes in a Panel that starts hidden (Visible: false), takes no pointer
# (Input_Region: []) and no keyboard (Keyboard: NONE) and sits on the overlay layer. The module
# shows the Panel when the screen brightness changes (KDE power management) and the Panel hides
# itself after `duration` milliseconds.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Workspaces { }
                        }
                    }
                }
            }
            Panel {
                Name: Brightness_Panel
                Layer: OVERLAY
                Keyboard: NONE
                Input_Region: []
                Visible: false
                Anchor: [BOTTOM]
                Inset: [0, 0, 0, 80]
                Width: 300
                Height: 64
                Style { Background: $color.surface_raised, Corner_Radius: 12, Elevation: 20% }
                Children {
                    Brightness_OSD { duration: 1500 }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/brightness-osd -->

## Mic_OSD

The microphone on-screen display: when the **default microphone is muted or unmuted**, a small card appears for a moment with a microphone icon (crossed when muted) and the words "Microphone muted" or "Microphone on", and goes away by itself. It follows the sound server itself, so the [Audio](#audio) module need not be used anywhere. It shows **nothing at start**, for the first reading, when the sound server comes back, when a microphone appears or goes away, or for a change of the output; only a change of the microphone's mute shows it. The sound server's state names no input, so a switch of the default input to one that is muted or not the other way shows the card too.

It goes in a **Panel** you write, exactly as [Volume_OSD](#volume_osd) does: `Visible: false`, `Input_Region: []`, `Keyboard: NONE`, `Layer: OVERLAY`. `duration` replaces the Panel's own `Hide_After`, and a change in that time starts the time again. The module says nothing aloud; to assistive technology the card is a group named "Microphone muted" or "Microphone on". The mute is in the words and in the icon's shape, never in the icon alone.

<!-- BEGIN generated: module:Mic_OSD -->
The microphone on-screen display: a microphone icon and Microphone muted or Microphone on for a moment when the default input's mute changes; it goes in a click-through Panel.

| Param | Type | Default | What it does |
|---|---|---|---|
| `duration` | number | `1500` | Milliseconds the Panel stays after the last change of the microphone's mute (more than 0, at most 60000). |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Mic_OSD -->

<!-- BEGIN generated: example-set:05-modules/mic-osd -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
# Muting the microphone (a key, the sound settings, a headset button) shows the on-screen display
# for a moment, whatever did it.
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# Mic_OSD goes in a Panel that starts hidden (Visible: false), takes no pointer
# (Input_Region: []) and no keyboard (Keyboard: NONE) and sits on the overlay layer. The module
# shows the Panel when the default microphone is muted or unmuted (the sound server) and the Panel hides
# itself after `duration` milliseconds.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Workspaces { }
                        }
                    }
                }
            }
            Panel {
                Name: Mic_Panel
                Layer: OVERLAY
                Keyboard: NONE
                Input_Region: []
                Visible: false
                Anchor: [BOTTOM]
                Inset: [0, 0, 0, 80]
                Width: 260
                Height: 64
                Style { Background: $color.surface_raised, Corner_Radius: 12, Elevation: 20% }
                Children {
                    Mic_OSD { duration: 1500 }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/mic-osd -->

## Layout_OSD

The keyboard layout on-screen display: when the **active keyboard layout changes**, a small card appears for a moment with the short name large ("US") and the long name under it ("English (US)"), and goes away by itself. It follows KDE's keyboard layouts (`org.kde.keyboard`), the same source as the [Keyboard_Layout](#keyboard_layout) button, so a switch by a shortcut, by the button or in the system settings all show it. It shows **nothing at start**, for the first reading, when the service comes back, when the list of layouts changes (the layout that is active then is the starting point), or while there is **a single layout**; with no keyboard service on the bus it never shows. `show_variant: true` writes the variant after the short name ("US-intl").

It goes in a **Panel** you write, exactly as [Volume_OSD](#volume_osd) does: `Visible: false`, `Input_Region: []`, `Keyboard: NONE`, `Layer: OVERLAY`. `duration` replaces the Panel's own `Hide_After`, and a change in that time starts the time again. The module says nothing aloud; to assistive technology the card is a group named for example "Keyboard layout, English (US)".

<!-- BEGIN generated: module:Layout_OSD -->
The keyboard layout on-screen display: the short and the long name of the layout for a moment when the active layout changes; it goes in a click-through Panel.

| Param | Type | Default | What it does |
|---|---|---|---|
| `duration` | number | `1500` | Milliseconds the Panel stays after the last change of the layout (more than 0, at most 60000). |
| `show_variant` | boolean | `false` | Writes the layout's variant after its short name (US-intl). |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Layout_OSD -->

<!-- BEGIN generated: example-set:05-modules/layout-osd -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
# Switching the keyboard layout shows the on-screen display for a moment, whatever switched it.
# With a single layout configured it never shows.
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# Layout_OSD goes in a Panel that starts hidden (Visible: false), takes no pointer
# (Input_Region: []) and no keyboard (Keyboard: NONE) and sits on the overlay layer. The module
# shows the Panel when the active keyboard layout changes (KDE's keyboard layouts) and the Panel hides
# itself after `duration` milliseconds.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Workspaces { }
                        }
                    }
                }
            }
            Panel {
                Name: Layout_Panel
                Layer: OVERLAY
                Keyboard: NONE
                Input_Region: []
                Visible: false
                Anchor: [BOTTOM]
                Inset: [0, 0, 0, 80]
                Width: 220
                Height: 84
                Style { Background: $color.surface_raised, Corner_Radius: 12, Elevation: 20% }
                Children {
                    Layout_OSD { duration: 1500, show_variant: false }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/layout-osd -->

## Lock_Keys_OSD

The Caps Lock and Num Lock on-screen display: when **Caps Lock or Num Lock changes**, a small card appears for a moment with "Caps Lock on", "Num Lock off" and so on, one line for each key that changed in the same moment, and goes away by itself. The desktop gives a program no event for these keys unless it has the keyboard, so the module **reads the keyboards' lock LEDs** (`/sys/class/leds/input*::capslock` and `::numlock`, which any user may read) **every `interval` milliseconds, only while it is used**: two small file reads and a directory listing for each read, on a thread of its own. A key is on when any keyboard's LED is on, so a second keyboard cannot hide the first. Using the module is the opt-in; leave it out to keep Plasma's own lock key card alone.

It shows **nothing** for the first reading, when a keyboard is plugged in or removed, or where no LED can be read (no LED files, a virtual machine, a sandbox without `/sys`, a compositor that does not drive the LEDs): then it writes one line to the log, with no path in it, and does nothing. A key pressed twice inside one `interval` shows nothing, because the LED has the same value at both reads; keep `interval` small (the lowest is 100) if that matters. The default is 1000 ms (one wakeup a second, a very small cost); a change can show up to a second late, and `interval: 300` gives a faster card for a little more CPU (the lowest is 100, the highest 2000). `keys` is `"Caps"`, `"Num"` or `"Caps, Num"` (the default).

It goes in a **Panel** you write, exactly as [Volume_OSD](#volume_osd) does: `Visible: false`, `Input_Region: []`, `Keyboard: NONE`, `Layer: OVERLAY`. `duration` replaces the Panel's own `Hide_After`, and a change in that time starts the time again. The module says nothing aloud; to assistive technology the card is a group named for example "Caps Lock on". The state is in the words and in the icon's shape.

<!-- BEGIN generated: module:Lock_Keys_OSD -->
The Caps Lock and Num Lock on-screen display: Caps Lock on or off, Num Lock on or off for a moment when a lock key changes (read from the keyboards' LED files by polling); it goes in a click-through Panel.

| Param | Type | Default | What it does |
|---|---|---|---|
| `duration` | number | `1500` | Milliseconds the Panel stays after the last change of a lock key (more than 0, at most 60000). |
| `interval` | number | `1000` | Milliseconds between two reads of the keyboards' LED files while the module is used (100 to 2000); the smallest of the uses counts. |
| `keys` | string | `"Caps, Num"` | The keys that show a card, comma separated: Caps, Num. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Lock_Keys_OSD -->

<!-- BEGIN generated: example-set:05-modules/lock-keys-osd -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
# Pressing Caps Lock or Num Lock shows the on-screen display for a moment. The module reads the
# keyboards' LEDs while it is used; where they cannot be read it never shows.
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# Lock_Keys_OSD goes in a Panel that starts hidden (Visible: false), takes no pointer
# (Input_Region: []) and no keyboard (Keyboard: NONE) and sits on the overlay layer. The module
# shows the Panel when Caps Lock or Num Lock changes (the keyboards' LED files, read every `interval` ms) and the Panel hides
# itself after `duration` milliseconds.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Workspaces { }
                        }
                    }
                }
            }
            Panel {
                Name: Lock_Keys_Panel
                Layer: OVERLAY
                Keyboard: NONE
                Input_Region: []
                Visible: false
                Anchor: [BOTTOM]
                Inset: [0, 0, 0, 80]
                Width: 220
                Height: 84
                Style { Background: $color.surface_raised, Corner_Radius: 12, Elevation: 20% }
                Children {
                    Lock_Keys_OSD { duration: 1500, interval: 300, keys: "Caps, Num" }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/lock-keys-osd -->

## Media_OSD

The media player on-screen display: when the **player starts, pauses, stops or moves to another track**, a small card appears for a moment with an icon, the state word and the title ("Paused, Song"), the artist and the player's name, and goes away by itself. It follows **what the player does, not the key that asked for it**: the shell cannot see a media key (Plasma owns those keys, and taking them would break them), so the card shows whatever the player answers, whether it came from a media key, the player's own button, the [Media](#media) module, a phone or a headset. A key the player ignores shows nothing. Next and previous cannot be told apart (MPRIS says only that the track changed), so a new track shows the new track, not a direction.

It reads the players' events on the session bus (MPRIS `PropertiesChanged` of `PlaybackStatus` and `Metadata`) and **polls nothing**: with no player it never wakes, and while one plays it wakes only for the player's own signals. Signals that arrive within 150 ms are one card (a track change usually sends a status and a metadata change together). It shows the player that the [Media](#media) module would show; a change of that player shows nothing, and neither do the first reading, a player appearing, going away or coming back, a metadata change of the same track (a cover arriving late), position, or a stop that is the player exiting.

A title is what you are watching or hearing, and a card on screen is captured by a screen recording or a shared screen like any window. The card holds the title only on screen for `duration`, and the shell never logs a title or an artist. Set `show_track: false` to show only the state and the player's name while you share the screen. `show_art: true` adds the cover (a `file://` address whose file exists; a web address is never fetched).

It goes in a **Panel** you write, exactly as [Volume_OSD](#volume_osd) does: `Visible: false`, `Input_Region: []`, `Keyboard: NONE`, `Layer: OVERLAY`. `duration` replaces the Panel's own `Hide_After`, and a change in that time starts the time again. The module says nothing aloud; to assistive technology the card is a group named for example "Media, Paused, Song, Artist, Player". The state is in the words and in the icon's shape, never in the icon alone. Plasma may show its own card for the volume keys; both can run at once, and you turn off the one you do not want.

<!-- BEGIN generated: module:Media_OSD -->
The media player on-screen display: the state (Playing, Paused, Stopped) with the title, the artist and the player's name for a moment when the player the Media module would show starts, pauses, stops or changes track (MPRIS events, no polling); it goes in a click-through Panel.

| Param | Type | Default | What it does |
|---|---|---|---|
| `duration` | number | `1500` | Milliseconds the Panel stays after the last change of the player's state or track (more than 0, at most 60000). |
| `show_track` | boolean | `true` | Shows the title and the artist; off shows only the state and the player's name (the setting for a shared screen). |
| `show_art` | boolean | `false` | Shows the cover (a file:// address whose file exists; a web address is never fetched). |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Media_OSD -->

<!-- BEGIN generated: example-set:05-modules/media-osd -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
# Pressing play, pause or a media key, or a new track starting, shows the on-screen display for a
# moment, whatever did it; a key the player ignores shows nothing.
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# Media_OSD goes in a Panel that starts hidden (Visible: false), takes no pointer
# (Input_Region: []) and no keyboard (Keyboard: NONE) and sits on the overlay layer. The module
# shows the Panel when the player's state or track changes (MPRIS events: no polling) and the Panel
# hides itself after `duration` milliseconds. `show_track: false` leaves the title and the artist
# off the card (a shared screen); `show_art: true` adds the cover.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Workspaces { }
                        }
                    }
                }
            }
            Panel {
                Name: Media_Panel
                Layer: OVERLAY
                Keyboard: NONE
                Input_Region: []
                Visible: false
                Anchor: [BOTTOM]
                Inset: [0, 0, 0, 80]
                Width: 320
                Height: 96
                Style { Background: $color.surface_raised, Corner_Radius: 12, Elevation: 20% }
                Children {
                    Media_OSD { duration: 1500, show_track: true, show_art: false }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/media-osd -->

## CPU

The processor load. `CPU`, `Memory` and `Disk` are three **resource meters** and share everything below: they show one machine resource as a small meter: a cue for the level, the label and the value (`37 %`), or with `Display: BAR` a thin bar with two tick marks at the thresholds. Each one samples on a thread of its own (the CPU from `/proc/stat`, the memory from `/proc/meminfo` as the kernel's `MemAvailable` counts it, the disk with `statvfs` as `df` counts it) every `Interval` seconds, never on the loop that draws.

The **level** is `OK` below `Warn_At`, `WARNING` from `Warn_At` up and `CRITICAL` from `Critical_At` up, compared with the value as read (74.6 is `OK` although it shows `75 %`). No reading (before the first one, or a disk that cannot be read) is `UNKNOWN`: the value is an en dash. The level is never told by color alone: `OK` is a dot, `UNKNOWN` a hollow ring, `WARNING` a triangle, `CRITICAL` an octagon; the value and the label are never in a status color. A `Warn_At` above `Critical_At`, or a `Max` at or below `Min`, is replaced by the defaults (75 and 90, 0 and 100) with one warning in the log.

To assistive technology a meter is one group named for example `CPU 80 percent, warning` (the level only for `WARNING` and `CRITICAL`; `CPU unknown` without a value), with the tooltip text (`CPU 80.4 %, warning`) as its description. A **change of level** is said once, politely (`CPU 95 percent, critical`; `..., normal` for the return to `OK`); the first level after start, a change of the value alone and a change into or out of `UNKNOWN` are not said. Not built: a sparkline, and a meter whose low values are bad.

The names of the keys are those of the UX specification (`Label`, `Warn_At`, `Critical_At`), except `Display` for its `Style`: `Style` on a module call is the block key of the call.

<!-- BEGIN generated: module:CPU -->
The processor load as a meter: a label, a level cue and the busy share of all cores (37 %), sampled on a thread of its own; optionally with a thin bar.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Label` | string | `"CPU"` | The name shown before the value; empty shows the value alone. |
| `Display` | string | `"TEXT"` | TEXT shows a level cue, the label and the value; BAR adds a thin bar. |
| `Warn_At` | number | `75` | The level WARNING starts at this value (in percent) and goes up. |
| `Critical_At` | number | `90` | The level CRITICAL starts at this value (in percent) and goes up. |
| `Interval` | number | `2` | Seconds between two readings (at least 0.5, default 2). |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:CPU -->

## Memory

The memory in use, as the kernel's `MemAvailable` counts it; the tooltip says how much of how much. See [CPU](#cpu) for the level, the texts and the keys.

<!-- BEGIN generated: module:Memory -->
The memory in use as a meter (what the kernel says is not available), sampled on a thread of its own; optionally with a thin bar.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Label` | string | `"Memory"` | The name shown before the value; empty shows the value alone. |
| `Display` | string | `"TEXT"` | TEXT shows a level cue, the label and the value; BAR adds a thin bar. |
| `Warn_At` | number | `75` | The level WARNING starts at this value (in percent) and goes up. |
| `Critical_At` | number | `90` | The level CRITICAL starts at this value (in percent) and goes up. |
| `Interval` | number | `2` | Seconds between two readings (at least 0.5, default 2). |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Memory -->

## Disk

The used share of the file system of `Mount` (default `/`), as `df` counts it; a folder that cannot be read is `UNKNOWN`. See [CPU](#cpu) for the level, the texts and the keys.

<!-- BEGIN generated: module:Disk -->
The used share of the file system of a folder as a meter, sampled on a thread of its own; optionally with a thin bar.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Label` | string | `"Disk"` | The name shown before the value; empty shows the value alone. |
| `Display` | string | `"TEXT"` | TEXT shows a level cue, the label and the value; BAR adds a thin bar. |
| `Warn_At` | number | `75` | The level WARNING starts at this value (in percent) and goes up. |
| `Critical_At` | number | `90` | The level CRITICAL starts at this value (in percent) and goes up. |
| `Interval` | number | `2` | Seconds between two readings (at least 0.5, default 2). |
| `Mount` | string | `"/"` | The folder whose file system is measured (default /). |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Disk -->

<!-- BEGIN generated: example-set:05-modules/meters -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
# The volume keys change the volume through the Audio module in the Bar; the on-screen display
# shows for a moment each time the volume or the mute changes, whatever changed it.
Settings {
    Appearance { Stylesheets: [Default] }
    Shortcuts {
        Volume_Up { Keys: "AudioRaiseVolume", Action: Call, Target: "Audio.step", delta: 5 }
        Volume_Down { Keys: "AudioLowerVolume", Action: Call, Target: "Audio.step", delta: -5 }
        Mute { Keys: "AudioMute", Action: Call, Target: "Audio.toggle_mute" }
    }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# Six resource meters in a Bar: the CPU as text, the memory with a thin bar, the disk of a folder
# with its own thresholds, the temperature of the processor and the speed of the network in both
# directions, and the graphics card. Each samples on a thread of its own every `Interval` seconds.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 40
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 12
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            CPU { }
                            Memory { Display: BAR, Warn_At: 70, Critical_At: 85 }
                            Disk { Mount: "/", Label: "Root", Interval: 30, Critical_At: 95 }
                            Temperature { Sensor: "k10temp", Warn_At: 80, Critical_At: 95 }
                            Network_Speed { Direction: BOTH, Max: 50000000 }
                            GPU { }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/meters -->

## Network_Speed

The speed of the network: the bytes a second received and sent, worked out from two reads of `/proc/net/dev`, shown in the unit that fits (`850 B/s`, `1.2 MB/s`). `Interface` names one interface; empty counts every physical one (an interface with a device behind it: not `lo`, bridges or tunnels). `Direction` is `DOWN` (default), `UP` or `BOTH` (`↓ 1.2 MB/s ↑ 30 KB/s`; the larger of the two fills the bar). `Max` is the speed, in bytes a second, at which a bar is full (default 100 MB/s, since a speed has no natural 100). A high speed is not bad, so there is **no level** unless you set `Warn_At` or `Critical_At` (bytes a second): both 0, the default, mean the item is always `OK`. The first reading, a counter that went down (a reset) and an interface that is not there give no value (an en dash); a sample is never negative. See [CPU](#cpu) for the texts, the announcements and the keys.

<!-- BEGIN generated: module:Network_Speed -->
The network speed as a meter: bytes a second received and sent, in the unit that fits (1.2 MB/s), from /proc/net/dev on a thread of its own; no level unless you set one.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Label` | string | `"Network"` | The name shown before the value; empty shows the value alone. |
| `Display` | string | `"TEXT"` | TEXT shows a level cue, the label and the value; BAR adds a thin bar. |
| `Interface` | string | `""` | The interface to count; empty is every physical one (not lo, bridges or tunnels). |
| `Direction` | string | `"DOWN"` | DOWN (received), UP (sent) or BOTH; the larger fills the bar. |
| `Max` | number | `100000000` | The speed, in bytes a second, at which a bar is full (default 100 MB/s). |
| `Warn_At` | number | `0` | The level WARNING starts at this speed (bytes a second); 0 and 0 mean no level. |
| `Critical_At` | number | `0` | The level CRITICAL starts at this speed (bytes a second); 0 and 0 mean no level. |
| `Interval` | number | `2` | Seconds between two readings (at least 0.5, default 2). |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Network_Speed -->

## Temperature

One temperature from the hardware monitor (`/sys/class/hwmon`) as a meter. `Sensor` is the **name** of the chip (`k10temp` for an AMD processor, `coretemp` for an Intel one, `nvme`, `amdgpu`...); the chip is found by that name each time the shell starts, because the `hwmonN` number changes between boots. Left empty it takes `k10temp`, then `coretemp`, then the first chip that has the channel. `Channel` is the number N of the `tempN_input` file (the tooltip names the channel's own label when it has one, and the chip). `Unit` is `C` (default) or `F`; `Warn_At`, `Critical_At`, `Min` and `Max` are in that unit, and the defaults (75, 90, 0 and 110) are degrees Celsius, so with `Unit: F` one you leave out is converted (167, 194, 32 and 230). A machine without the sensor gives no value (an en dash) and one warning in the log; the module reads a file any user can read and never runs a program. See [CPU](#cpu) for the level, the texts and the keys.

<!-- BEGIN generated: module:Temperature -->
One temperature as a meter: a sensor of the hardware monitor (hwmon, found by its name), in Celsius or Fahrenheit, with a level.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Label` | string | `"Temp"` | The name shown before the value; empty shows the value alone. |
| `Display` | string | `"TEXT"` | TEXT shows a level cue, the label and the value; BAR adds a thin bar. |
| `Sensor` | string | `""` | The name of the hwmon chip (k10temp, coretemp, nvme...); empty takes k10temp, then coretemp, then the first chip with the channel. |
| `Channel` | number | `1` | The N of the tempN_input file (default 1). |
| `Unit` | string | `"C"` | C or F; the levels and the bar are in this unit. |
| `Warn_At` | number | `75` | The level WARNING starts at this temperature (default 75 Celsius, 167 Fahrenheit). |
| `Critical_At` | number | `90` | The level CRITICAL starts at this temperature (default 90 Celsius, 194 Fahrenheit). |
| `Min` | number | `0` | The low end of the bar (default 0 Celsius, 32 Fahrenheit). |
| `Max` | number | `110` | The high end of the bar (default 110 Celsius, 230 Fahrenheit). |
| `Interval` | number | `2` | Seconds between two readings (at least 0.5, default 2). |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Temperature -->

## GPU

How busy the graphics card is, in percent, from the `gpu_busy_percent` file of an **AMD** card under `/sys/class/drm/cardN/device`. `Card` is the card's name (`card1`); empty takes the first card that has the file. A machine without that file (NVIDIA and Intel need a vendor interface, which is not built) gives no value, an en dash, and one warning in the log; the module reads a file any user can read and never runs a program. `Metric` is `BUSY`, the only one. See [CPU](#cpu) for the level, the texts and the keys.

<!-- BEGIN generated: module:GPU -->
How busy the graphics card is as a meter (AMD: gpu_busy_percent), sampled on a thread of its own; no value on a card without that file.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Label` | string | `"GPU"` | The name shown before the value; empty shows the value alone. |
| `Display` | string | `"TEXT"` | TEXT shows a level cue, the label and the value; BAR adds a thin bar. |
| `Card` | string | `""` | The card's name (card1); empty is the first card with a gpu_busy_percent file. |
| `Metric` | string | `"BUSY"` | BUSY, the only metric. |
| `Warn_At` | number | `75` | The level WARNING starts at this value (in percent) and goes up. |
| `Critical_At` | number | `90` | The level CRITICAL starts at this value (in percent) and goes up. |
| `Interval` | number | `2` | Seconds between two readings (at least 0.5, default 2). |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:GPU -->

## Meter_Face

The look the three meters share. It has no Python of its own and is not used on its own: the meters send it what to show.

<!-- BEGIN generated: module:Meter_Face -->
The look of the resource meters; it takes the values they send and is not used on its own.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Caption` | string | `""` | The label text. |
| `Display` | string | `"TEXT"` | TEXT or BAR. |
| `Value_Text` | string | `"\u2013"` | The value as shown (37 %, or an en dash). |
| `Fill` | number | `0` | How full the bar is, 0 to 1. |
| `Level` | string | `"UNKNOWN"` | OK, WARNING, CRITICAL or UNKNOWN. |
| `Warn_Mark` | number | `-1` | Where the warning tick sits on the bar, 0 to 1, or -1 for none. |
| `Critical_Mark` | number | `-1` | Where the critical tick sits on the bar, 0 to 1, or -1 for none. |
| `Spoken` | string | `""` | The accessible name of the meter. |
| `Hover` | string | `""` | The tooltip text, also the accessible description. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Meter_Face -->

<!-- BEGIN generated: example-set:05-modules/meters -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
# The volume keys change the volume through the Audio module in the Bar; the on-screen display
# shows for a moment each time the volume or the mute changes, whatever changed it.
Settings {
    Appearance { Stylesheets: [Default] }
    Shortcuts {
        Volume_Up { Keys: "AudioRaiseVolume", Action: Call, Target: "Audio.step", delta: 5 }
        Volume_Down { Keys: "AudioLowerVolume", Action: Call, Target: "Audio.step", delta: -5 }
        Mute { Keys: "AudioMute", Action: Call, Target: "Audio.toggle_mute" }
    }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# Six resource meters in a Bar: the CPU as text, the memory with a thin bar, the disk of a folder
# with its own thresholds, the temperature of the processor and the speed of the network in both
# directions, and the graphics card. Each samples on a thread of its own every `Interval` seconds.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 40
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 12
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            CPU { }
                            Memory { Display: BAR, Warn_At: 70, Critical_At: 85 }
                            Disk { Mount: "/", Label: "Root", Interval: 30, Critical_At: 95 }
                            Temperature { Sensor: "k10temp", Warn_At: 80, Critical_At: 95 }
                            Network_Speed { Direction: BOTH, Max: 50000000 }
                            GPU { }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/meters -->

## Calendar

The month of the Clock's calendar: the content of the Popup `Clock_Calendar`. It draws what the Clock sends and is not used on its own.

<!-- BEGIN generated: example-set:05-modules/clock-calendar -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
# The volume keys change the volume through the Audio module in the Bar; the on-screen display
# shows for a moment each time the volume or the mute changes, whatever changed it.
Settings {
    Appearance { Stylesheets: [Default] }
    Shortcuts {
        Volume_Up { Keys: "AudioRaiseVolume", Action: Call, Target: "Audio.step", delta: 5 }
        Volume_Down { Keys: "AudioLowerVolume", Action: Call, Target: "Audio.step", delta: -5 }
        Mute { Keys: "AudioMute", Action: Call, Target: "Audio.toggle_mute" }
    }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# A Clock with a calendar: a press on it opens the month (the Popup Clock_Calendar, which the shell
# provides). The week starts on Monday here and the week numbers are shown.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 40
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Clock { Calendar: true, Week_Start: MONDAY, Show_Week_Numbers: true }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/clock-calendar -->

<!-- BEGIN generated: module:Calendar -->
The month of the Clock's calendar: the content of the Popup the Clock opens.

This module has no params of its own.

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Calendar -->

## Tray

The system tray: one icon for each application that registers a StatusNotifierItem, with its tooltip. A click calls the application's `Activate`, a middle click and the wheel are passed on, and a secondary click opens the application's own menu, drawn by the shell. The shell is a **second tray host** beside Plasma's: it never starts a watcher and does not touch Plasma's tray, so the same icons can show in both; hide one of them if that bothers you. Icons come from the desktop's icon theme (the Settings portal's `icon-theme`), the item's own folder, or its picture. The menus are the Popups `Tray_Menu`, `Tray_Menu_2` and `Tray_Menu_3`, which the shell provides (a menu shows three levels and scrolls at 60 % of the output's height); write one of the same name to replace it. The module hides when there is no watcher or no item. **A click calls the real application and a menu entry runs in it.**

<!-- BEGIN generated: module:Tray -->
The system tray: one icon per StatusNotifier application, with its tooltip, clicks and menu; the shell is a second tray host beside Plasma's.

| Param | Type | Default | What it does |
|---|---|---|---|
| `icon_size` | number | `0` | The size of each icon in pixels; 0 is the density level's. |
| `show_passive` | boolean | `false` | Shows the items whose status is Passive. |
| `spacing` | number | `6` | The space between two items in pixels. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Tray.activate(id)` |  |
| `Tray.key(id)` | A key on a focused item: Menu, or Shift+F10, opens its menu (Keyboard Navigation). |
| `Tray.menu(id)` | The item's menu, drawn by the shell; `ContextMenu` when the item has none. |
| `Tray.scroll(id, delta?)` | One wheel step (`delta` +1 for a step down): `Scroll(delta, "vertical")` in Qt's units, up positive. |
| `Tray.secondary(id)` |  |

<!-- END generated: module:Tray -->

<!-- BEGIN generated: example-set:05-modules/tray -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 16
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Tray { icon_size: 18, spacing: 6 }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/tray -->

### Tray_Item

The Tray draws each icon with `Tray_Item`; you do not use it yourself.

<!-- BEGIN generated: module:Tray_Item -->
One icon of the Tray, with a tooltip.

| Param | Type | Default | What it does |
|---|---|---|---|
| `icon` | icon | `""` | The icon: an SVG document or pixels the shell holds (the Tray sends it). |
| `size` | number | `0` | The icon's size in pixels; 0 is the density level's. |
| `tooltip_title` | string | `""` | The first line of the tooltip. |
| `tooltip_text` | string | `""` | The second line of the tooltip; empty shows none. |
| `label` | string | `""` | The name assistive technology reads aloud. |
| `description` | string | `""` | The description assistive technology reads after the name. |
| `attention` | boolean | `false` | The item needs attention: the block takes the :selected look. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Tray_Item -->

### Tray_Menu

Each level of a tray item's menu is drawn with `Tray_Menu`, as the content of the Popups `Tray_Menu`, `Tray_Menu_2` and `Tray_Menu_3` that the shell provides; you use it only to replace one of them.

<!-- BEGIN generated: module:Tray_Menu -->
The content of the Popups that draw a tray item's menu, one level of it.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Level` | number | `1` | 1 is the menu itself; 2 and 3 are the submenus of the row that opened the Popup. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Tray_Menu.pick(id, service, path, submenu?)` | A row was clicked: tell the application (`Event` with `clicked`); the menu closes. A row that opens a submenu (`submenu` is its Popup) is only opened by the click. |

<!-- END generated: module:Tray_Menu -->

## Notes

A quick note: a Bar button that opens a small Popup with one editor and a status line. You type, and click away: nothing is lost whichever way the Popup closes. The text is **one plain-text file**, `notes.txt` in the shell's data folder (`$XDG_DATA_HOME/tesserae-shell/`, by default `~/.local/share/tesserae-shell/`), read at start and written `Autosave_Ms` after the last change (and once more when the shell stops), with a temporary file and a rename so a note is never half written. Every `Notes` in the shell shows the same note.

The status line reads `Saved`, `Saving` or, when the file cannot be written, `Not saved` (the text stays in the editor, the log has one warning, and the next change tries again). To assistive technology the Popup is a dialog named by `Title`, which is not drawn. The Popup is `Notes_Popup`, which the shell provides (see [Popup](surfaces.md#popup)); write one of the same name to change its size or look.

<!-- BEGIN generated: module:Notes -->
A quick note: a Bar button that opens a Popup with one editor, saved by itself to a plain-text file.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Title` | string | `"Notes"` | The accessible name of the button and of the Popup. |
| `Icon` | icon | `"mdi:note-text-outline"` | The icon of the button. |
| `Placeholder` | string | `"Write a note"` | The text shown while the editor is empty. |
| `Autosave_Ms` | number | `1000` | Milliseconds of quiet after the last change before the file is written. |
| `Max_Length` | number | `0` | The most characters the editor takes; 0 is no limit. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Notes.edit(text)` | The editor's text changed: remember it and write it `Autosave_Ms` after the last change. |
| `Notes.toggle()` |  |

<!-- END generated: module:Notes -->

<!-- BEGIN generated: example-set:05-modules/notes -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
# The volume keys change the volume through the Audio module in the Bar; the on-screen display
# shows for a moment each time the volume or the mute changes, whatever changed it.
Settings {
    Appearance { Stylesheets: [Default] }
    Shortcuts {
        Volume_Up { Keys: "AudioRaiseVolume", Action: Call, Target: "Audio.step", delta: 5 }
        Volume_Down { Keys: "AudioLowerVolume", Action: Call, Target: "Audio.step", delta: -5 }
        Mute { Keys: "AudioMute", Action: Call, Target: "Audio.toggle_mute" }
    }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# A Notes button in the Bar. It opens the Popup Notes_Popup, which the shell provides; the text is
# saved by itself to ~/.local/share/tesserae-shell/notes.txt.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 40
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Notes { Title: "Quick notes", Placeholder: "Write a note", Autosave_Ms: 800 }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/notes -->

## Notes_Editor

The content of the Notes Popup (the editor over its status line). It reads the Popup's data and is not used on its own.

<!-- BEGIN generated: module:Notes_Editor -->
The content of the Notes Popup: an editor over a status line.

This module has no params of its own.

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Notes_Editor -->

## Notification_Mirror

A button with the number of unread notifications that opens a list of what the desktop notified: for each entry the application, the summary, the body as plain text, the time, a mark for a critical one, and a button that removes it from the list. Opening the list counts everything as read; **Clear all** empties it.

It only **reads**. The shell does not own `org.freedesktop.Notifications` (Plasma's `plasmashell` does) and does not replace it, so the mirror shows what was sent and Plasma decided about; it cannot stop a popup, so there is **no Do Not Disturb** here (Plasma's own state, `Inhibited`, shows in the tooltip), and it gives no actions or inline replies. A notification sent before the shell started is not in the list, and the list lives in memory only: nothing is written to disk. Removing an entry also asks the server to close it (`CloseNotification`, a call any program may make) so its popup goes; Clear all calls nothing.

The source is a read-only D-Bus monitor of the session bus (`org.freedesktop.DBus.Monitoring`), on a connection of its own that cannot send, with match rules that name only the notification traffic: the calls to `Notify`, the notification server's replies (they carry each notification's number) and its `NotificationClosed` signals. If the daemon refuses, or no server owns the name, the monitor does not start, says so in the tooltip and in the log, and never opens one without those rules. When the server restarts, the monitor is made again. The body is shown as plain text: tags are dropped, an image is never drawn, and the text is cut at 2000 characters. `Show_Body: false` keeps and shows only the application and the summary. A new notification is said aloud only while Plasma shows no popups (its `Inhibited` is true), a critical one assertively.

<!-- BEGIN generated: module:Notification_Mirror -->
A button with the unread count that opens a list of the desktop's notifications, read only (no Do Not Disturb: the shell does not own the notification service).

| Param | Type | Default | What it does |
|---|---|---|---|
| `Max_Entries` | number | `50` | The most entries kept, 1 to 500; older ones drop. |
| `Show_Body` | boolean | `true` | False keeps only the app and the summary: the body is not stored or shown. |
| `Ignore_Apps` | string | `""` | App names as the sender writes them, comma separated, matched exactly; their notifications are not listed or counted. |
| `Icon` | icon | `"mdi:bell-outline"` | The icon of the button. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Notification_Mirror.clear()` | Empty the shell's list; nothing is called. |
| `Notification_Mirror.dismiss(key)` | Remove one entry from the shell's list (and close it on the server when it is known). |
| `Notification_Mirror.mark_read()` | Count everything as read. |
| `Notification_Mirror.open()` | Open the list (or close it when it is open): everything in it counts as read. |

<!-- END generated: module:Notification_Mirror -->

## Notification_Mirror_List

The content of the menu's Popup `Notification_Mirror_Popup`, which the shell provides: the entries and their buttons. It is a layout only; the `Notification_Mirror` that opened it keeps the state and does the work. You do not write it.

<!-- BEGIN generated: module:Notification_Mirror_List -->
The content of the Notification_Mirror Popup: the entries and their dismiss buttons.

This module has no params of its own.

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Notification_Mirror_List -->

<!-- BEGIN generated: example-set:05-modules/notification-mirror -->
File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# A bell with the number of unread notifications. A press opens the list (everything in it counts
# as read), each entry has a button that removes it from the shell's list, and "Clear all" empties
# it. The second one keeps no message text and leaves out two noisy applications.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 40
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 12
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Notification_Mirror { Max_Entries: 100 }
                            Notification_Mirror { Show_Body: false, Ignore_Apps: "Spotify, KDE Connect" }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/notification-mirror -->

## Processes

A button that opens the Popup `Processes_Popup`, which the shell provides, with the busiest processes: the name, the CPU share and the memory (the resident size, in kB, MB or GB) of each. `Count` rows (8 by default, 1 to 20) are ordered by `Sort`: `CPU` (the default) or `Memory`. `Scope: User` (the default) lists your own processes only; `Scope: All` lists every user's, and the End button is offered on your own rows only.

The list is read from `/proc` (`stat`, `statm` and the owner of each folder; no command line, environment or open file is read, and no command is run), once a second **only while the popup is open**. With the popup closed nothing runs and nothing is read. The CPU share is the change between two reads as a share of one core (a process on several cores shows over 100); the first paint has no earlier read, shows a dash for the CPU and is ordered by memory.

**The popup.** Each row has the name, the CPU share and the memory, the numbers in right-aligned columns of a fixed least width that never shrink; a long name is cut with an ellipsis. The share is written `0.7 %`, `7.3 %`, `37 %`, `412 %` (one decimal below 10). The rows are highest first by `Sort` (ties by memory, then the lower PID), and a header line, "Process", "CPU", "Memory", marks the column the list is ordered by with a ▼: "Memory" in the first second after opening, when no share is known yet. `Show_Cpu: false` removes the CPU column and `Show_Header: false` the header.

**Ending a process.** The End button of a row asks first, in the popup: "End *name* (PID *n*)?", with Cancel before the button that does it. Yes sends one `SIGTERM` to that PID and nothing else: the pidfd of the PID is opened, then the process is read again, and the signal goes out only if its name and start time are still the ones listed and it is yours. The answer is told on screen and aloud ("Asked to end; it may take a moment", "It already ended", "That is a different process now"). A process that ignores `SIGTERM` stays; the module never sends `SIGKILL`, never repeats the signal, and never ends by a name, a pattern or a group. It also refuses PID 1, the shell's own process and its parent, and your user service manager. Ending needs Linux 5.3 or later (`pidfd_open`); without it the list works and End is hidden. The question goes back to the list after `Confirm_Timeout` seconds (10 by default; 0 is never), and closing the popup cancels it.

**Privacy.** A process name can name a document or a project. It is shown in the popup and in the question and is never written to the log, a file, `status` or `actions`; a log line holds a PID only, and only for a refused end. The module declares `Capabilities { Files: ["/proc"] }`; it starts no process.

<!-- BEGIN generated: module:Processes -->
A button that opens a popup of the busiest processes by CPU or memory, read from /proc, with an End button that asks first and then sends one SIGTERM to that PID.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Count` | number | `8` | How many processes are listed, 1 to 20. |
| `Sort` | string | `"CPU"` | CPU or Memory: what the list is ordered by. |
| `Show_Cpu` | boolean | `true` | The CPU share column. |
| `Show_Header` | boolean | `true` | The header line, with a mark on the column the list is ordered by. |
| `Scope` | string | `"User"` | User lists your own processes; All lists every user's (End is offered on yours only). |
| `Icon` | icon | `"mdi:chart-box-outline"` | The glyph of the button. |
| `Confirm_Timeout` | number | `10` | Seconds before the question goes back to the list; 0 is never. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Processes.cancel()` | No: back to the list. |
| `Processes.close()` | Close the list. |
| `Processes.confirm()` | Yes, ask that process to end (one SIGTERM, if it is still the one listed). |
| `Processes.end(pid)` | Ask whether to end the process with this PID (a row of the list). |
| `Processes.open()` | Open the list of processes (or close it when it is open). |

<!-- END generated: module:Processes -->

<!-- BEGIN generated: example-set:05-modules/processes -->
File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# The busiest processes by memory, in a popup the button opens, with an End button on each of your
# own rows that asks first. Count is the number of rows; Sort is CPU or Memory.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 40
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 12
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Processes { Sort: Memory, Count: 10 }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/processes -->

## Processes_List

The content of the Popup `Processes_Popup`, which the shell provides: the rows, or the question before one is ended. It is a layout only; the `Processes` module that opened it keeps the state. You do not write it.

<!-- BEGIN generated: module:Processes_List -->
The content of the Processes Popup: the rows, or the question before one is ended.

This module has no params of its own.

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Processes_List -->

## Peripherals

The battery of wireless devices that UPower knows: mouse, keyboard, headset, headphones, gamepad and the like. The Bar shows the icon of the lowest one with its percentage; a press opens the Popup `Peripherals_Popup`, which the shell provides, with every shown device: its kind icon, name, percentage and a state word (Charging, Discharging, Full). The laptop's own battery and line power are never listed (that is [Battery](#battery)). It is not there, and takes no room, when UPower is not on the bus or no device matches; the bus is asked whether UPower has an owner first, so nothing is started.

`Only_Low` shows a device only while its charge is at or below `Threshold` (20 by default) or UPower warns about it; `Hide_Charging` hides a device that is charging or full (UPower has no "wired" property, so this is the nearest thing). A low charge is told by the number and the word, never by color alone. Devices are sorted by charge, lowest first, an unknown charge last. The module only reads: it pairs, connects and changes nothing, and it does not notify (the desktop does that).

**Privacy.** A device's name is shown on the Bar and in the list but is never written to the log, a file or an error text; the log holds a kind and a short id only. `status` and `actions` list no device name. There is no timer: a change comes from UPower's own signals. This needs a real wireless device to see anything.

<!-- BEGIN generated: module:Peripherals -->
The battery of wireless devices UPower knows (mouse, keyboard, headset, gamepad): the lowest one on the Bar, every one in a list when pressed.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Only_Low` | boolean | `false` | Show a device only while its charge is at or below Threshold (or UPower warns). |
| `Threshold` | number | `20` | The percent at or below which a device is low, 1 to 99. |
| `Hide_Charging` | boolean | `false` | Hide a device that is charging or full (UPower has no wired property). |
| `Show_Percent` | boolean | `true` | The number next to the icon. |
| `Announce` | boolean | `false` | Say a device becoming low aloud, politely. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Peripherals.close()` | Close the list. |
| `Peripherals.open()` | Open the list of devices (or close it when it is open). |

<!-- END generated: module:Peripherals -->

<!-- BEGIN generated: example-set:05-modules/peripherals -->
File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# The battery of wireless devices (mouse, keyboard, headset ...): the lowest one on the Bar, every
# one in a list when pressed. Only_Low shows a device only while it is low. It is not on the Bar
# when UPower has no such device.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 40
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 12
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Peripherals { Only_Low: true, Threshold: 25 }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/peripherals -->

## Peripherals_List

The content of the Popup `Peripherals_Popup`, which the shell provides: one row for each device. It is a layout only; the `Peripherals` module that opened it keeps the state. You do not write it.

<!-- BEGIN generated: module:Peripherals_List -->
The content of the Peripherals Popup: one row for each device.

This module has no params of its own.

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Peripherals_List -->

## Power_Menu

A button that opens a menu of session and power actions: **Lock**, **Log out**, **Suspend**, **Hibernate**, **Restart** and **Shut down**. The shell asks systemd-logind what the machine can do when the menu opens and offers only that: Hibernate is there only where logind answers for it, and an action logind cannot do is left out even when you list it. The ones that end the session or the machine (`Confirm`, by default Log out, Hibernate, Restart and Shut down) ask first, in the menu itself: a question with **Cancel** first and the action's name second, going back to the list after `Confirm_Timeout` seconds (0 is never). Escape in the question returns to the list; Escape in the list closes the menu.

**Restart into the firmware setup.** `Reboot_To_Firmware` is not in the default `Actions`: add it by name (`Actions: "Lock, Restart, Reboot_To_Firmware"`). It is listed only when logind says the machine can do it, and it always asks first ("Restart into the firmware setup?"), whatever `Confirm` says. After you confirm, the shell asks logind to arm the firmware flag and then to restart; if the restart fails or is denied it clears the flag again, so the machine does not enter the firmware setup at some later boot. A confirmation that times out arms nothing.

Lock asks logind to lock your session (the same as `loginctl lock-session`), so the desktop's own lock screen shows. Log out on a KDE session (`XDG_CURRENT_DESKTOP` has KDE) goes through KDE's own logout so the session saves its state, and otherwise ends the session with logind (`loginctl terminate-session`). The others call logind with `interactive` on, so polkit may ask you. A failed call returns to the list with the reason, said aloud once. `Actions` and `Confirm` are comma separated lists of names (`"Lock, Shut_Down"`); an unknown name is an error at load. Linux with systemd and logind only.

<!-- BEGIN generated: module:Power_Menu -->
A button that opens a menu of session and power actions (lock, log out, suspend, hibernate, restart, shut down) that the machine can do, asking first for the ones that end the session or the machine.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Actions` | string | `"Lock, Log_Out, Suspend, Hibernate, Restart, Shut_Down"` | The actions and their order, comma separated: Lock, Log_Out, Suspend, Hibernate, Restart, Shut_Down, and Reboot_To_Firmware (not in the default: add it by name; it always asks first). One the machine cannot do (logind says so) is left out. |
| `Confirm` | string | `"Log_Out, Hibernate, Restart, Shut_Down"` | The actions that ask first, comma separated. |
| `Confirm_Timeout` | number | `10` | Seconds before a question goes back to the list, 0 to 120; 0 is never. |
| `Icon` | icon | `"mdi:power"` | The icon of the button. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Power_Menu.cancel()` | No: back to the list. |
| `Power_Menu.choose(id)` | An entry of the menu: runs it, or asks first for the ones that confirm. |
| `Power_Menu.confirm()` | Yes, do the action that asked. |
| `Power_Menu.open()` | Open the menu (or close it when it is open). |

<!-- END generated: module:Power_Menu -->

## Power_Menu_List

The content of the menu's Popup `Power_Menu_Popup`, which the shell provides: the list of actions, or the question of the one that asks first. It is a layout only; the `Power_Menu` that opened it keeps the state and does the work. You do not write it.

<!-- BEGIN generated: module:Power_Menu_List -->
The content of the Power_Menu Popup: the actions, or the question of one.

This module has no params of its own.

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Power_Menu_List -->

<!-- BEGIN generated: example-set:05-modules/power-menu -->
File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# Two Power_Menus: the full one (Hibernate shows only where the machine can do it) and a short one
# with only Lock and Shut down, where Shut down asks first. The shell asks systemd-logind what the
# machine can do when the menu opens, and offers only that.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 40
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 12
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Power_Menu { Actions: "Lock, Shut_Down", Confirm: "Shut_Down", Confirm_Timeout: 5 }
                            Power_Menu { }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/power-menu -->

## Bluetooth

A button for Bluetooth on Linux (BlueZ, on the system bus). Its glyph tells the state with a shape of its own: off (also when the adapter is blocked by rfkill), on, connected, and connected with the battery level of the first connected device that reports one (`battery-NN-bluetooth`, an alert glyph under 10 percent). Press it for a popup with the adapter switch and the devices you already **paired**: each has Connect, Disconnect, or Cancel while it connects, and a line of state (`Connected, 80 %`, `Connecting`, `Not connected`, or `Could not connect`). Devices are listed by name; one with no name is left out unless `Show_Unnamed`. With `Show_Battery` false the battery interface is not read at all.

The module is a front: it pairs, scans, removes and renames nothing, and registers no pairing agent (the desktop's own asks for a PIN). A button in the popup starts the system's Bluetooth settings (`Settings_App`, a desktop entry id; empty is no button, and it is not shown when no such application exists). With no BlueZ on the bus or no adapter the module is not there and takes no room in the Bar; it shows by itself when an adapter appears. It never calls BlueZ until BlueZ is on the bus, so it does not start the service. Everything follows BlueZ's signals; there is no timer and no polling. Names and addresses stay in memory and out of the log. A switch applies at once and shows the asked position until BlueZ answers; a refusal puts it back with `Could not turn on` or `Could not turn off`. With several adapters the first by path is used. The list of devices is one Tab stop: Up, Down, Home and End move the marked row (a `›` before its icon), a letter typed jumps to the next name that starts with it (letters typed within a second make one search), and Enter does what the row's button does (Connect, Disconnect, or Cancel while it connects); the row buttons are for the pointer and are no Tab stops. Actions: `open`, `close`, `set_power`, `connect`, `disconnect`, `open_settings` and `key`; the ones that take a device accept only a device BlueZ listed.

<!-- BEGIN generated: module:Bluetooth -->
A button for Bluetooth (BlueZ): its glyph shows off, blocked, on or connected (with a battery level); the popup switches the adapter and connects or disconnects paired devices. Absent, with no room, when there is no adapter.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Show_Battery` | boolean | `true` | Show the battery level of connected devices; false does not read the battery at all. |
| `Show_Unnamed` | boolean | `false` | List paired devices that have no name. |
| `Icon` | icon | `"mdi:bluetooth"` | The glyph of the On state; the other states keep their own. |
| `Settings_App` | string | `"kcm_bluetooth"` | The desktop entry the settings button starts; empty is no button. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Bluetooth.close()` | Close the popup. |
| `Bluetooth.connect(id)` | Connect a paired device the popup lists. |
| `Bluetooth.disconnect(id)` | Disconnect a device, or cancel a connect that is running. |
| `Bluetooth.key(key, ctrl?, alt?, meta?)` | A key on the list of devices: Up, Down, Home, End, a letter, Enter. |
| `Bluetooth.open()` | Open the popup (or close it when it is open). |
| `Bluetooth.open_settings()` | Start the system's Bluetooth settings. |
| `Bluetooth.set_power(on)` | Switch the adapter on or off. |

<!-- END generated: module:Bluetooth -->

<!-- BEGIN generated: example-set:05-modules/bluetooth -->
File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# A Bluetooth button. It is not on the Bar (and takes no room) on a machine with no adapter, and
# shows by itself when one appears. Press it to switch the adapter and to connect or disconnect the
# devices you paired in the system settings.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 40
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 12
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Bluetooth { }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/bluetooth -->

## Bluetooth_List

The content of the Popup `Bluetooth_Popup`, which the shell provides: the switch, the reason or error line, the paired devices and the settings button. It is a layout only; the `Bluetooth` that opened it keeps the state and does the work. You do not write it.

<!-- BEGIN generated: module:Bluetooth_List -->
The content of the Bluetooth Popup: the switch, the paired devices and the settings button.

This module has no params of its own.

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Bluetooth_List -->





## Audio_Mixer

A button that opens a mixer popup (from the keyboard: Up and Down move between the stream and input rows, Left and Right change a slider, Enter or Space presses a button, Escape closes): the default output with a slider and a mute button, then **one row for each application that is playing sound** (the application's name, a slider and percent, a mute button, and a button that lists the outputs to move that stream to), then the **input devices** (name, slider, mute, and a radio mark for the default input; a monitor is not an input). A mute shows a different icon, never color alone. It uses the shell's own client of the sound server (`pipewire-pulse` or PulseAudio), no D-Bus, and works with the same server Plasma's volume applet uses: both may change the same streams.

**The values shown follow the server's events**, never the module's own calls. A drag sends at most 20 sets a second per slider and the value on release. A move changes only that stream's output, not the default output. The playing streams are followed **only while the popup is open** (or `Show_Count` is on, which adds a number next to the button); with the popup closed and no count the module holds no subscription for them and its idle cost is nothing. The shell's own streams are not listed, a stream with no application name is "Unnamed stream", and more than 50 streams show the first 50 and "and N more".

**Privacy:** a stream's own name (`media`) is often a track or page title. It is shown only in this popup and only with `Show_Media` (default false), and it is never logged, announced or sent anywhere. No stream data is kept after the popup closes and nothing is written to disk. Only the ids the last list showed are ever sent back to the server. A failed set shows an error and is announced assertively; the row keeps the server's last value. If the server goes away the popup closes and the lists are read again on reconnect. Without a sound server the button is not there and takes no room. Every use of the module shares one state and takes its params (`Show_Media`, `Show_Inputs`, `Step`) from the first use. A popup closed by a click elsewhere or by Escape ends the stream subscription at the next server event (there is no popup-closed callback yet), so until then the list is still held in memory. Names and titles are cut at 200 characters and at most 20 inputs and outputs are listed. Not built: the application's icon from the icon theme (rows have no icon yet), balance and channel controls, and volumes above 100 %.

<!-- BEGIN generated: module:Audio_Mixer -->
A button that opens a mixer: a volume row for each application playing sound (mute, move to another output), the input devices and the default output. Never logs a stream's title.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Icon` | icon | `"mdi:tune-vertical"` | The glyph of the button. |
| `Show_Media` | boolean | `false` | Show each stream's own name (a track or page title) under the application's name. |
| `Show_Inputs` | boolean | `true` | The inputs section of the popup. |
| `Show_Count` | boolean | `false` | A number of playing streams next to the button (follows the streams while on). |
| `Step` | number | `5` | Percent per key or wheel step on a slider, 1 to 25. |
| `Announce` | boolean | `false` | Say a stream starting or stopping aloud, politely, at most once a second. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Audio_Mixer.close()` | Close the popup. |
| `Audio_Mixer.move_stream(id, output)` | Move a listed stream to an output; the default output does not change. |
| `Audio_Mixer.open()` | Open the mixer popup (or close it when it is open). |
| `Audio_Mixer.set_default_input(id)` | Make a listed input device the default input. |
| `Audio_Mixer.set_input_volume(id, percent, final?)` | Set the volume of a listed input device, 0 to 100. |
| `Audio_Mixer.set_output_volume(percent, final?)` | Set the volume of the default output (as the Audio module does). |
| `Audio_Mixer.set_stream_volume(id, percent, final?)` | Set the volume of a listed stream, 0 to 100. |
| `Audio_Mixer.show_move(id)` | Show or hide the list of outputs a stream can be moved to. |
| `Audio_Mixer.toggle()` | Open the mixer popup, or close it when it is open. |
| `Audio_Mixer.toggle_input_mute(id)` | Mute or unmute a listed input device. |
| `Audio_Mixer.toggle_output_mute()` | Mute or unmute the default output. |
| `Audio_Mixer.toggle_stream_mute(id)` | Mute or unmute a listed stream. |

<!-- END generated: module:Audio_Mixer -->

<!-- BEGIN generated: example-set:05-modules/audio-mixer -->
File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# An audio mixer button: it opens one volume row for each application that is playing sound,
# the inputs and the default output. Stream titles are not shown unless `Show_Media` is on.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 40
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 12
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Audio_Mixer { Show_Count: true }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/audio-mixer -->

## Audio_Mixer_Panel

The content of the Popup `Audio_Mixer_Popup`, which the shell provides: the output, the stream rows and the inputs.

<!-- BEGIN generated: module:Audio_Mixer_Panel -->
The content of the Audio_Mixer Popup: the output, the streams and the inputs.

This module has no params of its own.

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Audio_Mixer_Panel -->

## Brightness

A button for the screen brightness. Its icon is a sun in three steps (one third each, as the Brightness OSD), `Show_Percent` adds the number, the **wheel** steps the level by `Step` percent (a step up of the wheel brightens), and a press opens a popup with a slider (`Slider`). It follows PowerDevil's brightness control on the session bus, the same source as the [Brightness_OSD](#brightness_osd) and the [Quick_Settings](#quick_settings) slider, so the brightness keys, Plasma's own applet and this button always agree.

**The shown level changes only when PowerDevil reports it**, never from the module's own call. The module never sets a level below `Minimum` percent (default 5), so a scroll or a drag cannot turn the screen fully dark (`Minimum: 0` turns this guard off). A slider drag sends at most 20 sets a second and the final value on release. `Silent` (default true) uses `setBrightnessSilent` so Plasma's own on-screen card stays quiet and the shell's OSD can show its own. A step (wheel or key) moves the screen by at least one of its own levels, so a screen with few levels still moves; nothing is sent when it is already at the floor or the maximum. A failed set shows an error, is said assertively, and the level is read again and shown, on the popup slider's handle too. `Announce` says the level politely, at most once a second. Idle there is no timer and no polling. The bus is asked who owns PowerDevil's name first, so nothing is started. Not built yet: brightness of external monitors over DDC.

**Without PowerDevil** (a laptop on a wlroots compositor, say) and with `Fallback` true, the button reads the kernel's backlight folder (`/sys/class/backlight/<device>/`) and sets the level through logind (`SetBrightness` on your own session; no root and no file is written by the shell). Of several devices the `firmware` one is used, else `platform`, else `raw`. **Nothing watches the folder and nothing polls**, so after a hardware brightness key the button can be behind until you open the popup or scroll: the level is read when the shell starts using logind, when the popup opens, before each step and after each change the button makes (at the end of a drag only). A refused change says "Not allowed to change the brightness". `Silent` has no effect here. With `Fallback` false, no backlight device, or no logind, the button is not there and takes no room, with one warning that names the reason. With PowerDevil present none of this runs.

<!-- BEGIN generated: module:Brightness -->
A button for the screen brightness: a sun icon in three steps, a wheel to step it and a popup with a slider. Never sets a level below Minimum.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Show_Percent` | boolean | `false` | The number next to the icon. |
| `Slider` | boolean | `true` | A press opens a popup with a slider. |
| `Step` | number | `5` | Percent per wheel step, 1 to 25. |
| `Minimum` | number | `5` | The lowest level the module sets, 0 to 50 percent; 0 turns the not-fully-dark guard off. |
| `Silent` | boolean | `true` | Use setBrightnessSilent so Plasma's own OSD stays quiet. |
| `Fallback` | boolean | `true` | Reserved: use logind when PowerDevil is absent (not built yet). |
| `Icon` | icon | `""` | A glyph instead of the three suns; empty keeps them. |
| `Announce` | boolean | `false` | Say the level aloud, politely, at most once a second. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Brightness.close()` | Close the popup. |
| `Brightness.open()` | Open the slider popup (or close it when it is open). |
| `Brightness.scroll(delta?)` | The wheel over the button: a step down of the wheel lowers the brightness. |
| `Brightness.set_percent(percent, final?)` | Ask for a brightness level, never below `Minimum`; the display follows the desktop. |
| `Brightness.step(delta)` | Raise (delta above 0) or lower (below 0) the brightness by `Step` percent. |

<!-- END generated: module:Brightness -->

<!-- BEGIN generated: example-set:05-modules/brightness -->
File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# A brightness button: a sun icon (and the percent), a wheel to step the brightness and a popup
# slider. It follows PowerDevil, so the brightness keys and Plasma's applet agree with it. It is not
# on the Bar without PowerDevil.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 40
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 12
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Brightness { Show_Percent: true, Step: 10 }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/brightness -->

## Brightness_Panel

The content of the Popup `Brightness_Popup`, which the shell provides: the slider and the percent.

<!-- BEGIN generated: module:Brightness_Panel -->
The content of the Brightness Popup: the slider and the percent.

This module has no params of its own.

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Brightness_Panel -->

## Keyboard_Layout

A button that shows the active keyboard layout as a short code ("US", "DE"; `Show_Variant` adds the variant, `Case` is `Upper`, `Lower` or `Keep`). Press it to switch to the next layout, or with `Menu` to open a list of the layouts (long name and code, the active one marked with a check and "active" in its accessible name) and choose one. The wheel over the button switches to the next or previous layout (`Scroll`). It is a front for KWin's keyboard layouts interface (`org.kde.keyboard`, on the session bus): the layouts are configured in the system settings, and Plasma's own indicator follows the same signal.

**The label changes only when the desktop reports `layoutChanged`**, never from the return of a call, so it cannot disagree with the compositor and a keyboard shortcut is seen too. `layoutListChanged` and a restart of KWin read the list again; an index outside the list triggers one re-read, then shows an error. With one layout the module is hidden (`Hide_When_Single`, default true) or a plain label with no action; without the service it is not there and takes no room, and the bus is asked first whether anybody owns the name, so nothing is started. A failed call, or `setLayout` answering false, shows an error and is said assertively; `Announce` says a change politely. Idle there is no timer, no frame and no traffic. Not built: adding or reordering layouts (the system settings own them), per-window layouts and an on-screen layout card.

<!-- BEGIN generated: module:Keyboard_Layout -->
A button that shows the active keyboard layout as a short code and switches to the next one, or opens a list to choose one (KWin's keyboard layouts).

| Param | Type | Default | What it does |
|---|---|---|---|
| `Case` | string | `"Upper"` | Upper, Lower or Keep: the case of the short code. |
| `Show_Variant` | boolean | `false` | Add the variant to the code. |
| `Menu` | boolean | `false` | A press opens a list of the layouts instead of switching to the next. |
| `Scroll` | boolean | `true` | The wheel over the button switches the layout. |
| `Hide_When_Single` | boolean | `true` | Hide the module when there is only one layout. |
| `Announce` | boolean | `false` | Say a layout change aloud, politely; a failure is always said. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Keyboard_Layout.activate()` | A press: open the menu (with `Menu`) or switch to the next layout. |
| `Keyboard_Layout.choose(index)` | Switch to the layout at this place of the list. |
| `Keyboard_Layout.close()` | Close the list. |
| `Keyboard_Layout.next()` | Switch to the next layout; the label follows when the desktop says it changed. |
| `Keyboard_Layout.open()` | Open the list of layouts. |
| `Keyboard_Layout.previous()` | Switch to the previous layout. |
| `Keyboard_Layout.scroll(delta?)` | The wheel over the button: next for a step down, previous for a step up (`Scroll`). |

<!-- END generated: module:Keyboard_Layout -->

<!-- BEGIN generated: example-set:05-modules/keyboard-layout -->
File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# A keyboard layout button: it shows the active layout ("US") and switches to the next one when
# pressed; with `Menu` it opens a list instead. It is not on the Bar with a single layout.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 40
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 12
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Keyboard_Layout { Show_Variant: true, Menu: true }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/keyboard-layout -->

## Keyboard_Layout_List

The content of the Popup `Keyboard_Layout_Popup`, which the shell provides: the layouts to choose from.

<!-- BEGIN generated: module:Keyboard_Layout_List -->
The content of the Keyboard_Layout Popup: the layouts to choose from.

This module has no params of its own.

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Keyboard_Layout_List -->

## Keep_Awake

A button that keeps the screen from blanking or locking and the machine from sleeping while it is on. It asks the desktop's own inhibit interfaces on the session bus, the same calls a video player makes: KWin's `org.freedesktop.ScreenSaver` for the screen and powerdevil's `org.freedesktop.PowerManagement.Inhibit` for sleep (`Mode`: `Screen`, `Sleep` or `Both`), and holds the cookie each returns. The desktop drops an inhibit when the shell leaves the bus, so a stop or a crash cannot leave the machine awake; the module also gives each cookie back on `off` and on stop, and only ever with a cookie it was just given. It is **off at every start** (nothing is saved); a startup script can call `on`.

With `Duration` above 0 (minutes, up to 1440) it turns itself off after that time, shows the time left next to the glyph (`Show_Remaining`), ticks once a second only while it runs, and says "Keep awake ended" once. With `Both` and one interface missing it takes the one that exists (`partial`); with none of them on the bus the button is not there and takes no room. If an `Inhibit` call fails or does not answer in 5 seconds the module stays off, shows the failure and says it assertively; with `Both`, a failed second call gives the first back. When the desktop service restarts while on, the cookie is gone: the module goes off and says "Keep Awake was released by the desktop". A small dot shows that *another* application inhibits sleep (informational): the module reads `HasInhibit` at the start and follows `HasInhibitChanged`, leaves out its own cookie, and shows nothing in `Screen` mode. If one of the held parts goes away (the desktop service restarts) with `Both`, the whole thing ends and says so, rather than staying half on. Every use of the module shares one state, so one `Keep_Awake` in the shell is enough; a second use that asks for another `Mode` or `Duration` is told in the log, and the first use's values are used. A cookie that arrives after you pressed off, or after the shell stopped, is given back at once. `Announce` says on and off politely; the state is also in the button's accessible name ("Keep awake, on, 59:12 left") and the glyph changes shape, so it is never color alone. An unknown `Mode` or a `Duration` out of range is an error when the file is read. Not built: the logind inhibitor (it needs a file descriptor) and a list of durations.

<!-- BEGIN generated: module:Keep_Awake -->
A button that keeps the screen from blanking or locking and the machine from sleeping while it is on, optionally for a set time. Off at every start.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Mode` | string | `"Both"` | What to keep awake: Screen, Sleep or Both. |
| `Duration` | number | `0` | Minutes until it turns itself off, 1 to 1440; 0 is until turned off. |
| `Icon_Off` | icon | `"mdi:coffee-off-outline"` | The glyph while off. |
| `Icon_On` | icon | `"mdi:coffee"` | The glyph while on. |
| `Show_Remaining` | boolean | `true` | Show the time left next to the glyph while timed. |
| `Announce` | boolean | `false` | Say a change aloud, politely; a failure is always said. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Keep_Awake.off()` | Turn Keep Awake off; nothing when it is off. |
| `Keep_Awake.on()` | Turn Keep Awake on; nothing when it is on. |
| `Keep_Awake.toggle()` | Turn Keep Awake on (for `Duration` minutes, if set) or off. |

<!-- END generated: module:Keep_Awake -->

<!-- BEGIN generated: example-set:05-modules/keep-awake -->
File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# A Keep Awake button that keeps the screen awake for an hour. It is off at every start. Every
# use of the module shares one state, so one button is enough.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 40
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 12
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Keep_Awake { Mode: Screen, Duration: 60 }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/keep-awake -->

## Wifi_List

A button for Wi-Fi on Linux (NetworkManager, on the system bus), a second client beside the desktop's own applet (plasma-nm), which it does not replace. Its glyph shows off, not connected, or the signal of the connected network in steps. Press it for a popup with the Wi-Fi switch and the networks in range (Up and Down move between the rows, Enter presses the focused button, so Enter on **Join** joins, and Escape closes): each row has a signal glyph, a lock for a secured network, the name and a state in words (`Connected`, `Connecting`, `Saved`, or `Not saved: join it with the network settings`). Several access points with one name are one row with the strongest; a hidden name is not listed. Rows are sorted connected first, then saved, then by signal. **Join** (on a saved row) activates that saved connection; **Disconnect** (on the connected row) drops it. Opening the popup asks for a scan, at most once every ten seconds, and the list follows NetworkManager's signals; there is no timer and no polling. The switch is disabled with "Turned off by a switch" when a hardware switch has Wi-Fi off.

**It never handles a password.** It never calls `GetSecrets` or `AddAndActivateConnection` and registers no secrets agent, so a network that is not saved is listed but cannot be joined here: its row has an **Open network settings** button (and there is one at the bottom of the popup) that starts the desktop entry `Settings_App` (`kcm_networkmanagement`, the system's network settings; the shell passes it nothing from the network or from anyone) through the application index, where you pick the network and type its password (`Settings_App` is a desktop entry id; empty is no button). A saved network that needs a secret NetworkManager does not have fails with "Needs a password: use the network settings", announced assertively. Network names show the surroundings and saved connection names show places: they stay in memory and out of the log, files and the network. Nothing joins by itself; only a press does. With no NetworkManager or no Wi-Fi device the module is not there and takes no room. Not built: joining an unsaved or hidden network, forgetting or editing a connection, and live signal-strength updates between scans.

<!-- BEGIN generated: module:Wifi_List -->
A button for Wi-Fi (NetworkManager): the switch, the networks in range and a join of the saved ones. It never asks for or stores a password. Absent, with no room, when there is no Wi-Fi device.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Icon` | icon | `""` | The glyph of the button; empty follows the connection. |
| `Max_Networks` | number | `20` | How many networks the list shows, 1 to 100, the strongest first. |
| `Show_Unknown` | boolean | `true` | List networks that are not saved (shown, not joinable); false hides them. |
| `Settings_App` | string | `"kcm_networkmanagement"` | The desktop entry the settings button starts; empty is no button. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Wifi_List.close()` | Close the popup. |
| `Wifi_List.disconnect()` | Disconnect the connected network. |
| `Wifi_List.join(id)` | Join a saved network the popup lists. It never asks for a password. |
| `Wifi_List.open()` | Open the popup (or close it when it is open); it asks for a scan. |
| `Wifi_List.open_settings()` | Start the system's network settings. |
| `Wifi_List.rescan()` | Ask for a scan (at most one every ten seconds). |
| `Wifi_List.set_enabled(on)` | Switch Wi-Fi on or off. |

<!-- END generated: module:Wifi_List -->

<!-- BEGIN generated: example-set:05-modules/wifi-list -->
File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# A Wi-Fi button. Press it to switch Wi-Fi, see the networks in range and join one NetworkManager
# has saved. It never asks for a password: a network that is not saved is joined with the
# network settings. It is not on the Bar when there is no Wi-Fi device.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 40
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 12
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Wifi_List { }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/wifi-list -->

## Wifi_List_Panel

The content of the Popup `Wifi_List_Popup`, which the shell provides: the switch, the reason line, the networks and the settings button.

<!-- BEGIN generated: module:Wifi_List_Panel -->
The content of the Wifi_List Popup: the switch, the networks and the settings button.

This module has no params of its own.

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Wifi_List_Panel -->

## Clipboard_History

A button for the clipboard history: the plain text you copied recently, in a popup. Each entry shows its first two lines and its time and length, with **Copy** (puts it back on the clipboard as plain text; it does not paste, you paste with your own keys), **Pin** or Unpin, and **Delete**. Pinned entries come first, marked with a pin glyph, and stay through the limit and Clear. **Clear unpinned** (it keeps pinned entries; unpin one to remove it, or Delete it) asks first, in place, with Cancel before the button that clears, and removes the entries that are not pinned. The Record switch pauses recording: what is copied while paused is never kept. A text equal to one already listed moves to the top. The text on the clipboard when the shell starts, or when recording resumes, is not captured. The **search field** narrows the list as you type: every word must occur in the text of the entry, without case or accents; Enter in the field copies the first entry shown. **Up** and **Down** move between the entries, Enter or Space presses the focused button (Copy first), **Delete** on any button of an entry removes it, and Escape closes the popup.

It is **text only**: an image, a file or rich text is ignored without its data being read. The kind of a copy is decided from its MIME types before anything is read, and a copy a password manager flags with `x-kde-passwordManagerHint` is never read, stored, listed, counted or logged, not even masked or by length. The text of a copy is never logged and nothing is sent anywhere. Nothing is polled: the module reacts to the engine's clipboard event, and reads one change at a time on a worker thread. A longer text than `Max_Size` (1 to 100000 characters) is cut and shown with its full length; a selection over 1 MiB, or with a NUL character, is not kept, and all entries together are held to 2 million characters (the oldest unpinned go first).

The history is in memory only, and gone when the shell stops. With `Persist` on it is a file `clipboard-history.json` in the shell's data folder (`$XDG_DATA_HOME/tesserae-shell`) with mode 600; it never holds a flagged text, a file with another mode or owner is ignored with a warning, and turning `Persist` off removes it. `Max_Entries` is held to 1 to 100 (a value outside is clamped with one warning), and at most one less than that many can be pinned. `Ignore_Apps` is reserved: the clipboard names no source application, so it changes nothing yet.

It needs the engine's clipboard (`tesserae-engine` 0.6.18.dev6 or later) and a desktop with a data-control protocol (KWin and sway have one). Without either the button is not there and takes no room, with one warning that names the reason.

<!-- BEGIN generated: module:Clipboard_History -->
The recent plain text you copied, in a popup to copy back, pin, delete or clear. Text only; a flagged secret is never read or stored; memory only unless Persist.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Max_Entries` | number | `25` | How many entries are kept, 1 to 100. |
| `Max_Size` | number | `10000` | The longest text kept, in characters, 1 to 100000; a longer one is cut. |
| `Persist` | boolean | `false` | Keep the history in a file with mode 600 across restarts; off is memory only. |
| `Ignore_Apps` | string | `""` | Reserved: the clipboard names no source application. |
| `Icon` | icon | `"mdi:clipboard-text-clock"` | The glyph of the button. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Clipboard_History.cancel_clear()` | Drop the question; nothing is removed. |
| `Clipboard_History.clear()` | Ask to remove every entry that is not pinned (the popup asks first). |
| `Clipboard_History.close()` | Close the popup. |
| `Clipboard_History.confirm_clear()` | Remove every entry that is not pinned, after the question. |
| `Clipboard_History.copy(id)` | Put an entry back on the clipboard as plain text. It does not paste. |
| `Clipboard_History.copy_first()` | Enter in the search field: copy the first listed entry. |
| `Clipboard_History.delete(id)` | Remove one entry. |
| `Clipboard_History.open()` | Open the popup (or close it when it is open). |
| `Clipboard_History.pin(id)` | Pin an entry, or unpin it: a pinned entry stays through the limit and Clear. |
| `Clipboard_History.row_key(id)` | A key on an entry's button: Delete removes the entry. |
| `Clipboard_History.search(text)` | Typing in the popup's search field: only the matching entries are listed. |
| `Clipboard_History.set_recording(on)` | Pause or resume recording; what was copied while paused is never recorded. |

<!-- END generated: module:Clipboard_History -->

<!-- BEGIN generated: example-set:05-modules/clipboard-history -->
File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# A clipboard history button. Press it for the text you copied recently: copy one back, pin it,
# delete it or clear the list. Text only, in memory only, and a password manager's copies are
# never kept. It is not on the Bar when the desktop gives no clipboard access.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 40
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 12
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Clipboard_History { }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/clipboard-history -->

## Clipboard_History_List

The content of the Popup `Clipboard_History_Popup`, which the shell provides: the header with the Record switch, the Clear question and the entries.

<!-- BEGIN generated: module:Clipboard_History_List -->
The content of the Clipboard_History Popup: the Record switch, Clear and the entries.

This module has no params of its own.

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Clipboard_History_List -->

## Quick_Settings

One button for the state of the system and a panel to change it. The button shows up to three glyphs: the network (the Wi-Fi radio, or the airplane glyph when every radio the module can switch is off), the sound (muted or a level) and the battery (when there is one); `Icon` shows one icon of your choice instead. The panel has **switches** (Wi-Fi, Bluetooth, Airplane mode, Night Light), a **power profile** choice (power saver, balanced, performance, with a note when the system reduces performance) and two **sliders** (volume with a mute button, and brightness). `Tiles` and `Sliders` are comma separated lists that say which and in what order (`Tiles: "Power_Profile, Wifi"`); a name that is not known is ignored with one warning, and a switch whose service is not on the machine is left out whatever the list says.

It is a front: it owns no setting and stores none. Wi-Fi writes NetworkManager's `WirelessEnabled` (disabled with "Turned off by a switch" when the hardware switch is off). Bluetooth writes the adapter's `Powered` and is only there while BlueZ is on the bus (it is never called otherwise, so it does not start the service). Night Light pauses it with `inhibit` and gives it back with `uninhibit` (the module keeps the cookie, releases it when it stops, and never writes the schedule or the temperature); the tile is disabled when Night Light is off in the system settings or paused by another application. Airplane mode turns off only the radios that were on and gives back only those. The power profile is written to the power profiles service. The volume uses the shell's sound client and the brightness KDE's power management, never below its safe minimum; a drag writes at most 20 times a second and the last value when you let go. The cluster follows what the shell already watches; the rest is read when the panel opens and watched only while it is open. A write that fails puts the control back to the real state and says why. The switches sit two to a line and the profile choice has a line of its own; when the sound server lists more than one output, a chevron beside the volume slider opens the list of outputs inside the panel (a press makes one the default). Actions: `open`, `close`, `toggle`, `set_profile`, `set_volume`, `set_mute`, `set_brightness`, `show_outputs` and `set_output`.

<!-- BEGIN generated: module:Quick_Settings -->
One button for the state of the system (network, sound, battery) that opens a panel of switches (Wi-Fi, Bluetooth, Airplane mode, Night Light), a power profile choice and volume and brightness sliders.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Tiles` | string | `"Wifi, Bluetooth, Power_Profile"` | The switches of the panel, in order, comma separated: Wifi, Bluetooth, Power_Profile, Airplane, Night_Light. One whose service is absent is not shown. |
| `Sliders` | string | `"Volume, Brightness"` | The sliders of the panel, in order, comma separated: Volume, Brightness. |
| `Icon` | icon | `""` | An icon for the button; empty shows the status cluster. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Quick_Settings.close()` | Close the panel. |
| `Quick_Settings.open()` | Open the panel (or close it when it is open). |
| `Quick_Settings.set_brightness(n, final?)` | Set the screen brightness, 0 to 100, never below the safe minimum (at most 20 writes a second; the last one is sent with `final`). |
| `Quick_Settings.set_mute(on)` | Mute or unmute the default output. |
| `Quick_Settings.set_output(id)` | Make a listed sound output the default. |
| `Quick_Settings.set_profile(name)` | Choose the power profile: power-saver, balanced or performance. |
| `Quick_Settings.set_slider(name, n, final?)` | A slider of the panel moved: `name` is Volume or Brightness. |
| `Quick_Settings.set_volume(n, final?)` | Set the volume, 0 to 100 (at most 20 writes a second; the last one is sent with `final`). |
| `Quick_Settings.show_outputs()` | Open or close the list of sound outputs in the panel. |
| `Quick_Settings.toggle(tile)` | Switch a tile: Wifi, Bluetooth, Night_Light or Airplane. |

<!-- END generated: module:Quick_Settings -->

<!-- BEGIN generated: example-set:05-modules/quick-settings -->
File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# A Quick Settings button. It shows up to three glyphs (network, sound, battery) and opens a panel
# with the switches you list in `Tiles`, a power profile choice and the volume and brightness
# sliders. A switch whose service is not on the machine (no Bluetooth adapter, no Night Light) is
# left out of the panel.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 40
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 12
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Quick_Settings { Tiles: "Wifi, Bluetooth, Night_Light, Airplane, Power_Profile" }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/quick-settings -->

## Quick_Settings_List

The content of the Popup `Quick_Settings_Popup`, which the shell provides: the switches and the profile choice in the order of `Tiles`, the reason line and the sliders. It is a layout only; the `Quick_Settings` that opened it keeps the state and does the work. You do not write it.

<!-- BEGIN generated: module:Quick_Settings_List -->
The content of the Quick_Settings Popup: the switches, the profile choice and the sliders.

This module has no params of its own.

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Quick_Settings_List -->

## Run_Button

A button that runs a command you wrote and shows how it went. `Command` is **one string**, split into words by quoting like a shell would (`"backup-home --to 'my disk'"`) but started with **no shell**: no `$HOME`, no `~`, no `*`, no pipe or `&&`; the first word is the program. A command is only written in your file: nothing a module or the network makes can change it. (For several arguments you would rather write as a list, or a different folder, use `Action: Run` on a button of your own: [Running a program](surfaces.md#running-a-program).)

The button has four states: idle (the tooltip is the command), **running** (the button is disabled, with a clock glyph), then for three seconds **done** (a check glyph) or **failed** (an alert glyph; the tooltip says `Exited with code 3`, or why it did not start, `Could not start backup-home: No such file or directory`), and idle again. The result is told by the glyph's shape and the tooltip's words, never by color alone, and the accessible name says `, running`, `, done` or `, failed`. The program runs in its own session and goes on if the shell quits.

With `Confirm: true` the first press shows `Confirm_Text` with a **Run** and a **Cancel** button in the place of the button; only Run starts the command. Press and Enter work on them like on any button.

<!-- BEGIN generated: module:Run_Button -->
A button that runs a command written in the file (one string, run with no shell) and shows how it went: running, done or failed; optionally it asks first.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Label` | string | `"Run"` | The text of the button. |
| `Command` | string | `""` | The program and its arguments as one string, split by quoting ("backup-home --quiet") and run with no shell: no variable, no ~, no pipe. |
| `Confirm` | boolean | `false` | Asks first: the press shows Confirm_Text with Run and Cancel. |
| `Confirm_Text` | string | `"Run this command?"` | The question that Confirm asks. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Run_Button.cancel()` |  |
| `Run_Button.confirm()` |  |
| `Run_Button.press()` |  |

<!-- END generated: module:Run_Button -->

<!-- BEGIN generated: example-set:05-modules/run-button -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
# The volume keys change the volume through the Audio module in the Bar; the on-screen display
# shows for a moment each time the volume or the mute changes, whatever changed it.
Settings {
    Appearance { Stylesheets: [Default] }
    Shortcuts {
        Volume_Up { Keys: "AudioRaiseVolume", Action: Call, Target: "Audio.step", delta: 5 }
        Volume_Down { Keys: "AudioLowerVolume", Action: Call, Target: "Audio.step", delta: -5 }
        Mute { Keys: "AudioMute", Action: Call, Target: "Audio.toggle_mute" }
    }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# Two Run_Buttons: one runs at once, the other asks first (`Confirm`). The command is one string,
# split by quoting and run with no shell. `notify-send` is the desktop's notifier; `backup-home` is
# a program of your own.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 40
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 8
                        Padding: [12, 0, 12, 0]
                        Children {
                            Run_Button { Label: "Say hello", Command: "notify-send Tesserae 'Hello from the bar'" }
                            Run_Button { Label: "Backup", Command: "backup-home --quiet", Confirm: true, Confirm_Text: "Start the backup now?" }
                            Spacer { }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/run-button -->

## Screenshot

A button that takes a screenshot through the desktop's screenshot portal (`xdg-desktop-portal`). The portal asks for permission the first time and shows its own selection; the module adds a countdown (`Delay`, 0 to 60 seconds, shown as a digit on the button), a file in a folder (`Screenshot_YYYYMMDD_HHMMSS.png` in `Folder`, by default `Screenshots` in your Pictures folder) and a short message. A press while it counts down or waits for the portal cancels it, as does the action `cancel`; nothing is saved then. A user who cancels in the portal's dialog gets no message. When the portal is not on the bus the button stays, disabled, and says "Screenshot service not available".

What gets captured is chosen in the portal's dialog: which targets a KDE portal offers is not settled yet, so `Mode` (`FULL`, `WINDOW` or `REGION`) only words the tooltip, and `capture_full`, `capture_window` and `capture_region` start the same capture as `capture`. With `Copy_To_Clipboard` (the default) the image is also put on the clipboard as `image/png` through the engine's clipboard (it lives in the shell's process while the shell runs; Klipper copies it in on KDE). The message says what worked: "Copied and saved Screenshot_….png", "Saved Screenshot_….png, could not copy to the clipboard", "Copied, could not save: the folder is not writable", or just "Copied" with `Save` off. Without the engine's clipboard (an older engine, or a desktop with no data-control protocol) the file is still saved and the message says the copy failed, with one warning in the log. Only a PNG up to 64 MiB is offered, nothing else is put on the clipboard, and the image is never logged. Bind a key in your config file with `Settings { Shortcuts { Take { Keys: "Ctrl+Alt+S", Action: Call, Target: "Screenshot.capture" } } }`.

<!-- BEGIN generated: module:Screenshot -->
A button that takes a screenshot through the desktop's screenshot portal, with an optional countdown, and saves it to a folder; a press while it counts or waits cancels.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Mode` | string | `"REGION"` | FULL, WINDOW or REGION: what the tooltip says the button captures (the portal's own dialog picks the target for now). |
| `Delay` | number | `0` | Seconds to count down before the portal is called, 0 to 60. |
| `Copy_To_Clipboard` | boolean | `true` | Put the image on the clipboard as image/png (needs the engine's clipboard; the file is saved either way unless Save is off). |
| `Save` | boolean | `true` | Write a file; with both this and Copy_To_Clipboard false the file is written anyway. |
| `Folder` | path | `""` | The folder for the files; empty is Screenshots in the Pictures folder. |
| `Icon` | icon | `"mdi:monitor-screenshot"` | The icon of the button. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Screenshot.cancel()` | End the countdown or the wait for the portal; nothing is saved. |
| `Screenshot.capture()` | Take a screenshot with the module's Mode, or cancel the one that is running. |
| `Screenshot.capture_full()` | Take a screenshot of the whole screen. |
| `Screenshot.capture_region()` | Take a screenshot of a region. |
| `Screenshot.capture_window()` | Take a screenshot of a window. |

<!-- END generated: module:Screenshot -->

<!-- BEGIN generated: example-set:05-modules/screenshot -->
File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# A Screenshot button with a three second countdown. The portal asks for permission the first time
# and shows its own selection; the file goes to Screenshots in your Pictures folder.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 40
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 12
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Screenshot { Mode: REGION, Delay: 3 }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/screenshot -->

## Weather

The weather of one place: a glyph for the condition and the temperature (`18 °C`) on the Bar, and a popup with the place, the current values (feels like, wind, humidity, today's low and high), the next 8 hours and the next 5 days. Set `Latitude` and `Longitude` in degrees; `Place` is only the name shown. Left at 0 and 0 (the start value), or with a value out of range, the module asks nothing and says so in its popup.

This is the first shipped module that uses the network, so what it sends is fixed and short. **One request** goes to `api.open-meteo.com` over HTTPS (certificates checked): the coordinates rounded to two decimals, the names of the variables, the time zone setting and, for `IMPERIAL`, the Fahrenheit and mph units. No key, no cookie, not `Place`, nothing else; your IP address goes with it as it does with any request. It asks once at start and then every `Refresh_Minutes` (default 30, at least 10); after a failure it tries again after 1, 2, 4 and 8 minutes and then at the usual interval. It runs on a thread of its own, follows no redirect, waits at most 10 seconds for the whole request (a server that sends a byte now and then is cut off at the end of them) and takes at most 256 KB of JSON; a request that is still running after 30 seconds is given up on and counts as a failure. The proxy variables of your environment are not used: the request goes straight to the host. Two uses of the same place each make their own request (a shared request is not built). Opening the popup sends nothing. A failure keeps the data already shown and marks them (a cloud-off mark; an info mark when they are more than twice the interval old). A press on Refresh or Retry asks once, and two presses within 10 seconds ask once at the end of the 10 seconds. The data are in memory only and the module never reads your position.

Weather data by [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0): the popup's footer has the credit as a button that opens the page in your browser, and the tooltip carries the same words. The free tier is for non-commercial use, under 10 000 calls a day per IP address; the default is 48 a day. Actions: `open`, `close`, `refresh` and `open_attribution`. The announcements are polite and few: the condition changed, the data became old, the first failure of a run, and the result of a press on Refresh. A forecast hour is shown in 24 hour form and a day by its short name (`Tomorrow` first).

<!-- BEGIN generated: module:Weather -->
The weather of one place from Open-Meteo: a condition glyph and the temperature, and a popup with the details, the next 8 hours and the next 5 days. One HTTPS request to a fixed host, on a worker thread.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Latitude` | number | `0` | Degrees, -90 to 90; the place is never looked up. |
| `Longitude` | number | `0` | Degrees, -180 to 180. |
| `Place` | string | `""` | The name shown; it is never sent. |
| `Units` | string | `"METRIC"` | METRIC (°C, km/h) or IMPERIAL (°F, mph). |
| `Provider` | string | `"OPEN_METEO"` | OPEN_METEO, the only provider. |
| `Refresh_Minutes` | number | `30` | Minutes between requests, at least 10. |
| `Show_Text` | boolean | `true` | Show the temperature next to the glyph. |
| `Icon` | icon | `"mdi:weather-cloudy-clock"` | The glyph while loading and with no location. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Weather.close()` | Close the popup. |
| `Weather.open()` | Open the popup (or close it when it is open). Sends no request. |
| `Weather.open_attribution()` | Open the provider's page in the system browser. |
| `Weather.refresh()` | Ask for the forecast now (at most one request in flight, 10 seconds apart). |

<!-- END generated: module:Weather -->

<!-- BEGIN generated: example-set:05-modules/weather -->
File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# A Weather button for Berlin. The module asks Open-Meteo for the forecast once at start and then
# every 30 minutes, with the coordinates rounded to two decimals and nothing else; `Place` is only
# the name shown. Press it for the details, the next hours and the next days.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 40
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 12
                        Padding: [12, 0, 12, 0]
                        Children {
                            Spacer { }
                            Weather { Latitude: 52.52, Longitude: 13.41, Place: "Berlin" }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/weather -->

## Weather_List

The content of the menu's Popup `Weather_Popup`, which the shell provides: the place with a Refresh button, a message row with Retry when the last request failed, the current values, the two lists and the footer. It is a layout only; the `Weather` that opened it keeps the state and does the work. You do not write it.

<!-- BEGIN generated: module:Weather_List -->
The content of the Weather Popup: the current values, the next hours and days, and the attribution.

This module has no params of its own.

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Weather_List -->

## Stopwatch

A stopwatch: the time that has run, as `MM:SS` (and `H:MM:SS` from one hour). A press, or Enter or Space on it, starts it, pauses it and starts it again; the `reset` action puts it back to 00:00. It counts from the moment it started, not by adding ticks, so a late tick or a suspend (which counts) does not make it drift, and its one-second tick runs only while it is running. Each use is independent. The tooltip says the state in words (`Work: Running, 02:10`).

<!-- BEGIN generated: module:Stopwatch -->
A stopwatch: the elapsed time as text; a press starts, pauses and resumes it.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Label` | string | `""` | A name for the tooltip and the screen reader. |
| `Auto_Start` | boolean | `false` | Starts counting when the shell starts. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Stopwatch.reset()` | Back to 00:00. |
| `Stopwatch.toggle()` | Start, pause or resume. |

<!-- END generated: module:Stopwatch -->

## Timer

A countdown: the time left, as `MM:SS` (`H:MM:SS` from one hour), from `Duration` seconds. A press starts, pauses and resumes it; at zero it is **finished**: it says `Tea finished` once to a screen reader (assertively, because you have to act), shows `00:00`, and with `Notify` (on by default) sends a desktop notification through your desktop's own notification server (the shell is only a client of it; no server, no notification, nothing else changes). A press on a finished Timer starts it again; `reset` puts back the full duration; `set_duration` (with a `seconds` argument) sets a new one while it is not running. A changed `Duration` in the file applies on the next reset, never to a running Timer. A running Timer is lost when the shell restarts (nothing is saved). When it finishes the Timer also raises the event `Finished`, which you bind on the call as `On_Finished` to run anything your file names: `Timer { Label: "Tea", Duration: 240, On_Finished { Action: Run, Command: ["notify-send", "Tea is ready"] } }` runs a command, `On_Finished { Action: Show, Target: Tea_Panel }` shows a Panel, and `<| event.data.label |>` in a handler's argument reads the Timer's `Label`.

<!-- BEGIN generated: module:Timer -->
A countdown timer: the time left as text; a press starts, pauses and resumes it; at zero it announces and can send a desktop notification.

| Param | Type | Default | What it does |
|---|---|---|---|
| `Label` | string | `""` | A name for the tooltip, the screen reader and the notification. |
| `Duration` | number | `300` | The countdown in seconds, 1 to 359999; a change applies on the next reset, never to a running Timer. |
| `Notify` | boolean | `true` | Sends a desktop notification when the Timer reaches zero. |
| `Auto_Start` | boolean | `false` | Starts counting down when the shell starts. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`, `On_Finished`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Timer.reset()` | Back to the full duration. |
| `Timer.set_duration(seconds)` | A new duration in seconds (1 to 359999); ignored while it runs. |
| `Timer.toggle()` | Start, pause or resume; from the finished state it starts again. |

<!-- END generated: module:Timer -->

<!-- BEGIN generated: example-set:05-modules/stopwatch-timer -->
File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# A Stopwatch and two Timers. A press starts, pauses and resumes; from FINISHED a Timer starts
# again. The Timer's `Label` names it in the tooltip and the notification; `Duration` is in
# seconds. When the tea Timer finishes it runs a command (On_Finished). The reset and set_duration
# actions can be called from a button of your own.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 40
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 12
                        Padding: [12, 0, 12, 0]
                        Children {
                            Stopwatch { Label: "Work" }
                            Timer { Label: "Tea", Duration: 240, On_Finished { Action: Run, Command: ["notify-send", "Tesserae", "Tea is ready"] } }
                            Timer { Label: "Break", Duration: 600, Notify: false }
                            Button { Text: "Reset tea", On_Click { Action: Call, Target: "Timer.reset" } }
                            Spacer { }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/stopwatch-timer -->

## Tasks

The open windows as a row of buttons, one for each window with its application's icon and, with `show_title`, its title. A click on a window that is not active activates it (un-minimizing it); a click on the active window minimizes it; a middle click asks it to close; the wheel over the row activates the next or previous window (with `Group: APP`, over a button of two or more windows: the next or previous window of that button; see **Wheel and close all**). The list comes from the shell's own **KWin script** (KWin has no call that lists windows), so `Tasks` needs `KWin { Script: RUNTIME }` (the default) or `PERSISTENT`; with `OFF` it stays hidden, and it is hidden too with no KWin or no window. The active window takes the `:selected` look, a minimized one is dimmed, and one that wants attention shows a small mark in the warning color.

**Pinned launchers.** `Pinned` is a comma separated list of desktop entry ids (`org.kde.dolphin, firefox`). Each pinned application that has no window in the row shows a launcher button (named "Start Firefox"); a press starts the application through the shell's application index, detached, by its id: only an id of the `Pinned` list is ever started, never a string from a window or a file. An application that has a window shows its window buttons instead, in the usual place. An id that matches no desktop entry is kept, shown dimmed with the id as its name ("..., not installed"), logged once, and does nothing but say so. An id that is not made of letters, digits and `. _ - +` is skipped with a warning; the list stops at 30. A pinned launcher keeps the row visible when there is no window. **Grouping.** `Group: APP` makes one button for all the windows of an application (windows with no application stay separate buttons). The button is the application's, shows a count from two windows up (`Show_Count`), is marked active when any of its windows is, wants attention when any does, and is minimized-looking only when all are; its accessible name says "3 windows" and the states in words. A press activates the first window, and each further press the next one, round the group; a single-window button behaves as before. A middle click or Delete does not close a group (use the menu's **Close all**). `Group: NONE`, the default, keeps one button per window. **Your own pins.** The actions `Tasks.pin(id)`, `Tasks.unpin(id)`, `Tasks.move(id, index)` and `Tasks.reset()` change the pinned launchers from a shortcut or a button of your own (`id` is an application's desktop entry id, or the id of one of its windows for `pin`). The change is saved in `tasks.json` in the shell's data folder (`$XDG_DATA_HOME/tesserae-shell`), a file with mode 600 that holds desktop entry ids only (never a window title); once you have changed something that file wins over the `Pinned` param until `reset` removes it. A file that cannot be used (not the right version, an id that is not a desktop entry id) is moved aside as `tasks.json.bad` once, with one warning, and the param is used. A save that fails is told once and retried on the next change. With a pinned launcher focused, **Alt+Left** and **Alt+Right** move it one place and say "Firefox, position 2 of 5". A pinned launcher can also be dragged to another place (`allow_reorder`, on tesserae-engine 0.6.18, development channel). Not built yet from the Tasks Parity note: reordering of window buttons and previews (KWin 6.8 offers no window capture).

**Wheel and close all.** The wheel over a grouped button of two or more windows activates the next window (a step down) or the previous one (a step up) in the order the row lists them (first opened first, not by recent use), round the group (`scroll_wrap`, default true); a restored minimized window comes back as with a press. The first step into a button none of whose windows is active goes to its most recently active window. A step comes at most once per 150 ms (a faster burst of wheel events is one step, and a wheel that sends fractions adds them up to a notch); `scroll: NONE` turns the wheel off and `scroll_reverse: true` flips its direction. With `Group: NONE` (the default) the wheel goes round all the windows of the row, as it always did (no fold, wrapping; `scroll: NONE` turns it off, `scroll_wrap` and `scroll_reverse` do not apply). With `Group: APP`, over a button of one window, a pinned launcher or the row between the buttons the wheel does nothing here (it never switches desktops). **Up** and **Down** on a focused grouped button, and the action `Tasks.cycle(id, step)`, take the same steps (`scroll_wrap` applies; `scroll` does not). With `announce` each step is said politely as "Firefox, window 2 of 3", never with a title. **Close all** (the menu row on a button of several windows) asks "Close 3 windows of Firefox?" with the application's name and the number of windows this use shows (its `monitor` and `desktop`: a window of the application on another desktop is not closed by a button that does not show it); on Yes one KWin script asks exactly those windows to close, once each. It never forces and never signals a process: a window that asks to save or refuses stays open (its dialog is the application's), and about 3 seconds later the module says politely "3 windows asked to close; 1 is still open" (or "3 windows closed"). A window that opened after the question is not closed. No window title is in the question, the announcement or the log.

**Menu of a button.** A secondary click, the Menu key or Shift+F10 on a button opens a small menu (the Popup `Tasks_Menu_Popup`, below the button; a Popup of that name in your shell file replaces it): for a button of several windows (`Group: APP`) each window, which a click activates; **Start** on a pinned launcher; **Pin** or **Unpin** (saved in `tasks.json`, the same as the `pin` and `unpin` actions); and **Close** (**Close all N windows** on a button of several). Closing the windows of an application that has more than one asks first ("Close 3 windows of Firefox?", Cancel before the button that does it; Cancel and Escape close the menu and send nothing). The menu acts only on its own rows, checked again when one is chosen (a window that is gone is skipped), never on a title or a string, and a second secondary click or Escape closes it. The menu lists window titles to you but never logs them.

<!-- BEGIN generated: module:Tasks -->
The open windows as a row of buttons, from the shell's KWin script; a click activates, minimizes or closes a window.

| Param | Type | Default | What it does |
|---|---|---|---|
| `show_title` | boolean | `true` | Shows each window's title beside its icon. |
| `max_width` | number | `180` | The widest a button gets, in pixels. |
| `icon_size` | number | `0` | The size of each icon in pixels; 0 is the density level's. |
| `monitor` | string | `"THIS"` | THIS shows the windows on the module's own monitor, ALL those on every monitor. |
| `desktop` | string | `"CURRENT"` | CURRENT shows the windows on the current virtual desktop (and those on all desktops), ALL those on every desktop. |
| `show_empty` | boolean | `false` | Keeps the module's space when there is no window. |
| `Group` | string | `"NONE"` | NONE shows one button for each window; APP one button for all the windows of an application, with a count and a press that shows them one after the other. |
| `Show_Count` | boolean | `true` | Show the number of windows on a grouped button. |
| `Pinned` | string | `""` | Desktop entry ids of applications kept in the row as launchers while they have no window, comma separated; a press starts the application. |
| `announce` | boolean | `false` | Says aloud, politely, a window of the row that opens, closes or wants attention, once for a change (off by default). |
| `allow_reorder` | boolean | `true` | Lets the user move the pinned launchers: a drag and Alt with an arrow (on an engine that has Reorderable, tesserae-engine 0.6.18) and the menu entries Move left and Move right (every engine). The order is saved in tasks.json. False turns all of it off. |
| `scroll` | string | `"CYCLE"` | CYCLE: the wheel over a button of two or more windows (Group: APP) activates the next or the previous window of that button, in the order the row lists them, at most one step in 150 ms; with Group: NONE it goes round all the windows of the row; NONE: the wheel does nothing in the module. |
| `scroll_wrap` | boolean | `true` | The wheel and Up and Down on a grouped button go round (past the last window comes the first); false stops at the ends. |
| `scroll_reverse` | boolean | `false` | Flips the wheel's direction (for natural scrolling that the desktop does not already flip). |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Tasks.activate(id)` | A click on a button: the active window is minimized, any other is activated (un-minimizing it). The row changes when KWin has acted and the script reports. |
| `Tasks.close(id)` | A middle click: ask the window to close. |
| `Tasks.cycle(id, step?)` | Activate another window of an entry, in the order the list shows them: `step` places on from the active one (1 the next, -1 the previous), round the entry when `scroll_wrap` (the default) and else stopping at its ends. An entry none of whose windows is active goes to its most recently active window first, whatever the step. A minimized window is restored (as a press does). One window or none: nothing. |
| `Tasks.key(id)` | A key on a focused task: Delete closes its window (the middle click's keyboard twin); Menu, or Shift+F10, opens its menu; Up and Down move through the windows of a grouped button (the wheel's twin). |
| `Tasks.launch(id)` | A press on a pinned launcher: start the application through the shell's application index, by its desktop entry id (never a string run as a command). Only an id of this module's own `Pinned` list is started. |
| `Tasks.menu(id, pinned?)` | A secondary click, the Menu key or Shift+F10 on a button: open its menu (a second one closes it). `id` is the button's: a window's, or a pinned application's. |
| `Tasks.menu_cancel()` | No: the menu closes and nothing is sent to KWin (focus returns to the button). |
| `Tasks.menu_choose(id)` | A row of the open menu. Only an id of the menu as it was built is acted on; a window that is gone since is skipped. |
| `Tasks.menu_confirm()` | Yes: ask the windows that were counted in the question, and are still open, to close, in one KWin script (never forced; a window that asks to save stays). |
| `Tasks.move(id, index)` | Move a pinned launcher to a place (0 is the first) among the pinned ones. |
| `Tasks.pin(id)` | Pin an application (its desktop entry id, or the id of one of its windows): it stays in the row as a launcher while it has no window. Saved in `tasks.json`, which then wins over the `Pinned` param until `reset`. |
| `Tasks.pinned_key(id)` | A key on a pinned launcher: Alt+Left and Alt+Right move it one place. |
| `Tasks.reorder(from_index, to_index)` | The user dragged a pinned launcher to another place (or moved it with Alt and an arrow on an engine that does it itself, `On_Reorder`): `from_index` and `to_index` count the launchers the row shows (0 is the first). The engine moves nothing: the pins are put in the new order here and the row follows. The launchers keep the places they had among the pins (a pinned application that has a window is not in the row, and stays where it was), the order is saved in `tasks.json`, and the move is said, politely: the application's name and its place among the launchers. A stale index or an id that is not a pin changes nothing. |
| `Tasks.reset()` | Forget the user's changes: the `Pinned` param's list is used again. |
| `Tasks.row_scroll(delta?)` | The wheel over the row, or over a button with `Group: NONE` (the module's wheel before entries existed): activate the next (`delta` > 0, a step down) or the previous window of the row, wrapping round, with no fold. `scroll: NONE` turns it off. With `Group: APP` it does nothing between the buttons. |
| `Tasks.scroll(id, delta?)` | The wheel over an entry (`scroll: CYCLE`): with two or more windows, one step to the next window (a step down) or the previous. Steps come at most once per `SCROLL_FOLD` seconds: the events of a faster burst are folded into the first; a wheel that sends fractions adds them up to one notch. Over an entry of one window it does nothing. |
| `Tasks.unpin(id)` | Unpin an application. |

<!-- END generated: module:Tasks -->

<!-- BEGIN generated: example-set:05-modules/tasks -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 16
                        Padding: [12, 0, 12, 0]
                        Children {
                            Tasks { show_title: true, max_width: 180, monitor: THIS, desktop: CURRENT, Pinned: "org.kde.dolphin, firefox", Group: APP, scroll: CYCLE, scroll_wrap: true }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:05-modules/tasks -->

> **Not yet checked on KWin:** the KWin script that Tasks and fullscreen hiding depend on has been built and tested with fakes; loading it into a real KWin has not been confirmed by hand.

### Task_Item

The button of one window in the Tasks row.

<!-- BEGIN generated: module:Task_Item -->
One button of the Tasks row: an application's icon and a window's title.

| Param | Type | Default | What it does |
|---|---|---|---|
| `icon` | icon | `""` | The icon: an SVG document or pixels the shell holds (Tasks sends it). |
| `title` | string | `""` | The window's title, scrolled when it is longer than the button. |
| `label` | string | `""` | The name assistive technology reads aloud: the title and the application, with the state in words. |
| `show_title` | boolean | `true` | Shows the title beside the icon. |
| `max_width` | number | `180` | The button's width when it shows a title, in pixels. |
| `icon_size` | number | `0` | The icon's size in pixels; 0 is the density level's. |
| `active` | boolean | `false` | The window is the active one: the block takes the :selected look. |
| `minimized` | boolean | `false` | The window is minimized: the button is drawn dimmed. |
| `attention` | boolean | `false` | The window wants attention: a small mark in the warning color. |
| `count` | number | `1` | How many windows the button stands for; two or more show a number. |
| `movable` | boolean | `false` | A pinned launcher the user may drag to another place: the block is a row of the Tasks row's Reorderable list (Reorder_Row). |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Task_Item -->


## Tasks_Menu

The content of the Popup `Tasks_Menu_Popup`, which the shell provides: the menu of a `Tasks` button, or the question before all the windows of an application are closed. It is a layout only; the `Tasks` module that opened it keeps the state and does the work. You do not write it.

<!-- BEGIN generated: module:Tasks_Menu -->
The content of the Tasks Popup: the menu of a button, or the question before all the windows of an application close.

This module has no params of its own.

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

<!-- END generated: module:Tasks_Menu -->

## Applications

The launcher: a text field over a list of the installed applications that narrows as you type. Down and Up move the selection; Enter or a click starts it; Escape clears the field and then hides the Panel. More results than the Panel has room for (its `Max_Height`, 400 for the shipped Launcher) scroll in the list instead of being cut off. It is meant to sit in a Panel: the shell ships a hidden Panel called `Launcher` that holds it, which one line of `settings.tdl` opens with a key. That is described in [Keyboard and shortcuts](keyboard.md#the-launcher).

<!-- BEGIN generated: module:Applications -->
The launcher: a text field over a list of the installed applications that narrows as you type; Down and Up move the selection, Enter or a click starts it, Escape clears the field and then hides the Panel. The shipped Panel Launcher holds it.

| Param | Type | Default | What it does |
|---|---|---|---|
| `max_results` | number | `8` | The most rows shown; Page Down and Page Up move by them. |
| `show_comment` | boolean | `true` | Shows the generic name, else the comment, under each name. |
| `icon_size` | number | `24` | The size of each application icon in pixels. |
| `placeholder` | string | `"Search applications"` | The hint the empty text field shows. |
| `providers` | string | `"Applications"` | The result providers that are on, comma separated: Applications, Pinned, Actions, Calculator, Command, Web, Emoji, Files and Categories. |
| `pinned` | string | `""` | Desktop entry ids shown first on an empty query, in this order (needs the Pinned provider). |
| `web_engines` | string | `""` | Web search engines for the Web provider, comma separated keyword=https URL with {q}; empty is no engine, so no row. |
| `calc_digits` | number | `12` | The significant digits of a calculator result, 6 to 15. |
| `recents_count` | number | `5` | How many recently started applications an empty query lists after the pinned ones, 0 to 20; 0 turns recents off (nothing is shown or kept). |
| `recents_emoji` | boolean | `false` | Remembers the emoji you choose and lists them for a lone colon (the Emoji provider must be on). Off by default. |
| `files_dirs` | string | `""` | The folders the Files provider reads (a query that starts with a slash), comma separated, absolute or from ~/; empty is none, so no row. Only names are read, never contents. |
| `files_depth` | number | `3` | Folder levels the Files walk goes below each listed folder, 1 to 6. |
| `files_hidden` | boolean | `false` | Includes names that start with a dot in the Files list. |
| `files_scan_max` | number | `20000` | The most names one Files walk reads, 1000 to 200000; the walk also stops after 1.5 seconds. |
| `layout` | string | `"LIST"` | How the application rows are drawn: LIST or GRID. |
| `grid_columns` | number | `4` | Cells to a row with layout GRID, 2 to 8. |

Events a use may handle: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Key_Down`, `On_Reorder`.

Actions a `Call` may run:

| Action | What it does |
|---|---|
| `Applications.clear_history()` | `clear_recents` and also the start counts the ranking uses, so the order of an empty query goes back to the names. |
| `Applications.clear_recents()` | Forget the recent applications and emoji now: the lists and the file's content. |
| `Applications.key()` | `On_Key_Down` of the field (it comes before the field acts, which it does whatever this does): the list's keys are moved from it, and Escape is the module's (clear, then hide). A key this module uses goes no further, so the Panel's own Escape does not also hide a Panel that was only cleared. |
| `Applications.launch(id)` | A click on a row: start that application. |
| `Applications.launch_selected()` | Enter in the field: start the selected row. |
| `Applications.search(text?)` | Typing in the field: the list narrows and the first row is selected. |

<!-- END generated: module:Applications -->

<!-- BEGIN generated: example-set:08-keyboard/launcher -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
# One line gives a launcher: the shell adds the Panel Launcher to the first monitor because this
# file names it and writes no Panel of that name.
Settings {
    Appearance { Stylesheets: [Default] }
    Shortcuts { Toggle_Launcher: "Meta+Space" }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 32
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Padding: [12, 0, 12, 0]
                        Children {
                            Button { Icon: "mdi:magnify", Label: "Applications", On_Click { Action: Toggle, Target: Launcher } }
                            Spacer { }
                            Clock { }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:08-keyboard/launcher -->

## Your own modules and the process they run in

A module of your own is a `<Name>_Module.tdl` and a `<Name>_Module.py` in `Modules/<Name>/` of your configuration folder. Its Python is one class that extends `Module` (`from tess_shell import Module, action`), and it runs in **a process of its own**, started with the shell, one process per module file however many times the module is used. The modules on this page are the shell's own and run inside it.

What that means for you:

* A callback that hangs does not freeze the bars. A callback that runs for 2 seconds is named in the log; one that runs for 5 seconds gets the process killed and the module starts again after 1, 2, 4, 8 and 16 seconds (five tries; a save of the file gives it five new ones). `tesserae-shell status` lists each process with its state.
* `ctx` is the same: `ctx.send`, `ctx.uses`, `ctx.popup`, `ctx.dbus`, `ctx.audio`, `ctx.windows`, `ctx.apps`, `ctx.icons`, `ctx.tray`, `ctx.surface`, `ctx.focus`, `ctx.announce`, `ctx.on_tick`, `ctx.call_soon` and `ctx.log`. The services stay in the shell (the module has no connection of its own to open); a member whose contract says it answers at once on the loop (`ctx.is_popup_open`, `ctx.update_popup`, `ctx.apps.search`, `ctx.icons.theme_icon`, `ctx.surface.hide`, `ctx.focus.set_mode` ...) now waits for the shell for a moment, and raises `ShellCallTimeout`, naming the module and the call, if the shell does not answer within 2 seconds. "The loop" is the process's main thread: every callback of the module still runs one at a time.
* Everything that crosses to the shell is plain data (strings, numbers, booleans, lists, dictionaries with string keys; a tuple stays a tuple). A value you send in `start()` can appear a moment after the bar's first paint.
* `Event.stop()` has no effect (the shell's handler has returned before your action runs); one warning in the log says so. An `@action` that returns something returns it to `tesserae-shell call` when it has run.
* Write each action as a method marked `@action` in the class body of the file: the shell reads the file's text (it does not import it) to know which actions exist and what arguments they take, so a `Call` that names one can be checked before anything runs. An action added another way is found when the process imports the file and reported as `module-actions`.
* `ctx.log` lines come out of the shell's log under the module's name, at most 200 a second; `print` and the process's standard error go where the shell's go (the journal, under systemd).
* `tesserae-shell check` reads your module's Python without running it; `tesserae-shell check --import-modules` imports it in a throwaway process.
* A process costs about 20 MB. It is fault containment, **not a sandbox**: it runs as you. `Debug { User_Modules_In_Process: true }` in `settings.tdl` keeps your modules in the shell's own process ([Settings](settings.md)).

Next: [styling and themes](styling.md).
