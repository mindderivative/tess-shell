# Build your own shell

This chapter first shows **the Default Desktop**, the shell `tesserae-shell init` writes, then **the starter**, a larger complete shell to run as it is and take apart, and then builds it again from an empty folder in ten steps, each one a configuration folder you can run.

## The Default Desktop

`tesserae-shell init` writes the Default Desktop into an empty configuration folder: one bar along the bottom edge and nothing else on screen apart from the two on-screen displays. At the left are the launcher button and the open windows, grouped by application, with the browser, file manager and terminal you have installed kept as pinned launchers (`init` writes a pinned application only if its desktop entry is on your machine, and none if it finds none); at the right are the CPU and memory meters, the Wi-Fi list, sound, the battery (only where there is one), the clipboard history, keep awake, and the clock with its calendar. A module whose source is not on the machine (no battery, no Wi-Fi device) is not there, so the same files suit a desktop and a laptop. Popups open above the bar. Meta+Space shows and hides the launcher and the volume keys change the volume. Colors follow the desktop's light or dark setting (`Scheme: DEFAULT`) and come from one small stylesheet, `Desktop`, on top of `Default`: tokens only, no color written in it. It uses only the modules the shell ships; the drop-down terminal, the note pad and the monitors are in the starter below.

<!-- BEGIN generated: example-set:00-start/desktop -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
# The Default Desktop settings: the Default stylesheet and the Desktop one on top of it, the colors
# follow the desktop's light or dark setting, and the keys that work from anywhere.
#   Meta+Space  shows and hides the launcher
#   the volume keys change the volume through the Audio module in the bar; the on-screen display
#   shows each change (and so does one for the screen brightness).
# Every line is yours to change. `tesserae-shell check` tells you if one is wrong.
Settings {
    Appearance { Stylesheets: [Default, Desktop], Scheme: DEFAULT }
    Shortcuts {
        Toggle_Launcher: "Meta+Space"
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
# The Default Desktop: one bar along the bottom edge, and the two on-screen displays.
#
#   left    the launcher button, then the open windows (grouped by application; the pinned
#           applications `init` found on this machine stay as launchers)
#   right   CPU and memory, the Wi-Fi list, sound, the battery (only where there is one), the
#           clipboard history, keep awake, and the clock with its calendar
#
# A module whose source is not on this machine (no battery, no Wi-Fi device, no sound server) is
# simply not there. The popups open above the bar. The launcher is the Panel the shell adds
# because settings.tdl names Toggle_Launcher. Every line is yours to change; `tesserae-shell check`
# tells you if one is wrong. `tesserae-shell init --starter` writes a larger shell to learn from.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Bottom_Bar
                Edge: BOTTOM
                Width: EXPAND
                Height: 40
                Keyboard: ON_DEMAND
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 8
                        Padding: [12, 0, 12, 0]
                        Children {
                            Button { Icon: "mdi:magnify", Label: "Applications", On_Click { Action: Toggle, Target: Launcher } }
                            Tasks { show_title: true, max_width: 160, monitor: THIS, desktop: CURRENT, Group: APP, Pinned: "" }
                            Spacer { }
                            CPU { }
                            Memory { }
                            Wifi_List { }
                            Audio { }
                            Battery { }
                            Clipboard_History { }
                            Keep_Awake { }
                            Clock { Calendar: true }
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
                Children { Volume_OSD { duration: 1500 } }
            }
            Panel {
                Name: Brightness_Panel
                Layer: OVERLAY
                Keyboard: NONE
                Input_Region: []
                Visible: false
                Anchor: [BOTTOM]
                Inset: [0, 0, 0, 160]
                Width: 300
                Height: 64
                Style { Background: $color.surface_raised, Corner_Radius: 12, Elevation: 20% }
                Children { Brightness_OSD { duration: 1500 } }
            }
        }
    }
}
```

File `Stylesheets/Desktop_Stylesheet.tdl`:

```tdl
---
TDL: 0.2
Name: Desktop
---
# The Default Desktop's look, on top of Default: tokens only (no color is written here), so light
# and dark both follow the theme. The bar's buttons are flat with a state layer, rows and menus are
# rounded, and a divider is the outline color. Add your own rules after these.
Stylesheet {
    Rule {
        Selector: "Button"
        Background: $color.surface
        Border_Width: 0
        Corner_Radius: $shape.medium
        Hover_Layer: $color.on_surface
        Pressed_Layer: $color.on_surface
    }
    Rule { Selector: "MenuItem", Corner_Radius: $shape.medium }
    Rule { Selector: "MenuItem::rule", Fill: $color.outline }
}
```

<!-- END generated: example-set:00-start/desktop -->

Write it with `tesserae-shell init` (it writes only into a folder that has no file in it, and says so and changes nothing otherwise), then `tesserae-shell run`. `tesserae-shell init --starter` writes the larger starter described next. Everything in either is yours to change.

## The starter

The starter is a complete configuration folder: a `settings.tdl` with the Default stylesheet and the keys that work from anywhere, and one shell file with

* a **top bar**: the launcher button, the desktops, the windows, then at the right the CPU, memory and disk meters, sound, network, battery, a note pad and the clock with its calendar;
* a **bottom bar**: a button that shows and hides a drop-down terminal, a button that runs a command, and two status fields read from a server (the homelab's status page);
* two **on-screen displays**, for the volume and for the screen brightness, that show themselves when the value changes;
* a **drop-down terminal**, a Panel at the top that takes the keyboard while it is shown.

Meta+Space shows and hides the launcher, F12 the terminal, and the volume keys change the volume. Two fields in the bottom bar read `http://monitor.example.invalid:9100` (a placeholder for a homelab's status page): change the host to yours, or delete them; a field whose source cannot be read shows a dash and says so in its tooltip, and nothing else happens. `tesserae-shell check` lists every source a file reads.

