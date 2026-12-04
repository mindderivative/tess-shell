# Build your own shell

This chapter is for making a shell of your own, from nothing to a desktop you use every day. It starts from **the starter**: one folder with everything the shell ships, working together, to run as it is and then take apart.

## The starter

The starter is a complete configuration folder: a `settings.tdl` with the Default stylesheet and the keys that work from anywhere, and one shell file with

* a **top bar**: the launcher button, the desktops, the windows, then at the right the CPU, memory and disk meters, sound, network, battery, a note pad and the clock with its calendar;
* a **bottom bar**: a button that shows and hides a drop-down terminal, a button that runs a command, and two status fields read from a server (the homelab's status page);
* two **on-screen displays**, for the volume and for the screen brightness, that show themselves when the value changes;
* a **drop-down terminal**, a Panel at the top that takes the keyboard while it is shown.

Meta+Space shows and hides the launcher, F12 the terminal, and the volume keys change the volume. Two fields in the bottom bar read `http://192.168.4.202:9100` (a homelab's status page): change the host to yours, or delete them; a field whose source cannot be read shows a dash and says so in its tooltip, and nothing else happens. `tesserae-shell check` lists every source a file reads.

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
# The homelab fields read http://192.168.4.202:9100: change the host to yours (a field whose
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
                            Monitor { Source: "http://192.168.4.202:9100/status.json", Source_Path: "/cpu/percent", Label: "Server CPU", Unit: "%", Interval: 15 }
                            Monitor { Source: "http://192.168.4.202:9100/forgejo.json", Source_Path: "/forgejo_up", Label: "Forgejo", True_Text: "up", False_Text: "down", Interval: 15 }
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

Copy it into your configuration folder (only into an empty one: it replaces nothing you have) and start the shell. Everything in it is yours to change: the shell reloads a file about 200 ms after you save it, `tesserae-shell check` says what is wrong, and the pieces are explained on the pages for [surfaces](surfaces.md), [modules](modules.md), [keyboard and shortcuts](keyboard.md) and [settings](settings.md).