<!-- BEGIN generated: example-set:00-start/starter -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
# The starter settings: the Default stylesheet, and the keys that work from anywhere.
#   Meta+Space  shows and hides the launcher       F12  shows and hides the drop-down terminal
#   the volume keys change the volume through the Audio module in the top bar; the on-screen
#   display shows each change (and so does one for the screen brightness).
# Every line is yours to change. `tesserae-shell check` tells you if one is wrong.
Settings {
    Appearance { Stylesheets: [Default] }
    Shortcuts {
        Toggle_Launcher: "Meta+Space"
        Toggle_Terminal_Drop: "F12"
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
# A starter shell: everything the shell ships, in one place to take apart.
#
#   Top_Bar        the launcher button, desktops, windows, then (right) CPU, memory and disk
#                  meters, sound, network, battery, a note pad and the clock with its calendar
#   Bottom_Bar     two homelab status fields, and a button that runs a command
#   Volume_Panel   the volume on-screen display (shows itself when the volume changes)
#   Brightness_Panel   the same for the screen brightness
#   Terminal_Drop  a drop-down terminal (F12, or the Terminal button)
#
# The homelab fields read http://monitor.example.invalid:9100: change the host to yours (a field whose
# source cannot be read shows a dash and says so in its tooltip; nothing else happens).
# The launcher is the Panel the shell adds because Settings names Toggle_Launcher.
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
                Keyboard: ON_DEMAND
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 10
                        Padding: [12, 0, 12, 0]
                        Children {
                            Button { Icon: "mdi:magnify", Label: "Applications", On_Click { Action: Toggle, Target: Launcher } }
                            Workspaces { }
                            Tasks { show_title: true, max_width: 160, monitor: THIS, desktop: CURRENT }
                            Spacer { }
                            CPU { }
                            Memory { }
                            Disk { }
                            Audio { }
                            Network { }
                            Battery { }
                            Notes { }
                            Clock { Calendar: true }
                        }
                    }
                }
            }
            Bar {
                Name: Bottom_Bar
                Edge: BOTTOM
                Width: EXPAND
                Height: 32
                Keyboard: ON_DEMAND
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 8
                        Padding: [12, 0, 12, 0]
                        Children {
                            Button { Text: "Terminal", On_Click { Action: Toggle, Target: Terminal_Drop } }
                            Run_Button { Label: "Hello", Command: "notify-send Tesserae 'Hello from your own shell'" }
                            Spacer { }
                            Monitor { Source: "http://monitor.example.invalid:9100/status.json", Source_Path: "/cpu/percent", Label: "Server CPU", Unit: "%", Interval: 15 }
                            Monitor { Source: "http://monitor.example.invalid:9100/forgejo.json", Source_Path: "/forgejo_up", Label: "Forgejo", True_Text: "up", False_Text: "down", Interval: 15 }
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
                Children { Volume_OSD { duration: 1500 } }
            }
            Panel {
                Name: Brightness_Panel
                Layer: OVERLAY
                Keyboard: NONE
                Input_Region: []
                Visible: false
                Anchor: [BOTTOM]
                Inset: [0, 0, 0, 160]
                Width: 300
                Height: 64
                Style { Background: $color.surface_raised, Corner_Radius: 12, Elevation: 20% }
                Children { Brightness_OSD { duration: 1500 } }
            }
            Panel {
                Name: Terminal_Drop
                Layer: OVERLAY
                Anchor: [TOP]
                Inset: [0, 36, 0, 0]
                Width: AUTO
                Height: AUTO
                Keyboard: EXCLUSIVE
                Visible: false
                Style { Background: $color.surface }
                Children {
                    Terminal { Cols: 120, Rows: 24, Scrollback_Lines: 5000 }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:00-start/starter -->

Write it into your configuration folder with

```sh
tesserae-shell init --starter
tesserae-shell run
```

`init --starter` writes the starter only into a folder that has no file in it (it says so and changes nothing otherwise, so it never replaces anything you have); `--config-dir PATH` picks another folder. Everything in it is yours to change: the shell reloads a file about 200 ms after you save it, `tesserae-shell check` says what is wrong, and the pieces are explained on the pages for [surfaces](surfaces.md), [modules](modules.md), [keyboard and shortcuts](keyboard.md) and [settings](settings.md).

## The steps

Each step is a whole configuration folder you can copy and run, and each adds one thing to the one before it. The first line of each file says what is new.

### Step 1: a bar with one line of text

One file, `Shells/Main_Shell.tdl`: a Shell holds a Monitor, the Monitor a Bar, the Bar a row (a FlexBox) with a Text in it. Save it in the `Shells` folder of your configuration folder and start the shell: a bar appears along the top of every screen. This is the same bar as in [Your first Bar](first-bar.md).

<!-- BEGIN generated: example-set:00-start/step-01 -->
File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# Step 1: the smallest shell, one Bar along the top with one line of text.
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
                        Spacing: 10
                        Padding: [12, 0, 12, 0]
                        Children {
                            Text { Text: "My shell" }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:00-start/step-01 -->

### Step 2: the time

A `Spacer` takes all the room that is left, which pushes the `Clock` to the right end.

<!-- BEGIN generated: example-set:00-start/step-02 -->
File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# Step 2: the time at the right end (a Spacer takes the room in between).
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
                        Spacing: 10
                        Padding: [12, 0, 12, 0]
                        Children {
                            Text { Text: "My shell" }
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

<!-- END generated: example-set:00-start/step-02 -->

### Step 3: settings and a stylesheet

A `settings.tdl` next to the `Shells` folder names the stylesheet. The colors the bar uses (`$color.surface`) come from it; [Styling and themes](styling.md) says how to change them.

<!-- BEGIN generated: example-set:00-start/step-03 -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
# Step 3: Settings names the stylesheet; the bar's colors come from it.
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
# Step 3: the same bar; what is new is settings.tdl.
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
                        Spacing: 10
                        Padding: [12, 0, 12, 0]
                        Children {
                            Text { Text: "My shell" }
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

<!-- END generated: example-set:00-start/step-03 -->

### Step 4: desktops and windows

`Workspaces` shows the virtual desktops and `Tasks` the windows of the current one on this screen.

<!-- BEGIN generated: example-set:00-start/step-04 -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
# Step 4: nothing new in settings.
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
# Step 4: the desktops and the windows on the left.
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
                        Spacing: 10
                        Padding: [12, 0, 12, 0]
                        Children {
                            Workspaces { }
                            Tasks { show_title: true, max_width: 160, monitor: THIS, desktop: CURRENT }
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

<!-- END generated: example-set:00-start/step-04 -->

### Step 5: meters

`CPU`, `Memory` and `Disk` each show a small meter and a tooltip with the numbers.

<!-- BEGIN generated: example-set:00-start/step-05 -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
# Step 5: nothing new in settings.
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
# Step 5: three meters (CPU, memory, disk) before the clock.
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
                        Spacing: 10
                        Padding: [12, 0, 12, 0]
                        Children {
                            Workspaces { }
                            Tasks { show_title: true, max_width: 160, monitor: THIS, desktop: CURRENT }
                            Spacer { }
                            CPU { }
                            Memory { }
                            Disk { }
                            Clock { }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:00-start/step-05 -->

### Step 6: sound, network and battery

`Audio` has a volume you can scroll and a menu of outputs, `Network` shows the connection and `Battery` the charge (it hides itself on a machine with no battery).

<!-- BEGIN generated: example-set:00-start/step-06 -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
# Step 6: nothing new in settings.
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
# Step 6: sound, network and battery.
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
                        Spacing: 10
                        Padding: [12, 0, 12, 0]
                        Children {
                            Workspaces { }
                            Tasks { show_title: true, max_width: 160, monitor: THIS, desktop: CURRENT }
                            Spacer { }
                            CPU { }
                            Memory { }
                            Disk { }
                            Audio { }
                            Network { }
                            Battery { }
                            Clock { }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:00-start/step-06 -->

### Step 7: the launcher

A button whose click toggles the Panel `Launcher`. Naming `Toggle_Launcher` in `settings.tdl` also makes the shell add that Panel (you write none) and gives Meta+Space to it. See [Keyboard and shortcuts](keyboard.md).

<!-- BEGIN generated: example-set:00-start/step-07 -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
# Step 7: Settings names Toggle_Launcher, so the shell adds the launcher Panel.
Settings {
    Appearance { Stylesheets: [Default] }
    Shortcuts {
        Toggle_Launcher: "Meta+Space"
    }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# Step 7: a button that shows and hides the launcher (Meta+Space does too).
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
                        Spacing: 10
                        Padding: [12, 0, 12, 0]
                        Children {
                            Button { Icon: "mdi:magnify", Label: "Applications", On_Click { Action: Toggle, Target: Launcher } }
                            Workspaces { }
                            Tasks { show_title: true, max_width: 160, monitor: THIS, desktop: CURRENT }
                            Spacer { }
                            CPU { }
                            Memory { }
                            Disk { }
                            Audio { }
                            Network { }
                            Battery { }
                            Clock { }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:00-start/step-07 -->

### Step 8: notes and the calendar

`Notes` opens a note pad from the bar; `Calendar: true` makes a click on the clock open a month calendar.

<!-- BEGIN generated: example-set:00-start/step-08 -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
# Step 8: nothing new in settings.
Settings {
    Appearance { Stylesheets: [Default] }
    Shortcuts {
        Toggle_Launcher: "Meta+Space"
    }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# Step 8: a note pad, and the clock opens a calendar.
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
                        Spacing: 10
                        Padding: [12, 0, 12, 0]
                        Children {
                            Button { Icon: "mdi:magnify", Label: "Applications", On_Click { Action: Toggle, Target: Launcher } }
                            Workspaces { }
                            Tasks { show_title: true, max_width: 160, monitor: THIS, desktop: CURRENT }
                            Spacer { }
                            CPU { }
                            Memory { }
                            Disk { }
                            Audio { }
                            Network { }
                            Battery { }
                            Notes { }
                            Clock { Calendar: true }
                        }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:00-start/step-08 -->

### Step 9: the volume and brightness displays

Two hidden Panels that hold `Volume_OSD` and `Brightness_OSD`: each shows itself for a moment when the value changes, and the volume keys (named in `settings.tdl`) change the volume through the `Audio` module. The bars get `Keyboard: ON_DEMAND` so that a button in them can be reached with Tab.

<!-- BEGIN generated: example-set:00-start/step-09 -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
# Step 9: the volume keys change the volume through the Audio module.
Settings {
    Appearance { Stylesheets: [Default] }
    Shortcuts {
        Toggle_Launcher: "Meta+Space"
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
# Step 9: on-screen displays for the volume and the brightness (hidden Panels).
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
                Keyboard: ON_DEMAND
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 10
                        Padding: [12, 0, 12, 0]
                        Children {
                            Button { Icon: "mdi:magnify", Label: "Applications", On_Click { Action: Toggle, Target: Launcher } }
                            Workspaces { }
                            Tasks { show_title: true, max_width: 160, monitor: THIS, desktop: CURRENT }
                            Spacer { }
                            CPU { }
                            Memory { }
                            Disk { }
                            Audio { }
                            Network { }
                            Battery { }
                            Notes { }
                            Clock { Calendar: true }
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
                Children { Volume_OSD { duration: 1500 } }
            }
            Panel {
                Name: Brightness_Panel
                Layer: OVERLAY
                Keyboard: NONE
                Input_Region: []
                Visible: false
                Anchor: [BOTTOM]
                Inset: [0, 0, 0, 160]
                Width: 300
                Height: 64
                Style { Background: $color.surface_raised, Corner_Radius: 12, Elevation: 20% }
                Children { Brightness_OSD { duration: 1500 } }
            }
        }
    }
}
```

<!-- END generated: example-set:00-start/step-09 -->

### Step 10: a drop-down terminal

A `Terminal` block in a Panel at the top, a bottom bar with a button that toggles it, and F12 in the settings. While the terminal has the keyboard, Ctrl+Shift+Escape hides it again.

<!-- BEGIN generated: example-set:00-start/step-10 -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
# Step 10: F12 shows and hides the drop-down terminal.
Settings {
    Appearance { Stylesheets: [Default] }
    Shortcuts {
        Toggle_Launcher: "Meta+Space"
        Toggle_Terminal_Drop: "F12"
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
# Step 10: a bottom bar with a Terminal button, and the drop-down terminal Panel.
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
                Keyboard: ON_DEMAND
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 10
                        Padding: [12, 0, 12, 0]
                        Children {
                            Button { Icon: "mdi:magnify", Label: "Applications", On_Click { Action: Toggle, Target: Launcher } }
                            Workspaces { }
                            Tasks { show_title: true, max_width: 160, monitor: THIS, desktop: CURRENT }
                            Spacer { }
                            CPU { }
                            Memory { }
                            Disk { }
                            Audio { }
                            Network { }
                            Battery { }
                            Notes { }
                            Clock { Calendar: true }
                        }
                    }
                }
            }
            Bar {
                Name: Bottom_Bar
                Edge: BOTTOM
                Width: EXPAND
                Height: 32
                Keyboard: ON_DEMAND
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 10
                        Padding: [12, 0, 12, 0]
                        Children {
                            Button { Text: "Terminal", On_Click { Action: Toggle, Target: Terminal_Drop } }
                            Spacer { }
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
                Children { Volume_OSD { duration: 1500 } }
            }
            Panel {
                Name: Brightness_Panel
                Layer: OVERLAY
                Keyboard: NONE
                Input_Region: []
                Visible: false
                Anchor: [BOTTOM]
                Inset: [0, 0, 0, 160]
                Width: 300
                Height: 64
                Style { Background: $color.surface_raised, Corner_Radius: 12, Elevation: 20% }
                Children { Brightness_OSD { duration: 1500 } }
            }
            Panel {
                Name: Terminal_Drop
                Layer: OVERLAY
                Anchor: [TOP]
                Inset: [0, 36, 0, 0]
                Width: AUTO
                Height: AUTO
                Keyboard: EXCLUSIVE
                Visible: false
                Style { Background: $color.surface }
                Children {
                    Terminal { Cols: 120, Rows: 24, Scrollback_Lines: 5000 }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:00-start/step-10 -->

### Step 11: the starter

The [starter](#the-starter) above is step 10 plus a `Run_Button` and two status fields in the bottom bar. Run it as it is, or take away what you do not want.

## Open it in the configuration app

When the bar works, open the configuration folder in the configuration app. It builds its forms from the shell's schema (`tesserae-shell schema --json`) and draws a mockup from the [preview model](preview.md), so you can change a color, a size or a module's setting and see the result before you save. The files stay the ones you wrote: the shell reloads them when you save, and `tesserae-shell check` still tells you what is wrong.
