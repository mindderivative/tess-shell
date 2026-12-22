# The TDL reference

Every block, key, choice and default a shell file accepts, as the loader itself reads them. This page is generated from the schema export (`tesserae-shell schema --json`; [how that is made and what it versions](schema.md)): nothing here is typed by hand, so it cannot list a key the loader refuses or miss one it accepts. For how to use the keys, read the [user guide](../guide/index.md); this page is the lookup.

A value is written as the *Value* column says: a number, a word from a list, a length (`12`, `50%`, `EXPAND`), a color, a `$token`, or a slot `<| expression |>` where the key allows one. *Default* is what the engine reads on a block that does not write the key.

## Surfaces and structure

The root blocks of a shell file: the shell, its monitors, the surfaces (Bar, Panel, Popup, Tooltip, Frame) and their parts, the stylesheet and the module file.

<!-- BEGIN generated: tdl-roots -->
### Shell

The root block of a shell file: monitors.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Focus_Order` | list of text | none |  | The surfaces that come first, in this order, when focus moves between surfaces (Next_Focus, Previous_Focus, and the first surface of shortcut mode with no Frame): a Name or a list of them, a Frame's strip as &lt;Frame>.&lt;side>. The other surfaces follow in the order of the file. |

Inside it: `Monitor`.

```tdl
Shell {
    Monitor { Name: Main, Index: default, Children { } }
}
```

### Monitor

One monitor, chosen by Connector, Description or Index, and the surfaces on it.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Name` | name | none | yes | The unique name of this block in the shell: letters, digits and _, starting with a letter. Actions and Attach_To refer to it. |
| `Index` | number or `default` | none |  | The position of the monitor (0, 1, ...) or default for the ones nothing else names. |
| `Connector` | text | none |  | The connector of the monitor, such as DP-1. |
| `Description` | text | none |  | The description of the monitor, as the compositor reports it. |

Inside it: `Bar`, `Panel`, `Popup`, `Frame`.

```tdl
Monitor {
    Name: Main
    Index: default
    Children {
        Bar { Name: Top_Bar, Edge: TOP, Width: EXPAND, Height: 32 }
    }
}
```

### Imported_Shell

The root block of a shell file made to be imported: surface blocks and Import lines, no Monitor. A Monitor's Children write Import: Top_Shell.tdl (one file or a list, a path relative to the file that writes it, inside the configuration folders), and the surfaces of the file come in at that position, on that Monitor. A file is imported once into a shell, because a Name is unique across it; imports nest, and a circle is an error.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|

Inside it: `Bar`, `Panel`, `Popup`, `Frame`.

```tdl
Shell {
    Bar { Name: Bottom_Bar, Edge: BOTTOM, Width: EXPAND, Height: 24 }
    Import: More_Shell.tdl
}
```

### Bar

A strip along a screen edge that reserves its space.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Name` | name | none | yes | The unique name of the Bar; required. |
| `Edge` | `TOP` `BOTTOM` `LEFT` `RIGHT` | none | yes | The screen edge the Bar attaches to. |
| `Width` | length | none | yes | The Bar's width: pixels, a percentage, AUTO or EXPAND (edge to edge along the Edge). |
| `Height` | length | none | yes | The Bar's height: pixels, a percentage, AUTO or EXPAND (edge to edge along the Edge). |
| `Layer` | `BOTTOM` `TOP` `OVERLAY` | `TOP` |  | The layer the Bar is drawn in: BOTTOM, TOP or OVERLAY. |
| `Alignment` | `START` `CENTER` `END` | none |  | Where a Bar shorter than the edge sits along it: START, CENTER or END; no effect on an EXPAND axis. |
| `Offset` | number | none |  | Moves the Bar along its edge, in pixels, forward or back. |
| `Gap` | number | `0` |  | The space between the screen edge and the Bar, in pixels; the reserved space includes it. |
| `Reserve` | true or false | `true` |  | Whether the Bar keeps its space free of windows (its size across the edge plus the Gap). |
| `Min_Width` | length | none |  | The least width of the Bar, in pixels. |
| `Min_Height` | length | none |  | The least height of the Bar, in pixels. |
| `Max_Width` | length | none |  | The greatest width of the Bar, in pixels. |
| `Max_Height` | length | none |  | The greatest height of the Bar, in pixels. |
| `Keyboard` | `NONE` `ON_DEMAND` | `NONE` |  | Whether the Bar takes the keyboard: NONE never (Tab does nothing in it), ON_DEMAND on a click. |
| `Tab_Index` | whole number | none |  | Only 0 is accepted, and it changes nothing: the order Tab (and Shift+Tab) follows is the order of the file. A number above 0 is an error; tesserae-shell migrate rewrites a file that has one (a surface's goes into Focus_Order on the Shell). |
| `Shortcut_Mode` | true or false | `false` |  | Whether this surface is the one in shortcut mode: the shell's keyboard mode, entered with Enter_Shortcut_Mode, in which the shortcut keys act on the surfaces (Next_Focus, Previous_Focus, Set_Shortcut_Mode, Exit_Shortcut_Mode). At most one surface is true at a time: setting one true sets every other false, and writing it false on the one that is true leaves the mode. Written true on a surface it makes the shell start in the mode on that surface; two surfaces written true are a warning and the first keeps it. |
| `Visible` | true or false | none |  | Starts the Bar shown (true) or hidden (false). A hidden Bar reserves no space; Show, Hide and Toggle (and a Show_, Hide_ or Toggle_ shortcut) change it. |
| `Auto_Hide` | true or false | none |  | Slides the Bar out past its screen edge when the pointer has left it for Auto_Hide_Delay, leaving a 1 px hover strip that brings it back; the Bar gives its space back while it is out. Off by default: write true to opt in. A Bar that has the keyboard, or a Popup of its own open, stays. |
| `Auto_Hide_Delay` | number | none |  | How long the pointer is away before the Bar hides, in milliseconds (default 1000). |
| `Density` | `DEFAULT` `COMPACT` `DENSE` | none |  | The density level of the sizes this block (a surface, or any block in it) and everything under it read: DEFAULT, COMPACT or DENSE (Spacing and Density). Left out, the nearest ancestor's applies, then the surface's, then the app density (Appearance.Density). A number written on a block wins over any level. A Popup takes its own Density, else its opener's, else the app density. |
| `Padding` | sides | none |  | Space between the Bar's children and its sides: a number or four sides (left, top, right, bottom). It is inside the Bar's Width and Height. |
| `Animation` | block | none |  | How an Auto_Hide Bar slides out and comes back: an Animation block with Type (SLIDE, FADE or NONE) and Duration. A Bar with no Animation slides for 200 ms; the desktop's reduced-motion setting makes every Bar change at once. |

Not built yet (the loader says so if you write them): `Exclusive_Zone`, `Input_Region`, `Attach_To`, `Meld`, `Text_Rotation`, `Class`.

A `Style { }` block of a Bar takes: `Background`, `Fill`, `Opacity`, `Elevation`, `Shadows`, `Shadow_Bleed`.

Inside it: any block (see the table of blocks on page 3).

```tdl
Bar {
    Name: Top_Bar
    Edge: TOP
    Width: EXPAND
    Height: 32
    Style { Background: $color.surface }
    Children { Text { Text: "Hello" } }
}
```

### Panel

A surface placed by anchors or against a target; a launcher, an OSD, a dock. Width and Height size it, or Depth and Length with Meld: true.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Name` | name | none | yes | The unique name of the Panel; Show, Hide, Toggle and Attach_To use it. |
| `Density` | `DEFAULT` `COMPACT` `DENSE` | none |  | The density level of the sizes this block (a surface, or any block in it) and everything under it read: DEFAULT, COMPACT or DENSE (Spacing and Density). Left out, the nearest ancestor's applies, then the surface's, then the app density (Appearance.Density). A number written on a block wins over any level. A Popup takes its own Density, else its opener's, else the app density. |
| `Layer` | `BOTTOM` `TOP` `OVERLAY` | `TOP` |  | The layer the Panel is drawn in: BOTTOM, TOP or OVERLAY. |
| `Anchor` | list of `TOP` `BOTTOM` `LEFT` `RIGHT` | none |  | The screen edges the Panel is anchored to: one or a list; none is a floating Panel centerd by the compositor. |
| `Inset` | sides | `0` |  | The distance from the anchored edges: one number, four (left, top, right, bottom) or named sides. |
| `Width` | length | none | one of | The Panel's width in pixels or a percentage, or AUTO: the width of its content, padding included, followed while the Panel is open (not with Attach_To, Movable or Meld, or between two opposite anchors). EXPAND is not built. 0 stretches between two opposite anchors. |
| `Height` | length | none | one of | The Panel's height in pixels or a percentage, or AUTO: the height of its content, padding included, followed while the Panel is open (not with Attach_To, Movable or Meld, or between two opposite anchors). EXPAND is not built. 0 stretches between two opposite anchors. |
| `Max_Width` | length | none |  | The greatest width of a Panel whose Width is AUTO, in pixels. |
| `Max_Height` | length | none |  | The greatest height of a Panel whose Height is AUTO, in pixels; content beyond it is clipped, so put it in a scroll view. |
| `Keyboard` | `NONE` `ON_DEMAND` `EXCLUSIVE` | `NONE` |  | Whether the Panel takes the keyboard: NONE never, ON_DEMAND on a click, EXCLUSIVE all keys. |
| `Input_Region` | `AUTO` | none |  | Which part of the Panel takes the pointer: [] none, AUTO the drawn shapes; leaving it out is the whole Panel. |
| `Visible` | true or false | `true` |  | Starts the Panel shown (true) or hidden (false). |
| `Hide_After` | number | none |  | Hides the Panel after this many milliseconds; showing it again restarts the time. |
| `Attach` | `LEFT` `RIGHT` `TOP` `BOTTOM` | none |  | The edge of the target the Panel meets (needs Attach_To). |
| `Gap` | number | `0` |  | The space between the Panel and its target, in pixels (with Attach_To). |
| `Alignment` | `START` `CENTER` `END` | `CENTER` |  | How the Panel lines up along the edge it shares with its target: START, CENTER or END (with Attach_To). |
| `Movable` | true or false | `false` |  | Lets the pointer move the Panel; its position is saved. |
| `Meld` | true or false | `false` |  | True draws the Panel inside the Frame it is attached to; needs Attach_To a Frame. |
| `Content_Fade` | true or false | `true` |  | Whether the content's opacity follows the slide of the Panel. |
| `Depth` | length | none | one of | The extent of a Panel with Meld: true away from the Frame's edge. |
| `Length` | length | none | one of | The extent of a Panel with Meld: true along the Frame's edge. |
| `Shortcut` | key | none |  | The global key that toggles the Panel or Frame, written as Meta+Space; the same as Toggle_&lt;Name> in Shortcuts. The Shortcuts entry wins when both are written. |
| `Tab_Index` | whole number | none |  | Only 0 is accepted, and it changes nothing: the order Tab (and Shift+Tab) follows is the order of the file. A number above 0 is an error; tesserae-shell migrate rewrites a file that has one (a surface's goes into Focus_Order on the Shell). |
| `Shortcut_Mode` | true or false | `false` |  | Whether this surface is the one in shortcut mode: the shell's keyboard mode, entered with Enter_Shortcut_Mode, in which the shortcut keys act on the surfaces (Next_Focus, Previous_Focus, Set_Shortcut_Mode, Exit_Shortcut_Mode). At most one surface is true at a time: setting one true sets every other false, and writing it false on the one that is true leaves the mode. Written true on a surface it makes the shell start in the mode on that surface; two surfaces written true are a warning and the first keeps it. |
| `Padding` | sides | none |  | Space between the children and the Panel's sides: a number or four sides (left, top, right, bottom). Not for a Panel with Meld: true. It is inside the Panel's Width and Height, or added to a content-sized one. |
| `Attach_To` | name of a surface | none |  | The Name of the Bar, Panel or Frame this Panel is placed against. |
| `Animation` | block | none |  | How the Panel comes and goes: an Animation block with Type and Duration. |
| `Peek` | block | none |  | Makes a melded Panel rest as a tab of Size pixels that comes out when asked. |

Not built yet (the loader says so if you write them): `Open_With_Target`, `Exclusive_Zone`, `Margin`, `Class`.

A `Style { }` block of a Panel takes: `Background`, `Fill`, `Opacity`, `Elevation`, `Shadows`, `Shadow_Bleed`, `Corner_Radius`, `Border_Width`, `Border_Color`.

Events it raises: `On_Open`, `On_Close`, `On_Visible`, `On_Hidden`, `On_Toggle`, `On_Anim_Start`, `On_Anim_End`.

Inside it: any block (see the table of blocks on page 3).

```tdl
Panel {
    Name: Launcher
    Anchor: [TOP, LEFT]
    Inset: [8, 40, 0, 0]
    Width: 320
    Height: 400
    Visible: false
    Children { Text { Text: "Apps" } }
}
```

### Popup

A surface that opens from a block: a menu or a tooltip.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Name` | name | none | yes | The unique name of the Popup; Show, Toggle and Tooltip use it. |
| `Density` | `DEFAULT` `COMPACT` `DENSE` | none |  | The density level of the sizes this block (a surface, or any block in it) and everything under it read: DEFAULT, COMPACT or DENSE (Spacing and Density). Left out, the nearest ancestor's applies, then the surface's, then the app density (Appearance.Density). A number written on a block wins over any level. A Popup takes its own Density, else its opener's, else the app density. |
| `Attach` | `LEFT` `RIGHT` `TOP` `BOTTOM` | `BOTTOM` |  | The edge of the block it opens from that the Popup meets. |
| `Alignment` | `START` `CENTER` `END` | `START` |  | How the Popup lines up along the edge it shares with the block: START, CENTER or END. |
| `Gap` | number | `0` |  | The space between the block and the Popup, in pixels. |
| `Adjust` | list of `FLIP_X` `FLIP_Y` `SLIDE_X` `SLIDE_Y` `RESIZE_X` `RESIZE_Y` | `[FLIP_Y, SLIDE_X]` |  | What the compositor may do to keep the popup on screen: one or a list of FLIP_X, FLIP_Y, SLIDE_X, SLIDE_Y, RESIZE_X, RESIZE_Y; [] asks for nothing. |
| `Width` | length | none |  | The Popup's width in pixels or AUTO. |
| `Height` | length | none |  | The Popup's height in pixels or AUTO. |
| `Max_Width` | length | `300` |  | The greatest width of the Popup, in pixels. |
| `Max_Height` | length | `400` |  | The greatest height of the Popup, in pixels, or a percentage (above 0, at most 100) of the output's height; a taller content scrolls. |
| `Focus` | true or false | `true` |  | Takes the keyboard and the pointer while open. |
| `Tooltip` | true or false | `false` |  | Makes the Popup a tooltip: it takes no focus, opens when the pointer enters the block and closes when it leaves. |
| `Open_On_Enter` | true or false | `false` |  | Opens when the pointer enters the block it is the tooltip of. |
| `Enter_Delay` | number | `500` |  | How long the pointer rests before it opens, in milliseconds. |
| `Close_On_Exit` | true or false | `false` |  | Closes when the pointer leaves. |
| `Exit_Delay` | number | `150` |  | How long the pointer is away before it closes, in milliseconds. |
| `Animation` | block | none |  | How the Popup opens and closes: an Animation block with Type FADE or NONE (the default) and Duration (200 ms). SLIDE is not built. Reduced motion shows and hides it at once. |

Not built yet (the loader says so if you write them): `Attach_To`.

A `Style { }` block of a Popup takes: `Background`, `Fill`, `Opacity`, `Elevation`, `Shadows`, `Shadow_Bleed`, `Corner_Radius`, `Border_Width`, `Border_Color`.

Inside it: any block (see the table of blocks on page 3).

```tdl
Popup {
    Name: Tray_Menu
    Attach: BOTTOM
    Alignment: START
    Children { Text { Text: "Menu" } }
}
```

### Tooltip

An inline Popup that is a tooltip, written inside a block or a module call.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Density` | `DEFAULT` `COMPACT` `DENSE` | none |  | The density level of the sizes this block (a surface, or any block in it) and everything under it read: DEFAULT, COMPACT or DENSE (Spacing and Density). Left out, the nearest ancestor's applies, then the surface's, then the app density (Appearance.Density). A number written on a block wins over any level. A Popup takes its own Density, else its opener's, else the app density. |
| `Attach` | `LEFT` `RIGHT` `TOP` `BOTTOM` | none |  | The edge of the target the surface meets: LEFT, RIGHT, TOP or BOTTOM. |
| `Alignment` | `START` `CENTER` `END` | none |  | Where the surface sits along the edge it shares: START, CENTER or END. |
| `Gap` | number | none |  | The space between the surface and what it is placed against, in pixels. |
| `Adjust` | list of `FLIP_X` `FLIP_Y` `SLIDE_X` `SLIDE_Y` `RESIZE_X` `RESIZE_Y` | none |  | What the compositor may do to keep the popup on screen: one or a list of FLIP_X, FLIP_Y, SLIDE_X, SLIDE_Y, RESIZE_X, RESIZE_Y; [] asks for nothing. |
| `Width` | length | none |  | The width: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free space). |
| `Height` | length | none |  | The height: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free space). |
| `Max_Width` | length | none |  | The greatest width the block may resolve to, in pixels or a percentage. |
| `Max_Height` | length | none |  | The greatest height the block may resolve to, in pixels or a percentage. |
| `Focus` | true or false | none |  | Takes the keyboard and the pointer while open. |
| `Open_On_Enter` | true or false | none |  | Opens when the pointer enters the block it is the tooltip of. |
| `Enter_Delay` | number | none |  | How long the pointer rests before it opens, in milliseconds. |
| `Close_On_Exit` | true or false | none |  | Closes when the pointer leaves. |
| `Exit_Delay` | number | none |  | How long the pointer is away before it closes, in milliseconds. |
| `Animation` | block | none |  | How the surface comes and goes: an Animation block with Type and Duration. |

Not built yet (the loader says so if you write them): `Attach_To`.

A `Style { }` block of a Tooltip takes: `Background`, `Fill`, `Opacity`, `Elevation`, `Shadows`, `Shadow_Bleed`, `Corner_Radius`, `Border_Width`, `Border_Color`.

Inside it: any block (see the table of blocks on page 3).

### Frame

A ring around the output, with strips along its sides that hold blocks.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Name` | name | none | yes | The unique name of the Frame; Attach_To of a melded Panel uses it. |
| `Layer` | `TOP` | none |  | The layer the Frame is drawn in; only TOP is built. |
| `Thickness` | sides | none | yes | The thickness of the Frame's ring: one number, four (left, top, right, bottom) or named sides. |
| `Margin` | sides | `0` |  | Space around the Frame's ring: one number, four or named sides. |
| `Corner_Radius` | radius | `0` |  | The radius of the outer corners of the ring: one number or four from the top-left clockwise. |
| `Inner_Radius` | radius | `0` |  | The radius of the corners of the opening inside the ring: one number or four from the top-left clockwise. |
| `Visible` | true or false | `true` |  | Starts the Frame shown (true) or hidden (false). |
| `Padding` | sides | `0` |  | Space between a strip's children and its sides, for every strip. |
| `Keyboard` | `NONE` `ON_DEMAND` | `NONE` |  | Whether the Frame's surface takes the keyboard: NONE or ON_DEMAND. |
| `Tab_Index` | whole number | none |  | Only 0 is accepted, and it changes nothing: the order Tab (and Shift+Tab) follows is the order of the file. A number above 0 is an error; tesserae-shell migrate rewrites a file that has one (a surface's goes into Focus_Order on the Shell). |
| `Shortcut` | key | none |  | The global key that toggles the Panel or Frame, written as Meta+Space; the same as Toggle_&lt;Name> in Shortcuts. The Shortcuts entry wins when both are written. |
| `Shortcut_Mode` | true or false | `false` |  | Whether this surface is the one in shortcut mode: the shell's keyboard mode, entered with Enter_Shortcut_Mode, in which the shortcut keys act on the surfaces (Next_Focus, Previous_Focus, Set_Shortcut_Mode, Exit_Shortcut_Mode). At most one surface is true at a time: setting one true sets every other false, and writing it false on the one that is true leaves the mode. Written true on a surface it makes the shell start in the mode on that surface; two surfaces written true are a warning and the first keeps it. |
| `Inner_Border` | block | none |  | A line along the inside of the ring: a block with Width and Color. |
| `Outer_Border` | block | none |  | A line along the outside of the ring: a block with Width and Color. |
| `Edges` | block | none |  | The sides of the Frame that have their own thickness or are strips: a block with Left, Top, Right and Bottom. |

Not built yet (the loader says so if you write them): `Children`, `Border_Tile`, `Meld`, `Exclusive_Zone`, `Input_Region`, `Class`.

A `Style { }` block of a Frame takes: `Background`, `Border_Width`, `Border_Color`, `Opacity`, `Elevation`, `Shadows`, `Shadow_Bleed`.

```tdl
Frame {
    Name: Screen_Frame
    Thickness: 8
    Corner_Radius: 12
    Style { Background: $color.surface }
}
```

### Edges

The sides of a Frame that have a thickness of their own or are strips.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|

Inside it: `Left`, `Top`, `Right`, `Bottom`.

### Edge

One side of a Frame: its thickness, padding and, with Children, a strip.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Name` | name | none |  | The target of Show, Hide and Toggle; only a strip with a Peek has one. |
| `Thickness` | number | none |  | The thickness of this side's strip in pixels, replacing the Frame's for this side (the full extent of a strip with a Peek). |
| `Padding` | sides | none |  | Space between the strip's children and its sides, replacing the Frame's. |
| `Content_Fade` | true or false | `true` |  | Whether the strip's children fade with its slide. |
| `Tab_Index` | whole number | none |  | Only 0 is accepted, and it changes nothing: the order Tab (and Shift+Tab) follows is the order of the file. A number above 0 is an error; tesserae-shell migrate rewrites a file that has one (a surface's goes into Focus_Order on the Shell). |
| `Shortcut_Mode` | true or false | `false` |  | Whether this surface is the one in shortcut mode: the shell's keyboard mode, entered with Enter_Shortcut_Mode, in which the shortcut keys act on the surfaces (Next_Focus, Previous_Focus, Set_Shortcut_Mode, Exit_Shortcut_Mode). At most one surface is true at a time: setting one true sets every other false, and writing it false on the one that is true leaves the mode. Written true on a surface it makes the shell start in the mode on that surface; two surfaces written true are a warning and the first keeps it. |
| `Peek` | block | none |  | Makes the strip rest as a sliver of Size pixels that comes out when asked; needs Children. |

Inside it: any block (see the table of blocks on page 3).

### Border

A line around the Frame's opening or outside: a width and a color.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Width` | number | none | yes | The width of the border line, in pixels, 0 or more. |
| `Color` | color | none | yes | The color of the border line, a color or a theme token. |

```tdl
Inner_Border { Width: 2, Color: "#ffffff22" }
```

### Animation

How a Panel comes and goes.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Type` | `SLIDE` `FADE` `NONE` | `SLIDE` |  | How the Panel or the Bar comes and goes: SLIDE, FADE or NONE. |
| `Duration` | milliseconds | `200` |  | How long it takes, in milliseconds; 0 is no animation. |

```tdl
Animation { Type: SLIDE, Duration: 200 }
```

### Peek

Makes a melded Panel rest as a tab that comes out when asked.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Size` | number | `24` |  | How many pixels of the Panel show at rest, 1 or more and below its Depth. |
| `Enter_Delay` | milliseconds | `150` |  | How long the pointer rests before it opens, in milliseconds. |
| `Exit_Delay` | milliseconds | `300` |  | How long the pointer is away before it closes, in milliseconds. |
| `Trigger` | `HOVER` `CLICK` `DRAG` | `HOVER` |  | What opens it: HOVER, CLICK or DRAG. |
| `Handle` | `AUTO` `NONE` `DOTS` `BAR` `CHEVRON` | `AUTO` |  | The icon on its tab: AUTO, NONE, DOTS, BAR or CHEVRON. |
| `Handle_Opacity` | number | `0.6` |  | How bright the handle is at rest, from 0 to 1; hover raises it. |
| `Slide_From` | `TOP` `RIGHT` `BOTTOM` `LEFT` | none |  | For a Panel in a Frame corner: the edge it slides out of. |

```tdl
Peek { Size: 24, Enter_Delay: 150, Exit_Delay: 300, Trigger: HOVER }
```

### Edge_Peek

Makes a strip rest as a sliver that comes out when asked.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Size` | number | `24` |  | How many pixels of the strip show at rest, 1 or more and below the strip's thickness. |
| `Enter_Delay` | milliseconds | `150` |  | How long the pointer rests before it opens, in milliseconds. |
| `Exit_Delay` | milliseconds | `300` |  | How long the pointer is away before it closes, in milliseconds. |
| `Trigger` | `HOVER` `CLICK` `DRAG` | `HOVER` |  | What opens it: HOVER, CLICK or DRAG. |
| `Handle` | `AUTO` `NONE` `DOTS` `BAR` `CHEVRON` | `AUTO` |  | The icon on its tab: AUTO, NONE, DOTS, BAR or CHEVRON. |
| `Handle_Opacity` | number | `0.6` |  | How bright the handle is at rest, from 0 to 1; hover raises it. |

### Sides

Named sides: Left, Top, Right and Bottom; a side left out is 0.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Left` | number | none |  | The left side; unnamed sides are 0. |
| `Top` | number | none |  | The top side; unnamed sides are 0. |
| `Right` | number | none |  | The right side; unnamed sides are 0. |
| `Bottom` | number | none |  | The bottom side; unnamed sides are 0. |

### Shadows

A list of shadows, the first on top.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|

Inside it: `Shadow`.

### Shadow

One shadow: a color, an offset, a blur and a spread.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Color` | color | none | yes | The color of the shadow, with its alpha. |
| `X` | number | none |  | The shadow's offset to the right, in pixels. |
| `Y` | number | none |  | The shadow's offset downward, in pixels. |
| `Blur` | number | none |  | How far the shadow's edge softens, in pixels, 0 or more. |
| `Spread` | number | none |  | How much the shadow grows beyond the block, in pixels. |

### Stylesheet

The root block of a stylesheet file: rules.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|

Inside it: `Rule`.

```tdl
Stylesheet {
    Rule { Selector: "Text", Foreground: $color.on_surface }
}
```

### Rule

One rule: a Selector and the style keys to apply to what it selects.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Selector` | text | none | yes | What the rule styles: a block type, a .class, a #name or a Module::part, with an optional :state. |

A `Style { }` block of a Rule takes: `Transition`, `Duration`, `Easing`, `Background`, `Border_Width`, `Border_Color`, `Corner_Radius`, `Padding`, `Margin`, `Opacity`, `Elevation`, `Shadows`, `Hover_Layer`, `Pressed_Layer`, `Focus_Layer`, `Outline_Width`, `Outline_Offset`, `Outline_Color`, `Hover_Layer_Ms`, `Pressed_Layer_Ms`, `Focus_Layer_Ms`, `Spacing`, `Foreground`, `Font_Family`, `Font_Size`, `Font_Weight`, `Line_Height`, `Text_Align`, `Overflow`, `Fill`, `Scrollbar_Width`, `Scrollbar_Hit_Width`, `Scrollbar_Margin`, `Scrollbar_Min_Length`, `Scrollbar_Gutter`, `Scrollbar_Radius`, `Scrollbar_Opacity`, `Scrollbar_Opacity_Hover`, `Scrollbar_Opacity_Drag`, `Scrollbar_Fill`, `Scrollbar_Fill_Hover`, `Scrollbar_Fill_Drag`, `Scrollbar_Track_Fill`, `Scroll_Wheel_Notch`, `Scroll_Key_Line`, `Scroll_Page_Fraction`, `Scrollbar_Show`, `Placeholder_Foreground`, `Density`.

```tdl
Rule { Selector: "Text", Foreground: $color.on_surface }
```

### Style

The root block of a style file, or a module's inline Style: classes and per-type defaults.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|

Inside it: any block (see the table of blocks on page 3).

### Classes

The named classes of a style.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|

### Class

One class: Kind names the block type it is for, and the style keys of that block follow.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Kind` | `Box` `FlexBox` `Text` `Rectangle` `ScrollBox` `Spacer` `Terminal` `SVG` `Bitmap` `Circle` `Ring` `Path` `Marquee` `TextField` | none | yes | The block type this class is for; its style keys are that block's. |

### Module

The root block of a module file: params and one layout.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|

Inside it: any block (see the table of blocks on page 3).

### Manifest

What the module says it needs and does, for the reader and for `check`: declared names, not enforced (the shell does not limit a module to them; a module is your own trusted code).

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|

Inside it: `Needs`, `Capabilities`.

### Needs

What the module needs from the system: Commands (programs, looked up on the path), Services (D-Bus names, `session:` or `system:` prefix, default session) and Compositor. `check` warns for each that is missing.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Commands` | list of text | none |  | Programs the module starts; each is looked up on the path. |
| `Services` | list of text | none |  | D-Bus names the module talks to, `session:` or `system:` in front (default session). `check` asks the bus daemon who owns the name; it never calls the service. |
| `Compositor` | `ANY` `KWIN` | `ANY` |  | The compositor it works on: ANY or KWIN. |

### Capabilities

What the module says it does: Network, Process and the Files outside its own folder it reads or writes. `status` lists the names. A label, not a guarantee.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Network` | true or false | `false` |  | The module opens network connections (default false). |
| `Process` | true or false | `false` |  | The module starts processes (default false). |
| `Files` | list of text | none |  | Paths outside the module's own folder it reads or writes; no secret values. |

### Params

The params a module accepts.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|

### Receives

Which block of the module's layout takes each event written on a call: Receives { On_Changed: Field }. An event it does not name goes to the root block.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|

### Events

The events the module raises itself (ctx.emit): one block per event with a Description; a call binds one as On_ and its name.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|

### Values

The values the module sends (ctx.send), which the slots of its layout read by name: one block per value with a Type and a Description; a list or map may describe its keys in Fields.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|

### Param

One param: its type and, optionally, its default.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Type` | `string` `number` `boolean` `path` `icon` | none | yes | The kind of value the param takes: string, number, boolean, path or icon. |
| `Default` | text | none |  | The value used when a call gives none; a param with none is required. |

<!-- END generated: tdl-roots -->

## Blocks

The blocks that draw and lay out: each with its keys, the keys of its `Style { }` block, the events it raises and what may go inside it.

<!-- BEGIN generated: tdl-blocks -->
### Box

A plain container; its children are placed by their own keys.

```tdl
Box {
    Width: 100
    Height: 24
    Style { Background: $color.surface_raised }
}
```

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Name` | name | none |  | The unique name of this block in the shell: letters, digits and _, starting with a letter. Actions and Attach_To refer to it. |
| `Part` | name | none |  | In a module's layout: names a part of the module that a stylesheet addresses as Module::part; unique in the module. |
| `Class` | list of name | none |  | One style class name, or a list of them; the rules of those classes apply to the block. |
| `Tooltip` | tooltip | none |  | What opens when the pointer rests on the block: the Name of a Popup, a short text or an inline Tooltip block. |
| `Density` | `DEFAULT` `COMPACT` `DENSE` | none |  | The density level of the sizes this block (a surface, or any block in it) and everything under it read: DEFAULT, COMPACT or DENSE (Spacing and Density). Left out, the nearest ancestor's applies, then the surface's, then the app density (Appearance.Density). A number written on a block wins over any level. A Popup takes its own Density, else its opener's, else the app density. |
| `Key` | text | none |  | The name of an entry of a list in a module's layout; an entry of a For has its repeater's key unless it writes one. A For may name several variables (For i, item In &lt;\| enumerate(items) \|>): each item is unpacked over them. |
| `Visible` | true or false | `true` |  | False hides the block from everyone, assistive technology included, and it takes no space. |
| `Enabled` | true or false | `true` |  | False disables the block: it ignores input, takes the disabled style state and is announced as disabled. |
| `Width` | length | `AUTO` |  | The width: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free space). |
| `Height` | length | `AUTO` |  | The height: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free space). |
| `Min_Width` | length | none |  | The least width the block may resolve to, in pixels or a percentage. |
| `Min_Height` | length | none |  | The least height the block may resolve to, in pixels or a percentage. |
| `Max_Width` | length | none |  | The greatest width the block may resolve to, in pixels or a percentage. |
| `Max_Height` | length | none |  | The greatest height the block may resolve to, in pixels or a percentage. |
| `Aspect_Ratio` | number | none |  | The width over the height, above 0; the other side follows from it. |
| `Margin` | sides | `0` |  | Transparent space around the block: one number or four (left, top, right, bottom). |
| `Flex_Grow` | number | `0` |  | How much of the free space along the parent's flex axis the block takes, relative to its siblings. |
| `Flex_Shrink` | number | `1` |  | How much the block gives up, relative to its siblings, when the parent is too small. |
| `Align_Self` | `START` `CENTER` `END` `STRETCH` | none |  | Where this block sits across its parent's flex axis, replacing the parent's Align_Items. |
| `Z_Index` | whole number | `0` |  | The paint order among siblings; a higher number paints later, on top. |
| `Label` | text | none |  | The name assistive technology reads aloud; a text node's words are not exposed alone, so the block carries the label. |
| `Tooltip_When_Disabled` | true or false | none |  | Lets a disabled block open its tooltip; without it a disabled block opens none. |
| `Tooltip_When_Cut` | true or false | none |  | Opens the block's tooltip only while a Text inside it is cut short (it does not fit its width); put it, with the Tooltip, on the block around the Text, since a Text raises no pointer events. |
| `A11y_Hidden` | true or false | `false` |  | Hides the block from assistive technology while it stays visible. |
| `Opacity` | number | `1` |  | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |
| `Position` | `RELATIVE` `ABSOLUTE` | `RELATIVE` |  | RELATIVE lays the block out in its parent; ABSOLUTE takes it out of the layout and places it by Left, Top, Right and Bottom. |
| `Left` | length | `AUTO` |  | The inset of an absolute block from its parent's left side. |
| `Top` | length | `AUTO` |  | The inset of an absolute block from its parent's top side. |
| `Right` | length | `AUTO` |  | The inset of an absolute block from its parent's right side. |
| `Bottom` | length | `AUTO` |  | The inset of an absolute block from its parent's bottom side. |
| `Translate_X` | number | `0` |  | Moves the painted block sideways without changing the layout. |
| `Translate_Y` | number | `0` |  | Moves the painted block up or down without changing the layout. |
| `Scale` | number | `1` |  | Scales the painted block around its center; 1 is its own size. |
| `Rotation` | number | `0` |  | Rotates the painted block, in degrees. |
| `Clip_Children` | true or false | `false` |  | Clips the children to the block; the block's own paint is not clipped. |
| `Role` | `BUTTON` `CHECKBOX` `RADIO` `SWITCH` `SLIDER` `PROGRESSBAR` `LINK` `TEXTBOX` `TAB` `TABLIST` `TABPANEL` `MENU` `MENUITEM` `DIALOG` `ALERT` `LIST` `LISTITEM` `LISTBOX` `OPTION` `TREE` `TREEITEM` `HEADING` `IMG` `GROUP` `NONE` `SEPARATOR` | none |  | What assistive technology announces the block as. |
| `Description` | text | none |  | A longer description for assistive technology; the text of a Tooltip (the text form, or the one Text of an inline Tooltip { }) is also the description, because the open tip is hidden from assistive technology. |
| `Live` | `POLITE` `ASSERTIVE` | none |  | Announces changes of the block: POLITE waits for a pause, ASSERTIVE interrupts. |
| `Focusable` | true or false | `false` |  | Whether the block takes keyboard focus. A block that takes input is focusable unless it says false: a Button, a Toggle, a Checkbox, a Slider, a List, a Menu and a TextField (a List and a Menu are one stop each); a disabled block takes none, nor does one that is not visible or sits in a closed Expander. Keyboard focus shows as a ring made of a shadow, so only a block that takes Shadows (a Box, FlexBox, Rectangle, ScrollBox or TextField) shows one: put Focusable on one of those, not on a Text, an SVG or a shape. |
| `Tab_Index` | whole number | none |  | Only 0 is accepted, and it changes nothing: the order Tab (and Shift+Tab) follows is the order of the file. A number above 0 is an error; tesserae-shell migrate rewrites a file that has one (a surface's goes into Focus_Order on the Shell). |
| `Reorder_Row` | true or false | `false` |  | Marks the block as a row of a Reorderable list (needed with Reorder_Items: MARKED). |
| `Reorder_Exempt` | true or false | `false` |  | A press on this row starts no drag (it has its own use of the press); Alt and an arrow still move it. |
| `Reorder_Handle` | true or false | `false` |  | Once any part of a row has it, only a press on such a part starts the row's drag. |
| `Value` | text or number | none |  | The accessible value of a control, a number or a string; set by a module, not written in a shell file. |
| `Value_Min` | number | none |  | The least value of a control, for assistive technology; set by a module. |
| `Value_Max` | number | none |  | The greatest value of a control, for assistive technology; set by a module. |
| `Value_Step` | number | none |  | The step of a control's value, for assistive technology; set by a module. |
| `Value_Text` | text | none |  | The value of a control in words for assistive technology ('45 percent', '1:23 of 3:45'); set by a module. |
| `Checked` | true or false | none |  | Whether the block is checked, for a toggle or a checkbox; set by a module. |
| `Selected` | true or false | none |  | Whether the block is the selected entry of a list; set by a module. |
| `Expanded` | true or false | none |  | Whether the block's submenu or section is open; set by a module. |
| `Toggles` | true or false | `false` |  | Makes a click flip Checked and raise On_Changed: the block acts as a toggle or a checkbox. |
| `Selection_Mode` | `NONE` `SINGLE` `MULTIPLE` | `NONE` |  | SINGLE makes the block's children the entries of a list of which one is chosen; MULTIPLE lets any set be chosen (the engine's container selection, tre 0.6.13); NONE is a plain block. |
| `Chosen` | text | none |  | The Key of the chosen entry of a list; the Keys of the chosen entries, joined by a comma, of a MULTIPLE one. |
| `Active_Descendant` | text | none |  | The node id of the list whose chosen entry a screen reader reads as the current item of this text field (the keyboard stays in the field). A module writes the List's Name on the TextInput call; the shell turns it into the id. |
| `Slides` | `NONE` `HORIZONTAL` `VERTICAL` | `NONE` |  | Makes the block a slider along its axis: HORIZONTAL or VERTICAL; NONE is a plain block. |
| `Reveals` | `NONE` `OPEN` `CLOSED` | `NONE` |  | Makes the block an expander: OPEN or CLOSED is the state the module wants; the block raises On_Changed (event.value true or false) when its size has finished easing there. NONE is a plain block. |
| `Menu_Item` | true or false | `false` |  | Makes the block take the pointer as a menu item. |
| `Opens` | text | none |  | The Name of the Popup this menu item opens as its submenu; empty opens nothing. |
| `Reorderable` | true or false | `false` |  | Lets the user reorder the block's children (the rows) by dragging one with the pointer, or with Alt and an arrow on the focused row; the block raises On_Reorder, and the module that holds the list moves the entry (the engine never changes the tree). Needs tesserae-engine 0.6.18, development channel only: on any other engine the key is accepted and has no effect, and the keyboard and menu paths of the module remain. |
| `Reorder_Axis` | `AUTO` `VERTICAL` `HORIZONTAL` | `AUTO` |  | How the rows lie: AUTO takes the flex direction of the rows' parent (sideways for a ScrollBox that scrolls sideways), VERTICAL or HORIZONTAL says it. A wrapping row finds the gap in the nearest line. |
| `Reorder_Items` | `ALL` `MARKED` | `ALL` |  | Which children are rows: ALL, or MARKED for only those with Reorder_Row (the indexes of On_Reorder count the rows). |
| `Reorder_Line_Color` | color | none |  | The color of the line that shows where a dropped row goes (the scheme's primary color when absent). |
| `Reorder_Line_Thickness` | number | `2` |  | The thickness of the drop line, in pixels (2). |
| `Reorder_Ghost` | true or false | `true` |  | Whether a copy of the dragged row follows the pointer (true). |
| `Reorder_Ghost_Opacity` | number | `0.92` |  | The opacity of that copy, 0.0 to 1.0 (0.92). |
| `Reorder_Announce` | text | none |  | What the engine says, politely, when a row moves, with {position} (from 1) and {count}. Empty when absent: the module announces the move itself, with the row's name. |
| `Padding` | sides | `0` |  | Space between the content and the four sides: one number or four (left, top, right, bottom). |

A `Style { }` block of a Box takes:

| Style key | Value | Default | What it does |
|---|---|---|---|
| `Transition` | list of text | none | The keys whose change animates, a key name or a list of them. |
| `Duration` | milliseconds | `200` | How long a change of a Transition key takes, in milliseconds. |
| `Easing` | `STANDARD` `EMPHASIZED` `LINEAR` | `STANDARD` | The curve of the animation: STANDARD, EMPHASIZED or LINEAR. |
| `Background` | color | `"#00000000"` | The fill behind the block's content, a color or a theme token. |
| `Border_Width` | number | `0` | The width of the border line; 0 draws none. |
| `Border_Color` | color | `"#00000000"` | The color of the border line, a color or a theme token. |
| `Corner_Radius` | radius | `0` | The radius of the corners: one number, or four from the top-left corner clockwise. |
| `Padding` | sides | `0` | Space between the content and the four sides: one number or four (left, top, right, bottom). |
| `Margin` | sides | `0` | Transparent space around the block: one number or four (left, top, right, bottom). |
| `Opacity` | number | `1` | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |
| `Elevation` | percentage | `0%` | How high the block floats: a percentage of the theme's largest shadow (0% is no shadow) or a level, LEVEL_0 to LEVEL_5, whose two shadows the theme holds (a menu is LEVEL_2, a dialog LEVEL_3). |
| `Shadows` | shadows | none | A list of Shadow blocks, the first on top; it replaces Elevation when both are written. |
| `Hover_Layer` | color | none | The color of the layer drawn over the block while the pointer is on it, at the theme's $state.hover opacity (0.08); a color with its own alpha is drawn as written. Needs tre 0.6.11. |
| `Pressed_Layer` | color | none | The color of the layer drawn while the block is pressed, at $state.pressed (0.10). |
| `Focus_Layer` | color | none | The color of the layer drawn while the block has keyboard focus, at $state.focus (0.10); a click draws none. |
| `Outline_Width` | number | `0` | The width of a line drawn outside the block, off its edge by Outline_Offset (the keyboard focus ring uses it, in :focused). 0 draws none. |
| `Outline_Offset` | number | `0` | The gap between the block and its outline. |
| `Outline_Color` | color | none | The color of the outline. |
| `Hover_Layer_Ms` | number | none | How long the hover layer takes to fade in or out, in milliseconds (the theme's $state.hover_ms, 15 as ADR-0009 asks). Needs tre 0.6.13: tre 0.6.12 left one residual layer pixel on a real compositor at this time. |
| `Pressed_Layer_Ms` | number | none | The fade time of the pressed layer ($state.pressed_ms, 105). Needs tre 0.6.12. |
| `Focus_Layer_Ms` | number | none | The fade time of the focus layer ($state.focus_ms, 150). Needs tre 0.6.12. |

Events it raises: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Changed`, `On_Released`, `On_Key_Down`, `On_Reorder`.

Inside it: `Box`, `FlexBox`, `Text`, `Rectangle`, `ScrollBox`, `Spacer`, `Terminal`, `SVG`, `Bitmap`, `Circle`, `Ring`, `Path`, `Marquee`, `TextField`.

### FlexBox

A container that lays its children out in a row or a column.

```tdl
FlexBox {
    Flex: HORIZONTAL
    Spacing: 8
    Align_Items: CENTER
    Children { Text { Text: "One" }, Text { Text: "Two" } }
}
```

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Name` | name | none |  | The unique name of this block in the shell: letters, digits and _, starting with a letter. Actions and Attach_To refer to it. |
| `Part` | name | none |  | In a module's layout: names a part of the module that a stylesheet addresses as Module::part; unique in the module. |
| `Class` | list of name | none |  | One style class name, or a list of them; the rules of those classes apply to the block. |
| `Tooltip` | tooltip | none |  | What opens when the pointer rests on the block: the Name of a Popup, a short text or an inline Tooltip block. |
| `Density` | `DEFAULT` `COMPACT` `DENSE` | none |  | The density level of the sizes this block (a surface, or any block in it) and everything under it read: DEFAULT, COMPACT or DENSE (Spacing and Density). Left out, the nearest ancestor's applies, then the surface's, then the app density (Appearance.Density). A number written on a block wins over any level. A Popup takes its own Density, else its opener's, else the app density. |
| `Key` | text | none |  | The name of an entry of a list in a module's layout; an entry of a For has its repeater's key unless it writes one. A For may name several variables (For i, item In &lt;\| enumerate(items) \|>): each item is unpacked over them. |
| `Visible` | true or false | `true` |  | False hides the block from everyone, assistive technology included, and it takes no space. |
| `Enabled` | true or false | `true` |  | False disables the block: it ignores input, takes the disabled style state and is announced as disabled. |
| `Width` | length | `AUTO` |  | The width: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free space). |
| `Height` | length | `AUTO` |  | The height: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free space). |
| `Min_Width` | length | none |  | The least width the block may resolve to, in pixels or a percentage. |
| `Min_Height` | length | none |  | The least height the block may resolve to, in pixels or a percentage. |
| `Max_Width` | length | none |  | The greatest width the block may resolve to, in pixels or a percentage. |
| `Max_Height` | length | none |  | The greatest height the block may resolve to, in pixels or a percentage. |
| `Aspect_Ratio` | number | none |  | The width over the height, above 0; the other side follows from it. |
| `Margin` | sides | `0` |  | Transparent space around the block: one number or four (left, top, right, bottom). |
| `Flex_Grow` | number | `0` |  | How much of the free space along the parent's flex axis the block takes, relative to its siblings. |
| `Flex_Shrink` | number | `1` |  | How much the block gives up, relative to its siblings, when the parent is too small. |
| `Align_Self` | `START` `CENTER` `END` `STRETCH` | none |  | Where this block sits across its parent's flex axis, replacing the parent's Align_Items. |
| `Z_Index` | whole number | `0` |  | The paint order among siblings; a higher number paints later, on top. |
| `Label` | text | none |  | The name assistive technology reads aloud; a text node's words are not exposed alone, so the block carries the label. |
| `Tooltip_When_Disabled` | true or false | none |  | Lets a disabled block open its tooltip; without it a disabled block opens none. |
| `Tooltip_When_Cut` | true or false | none |  | Opens the block's tooltip only while a Text inside it is cut short (it does not fit its width); put it, with the Tooltip, on the block around the Text, since a Text raises no pointer events. |
| `A11y_Hidden` | true or false | `false` |  | Hides the block from assistive technology while it stays visible. |
| `Opacity` | number | `1` |  | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |
| `Position` | `RELATIVE` `ABSOLUTE` | `RELATIVE` |  | RELATIVE lays the block out in its parent; ABSOLUTE takes it out of the layout and places it by Left, Top, Right and Bottom. |
| `Left` | length | `AUTO` |  | The inset of an absolute block from its parent's left side. |
| `Top` | length | `AUTO` |  | The inset of an absolute block from its parent's top side. |
| `Right` | length | `AUTO` |  | The inset of an absolute block from its parent's right side. |
| `Bottom` | length | `AUTO` |  | The inset of an absolute block from its parent's bottom side. |
| `Translate_X` | number | `0` |  | Moves the painted block sideways without changing the layout. |
| `Translate_Y` | number | `0` |  | Moves the painted block up or down without changing the layout. |
| `Scale` | number | `1` |  | Scales the painted block around its center; 1 is its own size. |
| `Rotation` | number | `0` |  | Rotates the painted block, in degrees. |
| `Clip_Children` | true or false | `false` |  | Clips the children to the block; the block's own paint is not clipped. |
| `Role` | `BUTTON` `CHECKBOX` `RADIO` `SWITCH` `SLIDER` `PROGRESSBAR` `LINK` `TEXTBOX` `TAB` `TABLIST` `TABPANEL` `MENU` `MENUITEM` `DIALOG` `ALERT` `LIST` `LISTITEM` `LISTBOX` `OPTION` `TREE` `TREEITEM` `HEADING` `IMG` `GROUP` `NONE` `SEPARATOR` | none |  | What assistive technology announces the block as. |
| `Description` | text | none |  | A longer description for assistive technology; the text of a Tooltip (the text form, or the one Text of an inline Tooltip { }) is also the description, because the open tip is hidden from assistive technology. |
| `Live` | `POLITE` `ASSERTIVE` | none |  | Announces changes of the block: POLITE waits for a pause, ASSERTIVE interrupts. |
| `Focusable` | true or false | `false` |  | Whether the block takes keyboard focus. A block that takes input is focusable unless it says false: a Button, a Toggle, a Checkbox, a Slider, a List, a Menu and a TextField (a List and a Menu are one stop each); a disabled block takes none, nor does one that is not visible or sits in a closed Expander. Keyboard focus shows as a ring made of a shadow, so only a block that takes Shadows (a Box, FlexBox, Rectangle, ScrollBox or TextField) shows one: put Focusable on one of those, not on a Text, an SVG or a shape. |
| `Tab_Index` | whole number | none |  | Only 0 is accepted, and it changes nothing: the order Tab (and Shift+Tab) follows is the order of the file. A number above 0 is an error; tesserae-shell migrate rewrites a file that has one (a surface's goes into Focus_Order on the Shell). |
| `Reorder_Row` | true or false | `false` |  | Marks the block as a row of a Reorderable list (needed with Reorder_Items: MARKED). |
| `Reorder_Exempt` | true or false | `false` |  | A press on this row starts no drag (it has its own use of the press); Alt and an arrow still move it. |
| `Reorder_Handle` | true or false | `false` |  | Once any part of a row has it, only a press on such a part starts the row's drag. |
| `Value` | text or number | none |  | The accessible value of a control, a number or a string; set by a module, not written in a shell file. |
| `Value_Min` | number | none |  | The least value of a control, for assistive technology; set by a module. |
| `Value_Max` | number | none |  | The greatest value of a control, for assistive technology; set by a module. |
| `Value_Step` | number | none |  | The step of a control's value, for assistive technology; set by a module. |
| `Value_Text` | text | none |  | The value of a control in words for assistive technology ('45 percent', '1:23 of 3:45'); set by a module. |
| `Checked` | true or false | none |  | Whether the block is checked, for a toggle or a checkbox; set by a module. |
| `Selected` | true or false | none |  | Whether the block is the selected entry of a list; set by a module. |
| `Expanded` | true or false | none |  | Whether the block's submenu or section is open; set by a module. |
| `Toggles` | true or false | `false` |  | Makes a click flip Checked and raise On_Changed: the block acts as a toggle or a checkbox. |
| `Selection_Mode` | `NONE` `SINGLE` `MULTIPLE` | `NONE` |  | SINGLE makes the block's children the entries of a list of which one is chosen; MULTIPLE lets any set be chosen (the engine's container selection, tre 0.6.13); NONE is a plain block. |
| `Chosen` | text | none |  | The Key of the chosen entry of a list; the Keys of the chosen entries, joined by a comma, of a MULTIPLE one. |
| `Active_Descendant` | text | none |  | The node id of the list whose chosen entry a screen reader reads as the current item of this text field (the keyboard stays in the field). A module writes the List's Name on the TextInput call; the shell turns it into the id. |
| `Slides` | `NONE` `HORIZONTAL` `VERTICAL` | `NONE` |  | Makes the block a slider along its axis: HORIZONTAL or VERTICAL; NONE is a plain block. |
| `Reveals` | `NONE` `OPEN` `CLOSED` | `NONE` |  | Makes the block an expander: OPEN or CLOSED is the state the module wants; the block raises On_Changed (event.value true or false) when its size has finished easing there. NONE is a plain block. |
| `Menu_Item` | true or false | `false` |  | Makes the block take the pointer as a menu item. |
| `Opens` | text | none |  | The Name of the Popup this menu item opens as its submenu; empty opens nothing. |
| `Reorderable` | true or false | `false` |  | Lets the user reorder the block's children (the rows) by dragging one with the pointer, or with Alt and an arrow on the focused row; the block raises On_Reorder, and the module that holds the list moves the entry (the engine never changes the tree). Needs tesserae-engine 0.6.18, development channel only: on any other engine the key is accepted and has no effect, and the keyboard and menu paths of the module remain. |
| `Reorder_Axis` | `AUTO` `VERTICAL` `HORIZONTAL` | `AUTO` |  | How the rows lie: AUTO takes the flex direction of the rows' parent (sideways for a ScrollBox that scrolls sideways), VERTICAL or HORIZONTAL says it. A wrapping row finds the gap in the nearest line. |
| `Reorder_Items` | `ALL` `MARKED` | `ALL` |  | Which children are rows: ALL, or MARKED for only those with Reorder_Row (the indexes of On_Reorder count the rows). |
| `Reorder_Line_Color` | color | none |  | The color of the line that shows where a dropped row goes (the scheme's primary color when absent). |
| `Reorder_Line_Thickness` | number | `2` |  | The thickness of the drop line, in pixels (2). |
| `Reorder_Ghost` | true or false | `true` |  | Whether a copy of the dragged row follows the pointer (true). |
| `Reorder_Ghost_Opacity` | number | `0.92` |  | The opacity of that copy, 0.0 to 1.0 (0.92). |
| `Reorder_Announce` | text | none |  | What the engine says, politely, when a row moves, with {position} (from 1) and {count}. Empty when absent: the module announces the move itself, with the row's name. |
| `Flex` | `HORIZONTAL` `VERTICAL` | `HORIZONTAL` |  | How the children are stacked: HORIZONTAL (a row) or VERTICAL (a column). |
| `Wrap` | true or false | `false` |  | Wraps the children onto further lines. |
| `Align_Items` | `START` `CENTER` `END` `STRETCH` | none |  | Where the children sit across the stacking direction. |
| `Justify_Content` | `START` `CENTER` `END` `SPACE_BETWEEN` `SPACE_AROUND` `SPACE_EVENLY` | none |  | How the children share the space along the stacking direction. |
| `Spacing` | number | `0` |  | The space between the children, in pixels. |
| `Padding` | sides | `0` |  | Space between the content and the four sides: one number or four (left, top, right, bottom). |

A `Style { }` block of a FlexBox takes:

| Style key | Value | Default | What it does |
|---|---|---|---|
| `Transition` | list of text | none | The keys whose change animates, a key name or a list of them. |
| `Duration` | milliseconds | `200` | How long a change of a Transition key takes, in milliseconds. |
| `Easing` | `STANDARD` `EMPHASIZED` `LINEAR` | `STANDARD` | The curve of the animation: STANDARD, EMPHASIZED or LINEAR. |
| `Background` | color | `"#00000000"` | The fill behind the block's content, a color or a theme token. |
| `Border_Width` | number | `0` | The width of the border line; 0 draws none. |
| `Border_Color` | color | `"#00000000"` | The color of the border line, a color or a theme token. |
| `Corner_Radius` | radius | `0` | The radius of the corners: one number, or four from the top-left corner clockwise. |
| `Padding` | sides | `0` | Space between the content and the four sides: one number or four (left, top, right, bottom). |
| `Margin` | sides | `0` | Transparent space around the block: one number or four (left, top, right, bottom). |
| `Opacity` | number | `1` | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |
| `Elevation` | percentage | `0%` | How high the block floats: a percentage of the theme's largest shadow (0% is no shadow) or a level, LEVEL_0 to LEVEL_5, whose two shadows the theme holds (a menu is LEVEL_2, a dialog LEVEL_3). |
| `Shadows` | shadows | none | A list of Shadow blocks, the first on top; it replaces Elevation when both are written. |
| `Hover_Layer` | color | none | The color of the layer drawn over the block while the pointer is on it, at the theme's $state.hover opacity (0.08); a color with its own alpha is drawn as written. Needs tre 0.6.11. |
| `Pressed_Layer` | color | none | The color of the layer drawn while the block is pressed, at $state.pressed (0.10). |
| `Focus_Layer` | color | none | The color of the layer drawn while the block has keyboard focus, at $state.focus (0.10); a click draws none. |
| `Outline_Width` | number | `0` | The width of a line drawn outside the block, off its edge by Outline_Offset (the keyboard focus ring uses it, in :focused). 0 draws none. |
| `Outline_Offset` | number | `0` | The gap between the block and its outline. |
| `Outline_Color` | color | none | The color of the outline. |
| `Hover_Layer_Ms` | number | none | How long the hover layer takes to fade in or out, in milliseconds (the theme's $state.hover_ms, 15 as ADR-0009 asks). Needs tre 0.6.13: tre 0.6.12 left one residual layer pixel on a real compositor at this time. |
| `Pressed_Layer_Ms` | number | none | The fade time of the pressed layer ($state.pressed_ms, 105). Needs tre 0.6.12. |
| `Focus_Layer_Ms` | number | none | The fade time of the focus layer ($state.focus_ms, 150). Needs tre 0.6.12. |
| `Spacing` | number | `0` | The space between the children, in pixels. |

Events it raises: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Changed`, `On_Released`, `On_Key_Down`, `On_Reorder`.

Inside it: `Box`, `FlexBox`, `Text`, `Rectangle`, `ScrollBox`, `Spacer`, `Terminal`, `SVG`, `Bitmap`, `Circle`, `Ring`, `Path`, `Marquee`, `TextField`.

### Text

Text in one style.

```tdl
Text { Text: "Battery", Font_Size: 14 }
```

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Name` | name | none |  | The unique name of this block in the shell: letters, digits and _, starting with a letter. Actions and Attach_To refer to it. |
| `Part` | name | none |  | In a module's layout: names a part of the module that a stylesheet addresses as Module::part; unique in the module. |
| `Class` | list of name | none |  | One style class name, or a list of them; the rules of those classes apply to the block. |
| `Density` | `DEFAULT` `COMPACT` `DENSE` | none |  | The density level of the sizes this block (a surface, or any block in it) and everything under it read: DEFAULT, COMPACT or DENSE (Spacing and Density). Left out, the nearest ancestor's applies, then the surface's, then the app density (Appearance.Density). A number written on a block wins over any level. A Popup takes its own Density, else its opener's, else the app density. |
| `Key` | text | none |  | The name of an entry of a list in a module's layout; an entry of a For has its repeater's key unless it writes one. A For may name several variables (For i, item In &lt;\| enumerate(items) \|>): each item is unpacked over them. |
| `Visible` | true or false | `true` |  | False hides the block from everyone, assistive technology included, and it takes no space. |
| `Enabled` | true or false | `true` |  | False disables the block: it ignores input, takes the disabled style state and is announced as disabled. |
| `Width` | length | `AUTO` |  | The width: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free space). |
| `Height` | length | `AUTO` |  | The height: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free space). |
| `Min_Width` | length | none |  | The least width the block may resolve to, in pixels or a percentage. |
| `Min_Height` | length | none |  | The least height the block may resolve to, in pixels or a percentage. |
| `Max_Width` | length | none |  | The greatest width the block may resolve to, in pixels or a percentage. |
| `Max_Height` | length | none |  | The greatest height the block may resolve to, in pixels or a percentage. |
| `Aspect_Ratio` | number | none |  | The width over the height, above 0; the other side follows from it. |
| `Margin` | sides | `0` |  | Transparent space around the block: one number or four (left, top, right, bottom). |
| `Flex_Grow` | number | `0` |  | How much of the free space along the parent's flex axis the block takes, relative to its siblings. |
| `Flex_Shrink` | number | `1` |  | How much the block gives up, relative to its siblings, when the parent is too small. |
| `Align_Self` | `START` `CENTER` `END` `STRETCH` | none |  | Where this block sits across its parent's flex axis, replacing the parent's Align_Items. |
| `Z_Index` | whole number | `0` |  | The paint order among siblings; a higher number paints later, on top. |
| `Label` | text | none |  | The name assistive technology reads aloud; a text node's words are not exposed alone, so the block carries the label. |
| `Tooltip_When_Disabled` | true or false | none |  | Lets a disabled block open its tooltip; without it a disabled block opens none. |
| `Tooltip_When_Cut` | true or false | none |  | Opens the block's tooltip only while a Text inside it is cut short (it does not fit its width); put it, with the Tooltip, on the block around the Text, since a Text raises no pointer events. |
| `A11y_Hidden` | true or false | `false` |  | Hides the block from assistive technology while it stays visible. |
| `Opacity` | number | `1` |  | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |
| `Position` | `RELATIVE` `ABSOLUTE` | `RELATIVE` |  | RELATIVE lays the block out in its parent; ABSOLUTE takes it out of the layout and places it by Left, Top, Right and Bottom. |
| `Left` | length | `AUTO` |  | The inset of an absolute block from its parent's left side. |
| `Top` | length | `AUTO` |  | The inset of an absolute block from its parent's top side. |
| `Right` | length | `AUTO` |  | The inset of an absolute block from its parent's right side. |
| `Bottom` | length | `AUTO` |  | The inset of an absolute block from its parent's bottom side. |
| `Translate_X` | number | `0` |  | Moves the painted block sideways without changing the layout. |
| `Translate_Y` | number | `0` |  | Moves the painted block up or down without changing the layout. |
| `Scale` | number | `1` |  | Scales the painted block around its center; 1 is its own size. |
| `Rotation` | number | `0` |  | Rotates the painted block, in degrees. |
| `Clip_Children` | true or false | `false` |  | Clips the children to the block; the block's own paint is not clipped. |
| `Role` | `BUTTON` `CHECKBOX` `RADIO` `SWITCH` `SLIDER` `PROGRESSBAR` `LINK` `TEXTBOX` `TAB` `TABLIST` `TABPANEL` `MENU` `MENUITEM` `DIALOG` `ALERT` `LIST` `LISTITEM` `LISTBOX` `OPTION` `TREE` `TREEITEM` `HEADING` `IMG` `GROUP` `NONE` `SEPARATOR` | none |  | What assistive technology announces the block as. |
| `Description` | text | none |  | A longer description for assistive technology; the text of a Tooltip (the text form, or the one Text of an inline Tooltip { }) is also the description, because the open tip is hidden from assistive technology. |
| `Live` | `POLITE` `ASSERTIVE` | none |  | Announces changes of the block: POLITE waits for a pause, ASSERTIVE interrupts. |
| `Focusable` | true or false | `false` |  | Whether the block takes keyboard focus. A block that takes input is focusable unless it says false: a Button, a Toggle, a Checkbox, a Slider, a List, a Menu and a TextField (a List and a Menu are one stop each); a disabled block takes none, nor does one that is not visible or sits in a closed Expander. Keyboard focus shows as a ring made of a shadow, so only a block that takes Shadows (a Box, FlexBox, Rectangle, ScrollBox or TextField) shows one: put Focusable on one of those, not on a Text, an SVG or a shape. |
| `Tab_Index` | whole number | none |  | Only 0 is accepted, and it changes nothing: the order Tab (and Shift+Tab) follows is the order of the file. A number above 0 is an error; tesserae-shell migrate rewrites a file that has one (a surface's goes into Focus_Order on the Shell). |
| `Reorder_Row` | true or false | `false` |  | Marks the block as a row of a Reorderable list (needed with Reorder_Items: MARKED). |
| `Reorder_Exempt` | true or false | `false` |  | A press on this row starts no drag (it has its own use of the press); Alt and an arrow still move it. |
| `Reorder_Handle` | true or false | `false` |  | Once any part of a row has it, only a press on such a part starts the row's drag. |
| `Value` | text or number | none |  | The accessible value of a control, a number or a string; set by a module, not written in a shell file. |
| `Value_Min` | number | none |  | The least value of a control, for assistive technology; set by a module. |
| `Value_Max` | number | none |  | The greatest value of a control, for assistive technology; set by a module. |
| `Value_Step` | number | none |  | The step of a control's value, for assistive technology; set by a module. |
| `Value_Text` | text | none |  | The value of a control in words for assistive technology ('45 percent', '1:23 of 3:45'); set by a module. |
| `Checked` | true or false | none |  | Whether the block is checked, for a toggle or a checkbox; set by a module. |
| `Selected` | true or false | none |  | Whether the block is the selected entry of a list; set by a module. |
| `Expanded` | true or false | none |  | Whether the block's submenu or section is open; set by a module. |
| `Toggles` | true or false | `false` |  | Makes a click flip Checked and raise On_Changed: the block acts as a toggle or a checkbox. |
| `Selection_Mode` | `NONE` `SINGLE` `MULTIPLE` | `NONE` |  | SINGLE makes the block's children the entries of a list of which one is chosen; MULTIPLE lets any set be chosen (the engine's container selection, tre 0.6.13); NONE is a plain block. |
| `Chosen` | text | none |  | The Key of the chosen entry of a list; the Keys of the chosen entries, joined by a comma, of a MULTIPLE one. |
| `Active_Descendant` | text | none |  | The node id of the list whose chosen entry a screen reader reads as the current item of this text field (the keyboard stays in the field). A module writes the List's Name on the TextInput call; the shell turns it into the id. |
| `Slides` | `NONE` `HORIZONTAL` `VERTICAL` | `NONE` |  | Makes the block a slider along its axis: HORIZONTAL or VERTICAL; NONE is a plain block. |
| `Reveals` | `NONE` `OPEN` `CLOSED` | `NONE` |  | Makes the block an expander: OPEN or CLOSED is the state the module wants; the block raises On_Changed (event.value true or false) when its size has finished easing there. NONE is a plain block. |
| `Menu_Item` | true or false | `false` |  | Makes the block take the pointer as a menu item. |
| `Opens` | text | none |  | The Name of the Popup this menu item opens as its submenu; empty opens nothing. |
| `Padding` | sides | `0` |  | Space between the content and the four sides: one number or four (left, top, right, bottom). |
| `Text` | text | `""` |  | The words; may hold &lt;\| \|> slots in a module. |
| `Selectable` | true or false | `false` |  | Lets the user select the text. |
| `Wrap` | `WORD` `NONE` | `WORD` |  | WORD wraps the text at word ends, NONE keeps it on one line. |
| `Max_Lines` | whole number | `0` |  | Cuts the text after this many lines; 0 is no limit. |

A `Style { }` block of a Text takes:

| Style key | Value | Default | What it does |
|---|---|---|---|
| `Transition` | list of text | none | The keys whose change animates, a key name or a list of them. |
| `Duration` | milliseconds | `200` | How long a change of a Transition key takes, in milliseconds. |
| `Easing` | `STANDARD` `EMPHASIZED` `LINEAR` | `STANDARD` | The curve of the animation: STANDARD, EMPHASIZED or LINEAR. |
| `Foreground` | color | `$color.on_surface` | The color of the text or of the icon, a color or a theme token. |
| `Font_Family` | font | `"Roboto"` | A font family name, or a list of them in the order of fallback. |
| `Font_Size` | number | `$type.body.font_size` | The size of the type, above 0. |
| `Font_Weight` | whole number | `400` | The weight of the type as a whole number, 400 regular, 700 bold. |
| `Line_Height` | number | none | The height of one line in pixels, above 0 (tre takes a multiple of the font size; the binder divides). |
| `Text_Align` | `START` `CENTER` `END` | `START` | How a line sits in the text's box: START, CENTER or END. |
| `Overflow` | `CLIP` `ELLIPSIS` | `CLIP` | What happens to text that does not fit: CLIP cuts it, ELLIPSIS ends it with dots (a TextField also has SCROLL). |
| `Padding` | sides | `0` | Space between the content and the four sides: one number or four (left, top, right, bottom). |
| `Margin` | sides | `0` | Transparent space around the block: one number or four (left, top, right, bottom). |
| `Opacity` | number | `1` | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |

### Rectangle

A filled rectangle with an optional border and rounded corners.

```tdl
Rectangle { Width: 40, Height: 4, Fill: $color.primary, Corner_Radius: 2 }
```

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Name` | name | none |  | The unique name of this block in the shell: letters, digits and _, starting with a letter. Actions and Attach_To refer to it. |
| `Part` | name | none |  | In a module's layout: names a part of the module that a stylesheet addresses as Module::part; unique in the module. |
| `Class` | list of name | none |  | One style class name, or a list of them; the rules of those classes apply to the block. |
| `Tooltip` | tooltip | none |  | What opens when the pointer rests on the block: the Name of a Popup, a short text or an inline Tooltip block. |
| `Density` | `DEFAULT` `COMPACT` `DENSE` | none |  | The density level of the sizes this block (a surface, or any block in it) and everything under it read: DEFAULT, COMPACT or DENSE (Spacing and Density). Left out, the nearest ancestor's applies, then the surface's, then the app density (Appearance.Density). A number written on a block wins over any level. A Popup takes its own Density, else its opener's, else the app density. |
| `Key` | text | none |  | The name of an entry of a list in a module's layout; an entry of a For has its repeater's key unless it writes one. A For may name several variables (For i, item In &lt;\| enumerate(items) \|>): each item is unpacked over them. |
| `Visible` | true or false | `true` |  | False hides the block from everyone, assistive technology included, and it takes no space. |
| `Enabled` | true or false | `true` |  | False disables the block: it ignores input, takes the disabled style state and is announced as disabled. |
| `Width` | length | `AUTO` |  | The width: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free space). |
| `Height` | length | `AUTO` |  | The height: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free space). |
| `Min_Width` | length | none |  | The least width the block may resolve to, in pixels or a percentage. |
| `Min_Height` | length | none |  | The least height the block may resolve to, in pixels or a percentage. |
| `Max_Width` | length | none |  | The greatest width the block may resolve to, in pixels or a percentage. |
| `Max_Height` | length | none |  | The greatest height the block may resolve to, in pixels or a percentage. |
| `Aspect_Ratio` | number | none |  | The width over the height, above 0; the other side follows from it. |
| `Margin` | sides | `0` |  | Transparent space around the block: one number or four (left, top, right, bottom). |
| `Flex_Grow` | number | `0` |  | How much of the free space along the parent's flex axis the block takes, relative to its siblings. |
| `Flex_Shrink` | number | `1` |  | How much the block gives up, relative to its siblings, when the parent is too small. |
| `Align_Self` | `START` `CENTER` `END` `STRETCH` | none |  | Where this block sits across its parent's flex axis, replacing the parent's Align_Items. |
| `Z_Index` | whole number | `0` |  | The paint order among siblings; a higher number paints later, on top. |
| `Label` | text | none |  | The name assistive technology reads aloud; a text node's words are not exposed alone, so the block carries the label. |
| `Tooltip_When_Disabled` | true or false | none |  | Lets a disabled block open its tooltip; without it a disabled block opens none. |
| `Tooltip_When_Cut` | true or false | none |  | Opens the block's tooltip only while a Text inside it is cut short (it does not fit its width); put it, with the Tooltip, on the block around the Text, since a Text raises no pointer events. |
| `A11y_Hidden` | true or false | `false` |  | Hides the block from assistive technology while it stays visible. |
| `Opacity` | number | `1` |  | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |
| `Position` | `RELATIVE` `ABSOLUTE` | `RELATIVE` |  | RELATIVE lays the block out in its parent; ABSOLUTE takes it out of the layout and places it by Left, Top, Right and Bottom. |
| `Left` | length | `AUTO` |  | The inset of an absolute block from its parent's left side. |
| `Top` | length | `AUTO` |  | The inset of an absolute block from its parent's top side. |
| `Right` | length | `AUTO` |  | The inset of an absolute block from its parent's right side. |
| `Bottom` | length | `AUTO` |  | The inset of an absolute block from its parent's bottom side. |
| `Translate_X` | number | `0` |  | Moves the painted block sideways without changing the layout. |
| `Translate_Y` | number | `0` |  | Moves the painted block up or down without changing the layout. |
| `Scale` | number | `1` |  | Scales the painted block around its center; 1 is its own size. |
| `Rotation` | number | `0` |  | Rotates the painted block, in degrees. |
| `Clip_Children` | true or false | `false` |  | Clips the children to the block; the block's own paint is not clipped. |
| `Role` | `BUTTON` `CHECKBOX` `RADIO` `SWITCH` `SLIDER` `PROGRESSBAR` `LINK` `TEXTBOX` `TAB` `TABLIST` `TABPANEL` `MENU` `MENUITEM` `DIALOG` `ALERT` `LIST` `LISTITEM` `LISTBOX` `OPTION` `TREE` `TREEITEM` `HEADING` `IMG` `GROUP` `NONE` `SEPARATOR` | none |  | What assistive technology announces the block as. |
| `Description` | text | none |  | A longer description for assistive technology; the text of a Tooltip (the text form, or the one Text of an inline Tooltip { }) is also the description, because the open tip is hidden from assistive technology. |
| `Live` | `POLITE` `ASSERTIVE` | none |  | Announces changes of the block: POLITE waits for a pause, ASSERTIVE interrupts. |
| `Focusable` | true or false | `false` |  | Whether the block takes keyboard focus. A block that takes input is focusable unless it says false: a Button, a Toggle, a Checkbox, a Slider, a List, a Menu and a TextField (a List and a Menu are one stop each); a disabled block takes none, nor does one that is not visible or sits in a closed Expander. Keyboard focus shows as a ring made of a shadow, so only a block that takes Shadows (a Box, FlexBox, Rectangle, ScrollBox or TextField) shows one: put Focusable on one of those, not on a Text, an SVG or a shape. |
| `Tab_Index` | whole number | none |  | Only 0 is accepted, and it changes nothing: the order Tab (and Shift+Tab) follows is the order of the file. A number above 0 is an error; tesserae-shell migrate rewrites a file that has one (a surface's goes into Focus_Order on the Shell). |
| `Reorder_Row` | true or false | `false` |  | Marks the block as a row of a Reorderable list (needed with Reorder_Items: MARKED). |
| `Reorder_Exempt` | true or false | `false` |  | A press on this row starts no drag (it has its own use of the press); Alt and an arrow still move it. |
| `Reorder_Handle` | true or false | `false` |  | Once any part of a row has it, only a press on such a part starts the row's drag. |
| `Value` | text or number | none |  | The accessible value of a control, a number or a string; set by a module, not written in a shell file. |
| `Value_Min` | number | none |  | The least value of a control, for assistive technology; set by a module. |
| `Value_Max` | number | none |  | The greatest value of a control, for assistive technology; set by a module. |
| `Value_Step` | number | none |  | The step of a control's value, for assistive technology; set by a module. |
| `Value_Text` | text | none |  | The value of a control in words for assistive technology ('45 percent', '1:23 of 3:45'); set by a module. |
| `Checked` | true or false | none |  | Whether the block is checked, for a toggle or a checkbox; set by a module. |
| `Selected` | true or false | none |  | Whether the block is the selected entry of a list; set by a module. |
| `Expanded` | true or false | none |  | Whether the block's submenu or section is open; set by a module. |
| `Toggles` | true or false | `false` |  | Makes a click flip Checked and raise On_Changed: the block acts as a toggle or a checkbox. |
| `Selection_Mode` | `NONE` `SINGLE` `MULTIPLE` | `NONE` |  | SINGLE makes the block's children the entries of a list of which one is chosen; MULTIPLE lets any set be chosen (the engine's container selection, tre 0.6.13); NONE is a plain block. |
| `Chosen` | text | none |  | The Key of the chosen entry of a list; the Keys of the chosen entries, joined by a comma, of a MULTIPLE one. |
| `Active_Descendant` | text | none |  | The node id of the list whose chosen entry a screen reader reads as the current item of this text field (the keyboard stays in the field). A module writes the List's Name on the TextInput call; the shell turns it into the id. |
| `Slides` | `NONE` `HORIZONTAL` `VERTICAL` | `NONE` |  | Makes the block a slider along its axis: HORIZONTAL or VERTICAL; NONE is a plain block. |
| `Reveals` | `NONE` `OPEN` `CLOSED` | `NONE` |  | Makes the block an expander: OPEN or CLOSED is the state the module wants; the block raises On_Changed (event.value true or false) when its size has finished easing there. NONE is a plain block. |
| `Menu_Item` | true or false | `false` |  | Makes the block take the pointer as a menu item. |
| `Opens` | text | none |  | The Name of the Popup this menu item opens as its submenu; empty opens nothing. |
| `Transition` | list of text | none |  | The keys whose change animates, a key name or a list of them. |
| `Duration` | milliseconds | `200` |  | How long a change of a Transition key takes, in milliseconds. |
| `Easing` | `STANDARD` `EMPHASIZED` `LINEAR` | `STANDARD` |  | The curve of the animation: STANDARD, EMPHASIZED or LINEAR. |
| `Fill` | color | `"#00000000"` |  | The fill of the shape, a color or a theme token. |
| `Border_Width` | number | `0` |  | The width of the border line; 0 draws none. |
| `Border_Color` | color | `"#00000000"` |  | The color of the border line, a color or a theme token. |
| `Corner_Radius` | radius | `0` |  | The radius of the corners: one number, or four from the top-left corner clockwise. |
| `Elevation` | percentage | `0%` |  | How high the block floats: a percentage of the theme's largest shadow (0% is no shadow) or a level, LEVEL_0 to LEVEL_5, whose two shadows the theme holds (a menu is LEVEL_2, a dialog LEVEL_3). |
| `Shadows` | shadows | none |  | A list of Shadow blocks, the first on top; it replaces Elevation when both are written. |
| `Outline_Width` | number | `0` |  | The width of a line drawn outside the block, off its edge by Outline_Offset (the keyboard focus ring uses it, in :focused). 0 draws none. |
| `Outline_Offset` | number | `0` |  | The gap between the block and its outline. |
| `Outline_Color` | color | none |  | The color of the outline. |

A `Style { }` block of a Rectangle takes:

| Style key | Value | Default | What it does |
|---|---|---|---|
| `Transition` | list of text | none | The keys whose change animates, a key name or a list of them. |
| `Duration` | milliseconds | `200` | How long a change of a Transition key takes, in milliseconds. |
| `Easing` | `STANDARD` `EMPHASIZED` `LINEAR` | `STANDARD` | The curve of the animation: STANDARD, EMPHASIZED or LINEAR. |
| `Fill` | color | `"#00000000"` | The fill of the shape, a color or a theme token. |
| `Border_Width` | number | `0` | The width of the border line; 0 draws none. |
| `Border_Color` | color | `"#00000000"` | The color of the border line, a color or a theme token. |
| `Corner_Radius` | radius | `0` | The radius of the corners: one number, or four from the top-left corner clockwise. |
| `Margin` | sides | `0` | Transparent space around the block: one number or four (left, top, right, bottom). |
| `Opacity` | number | `1` | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |
| `Elevation` | percentage | `0%` | How high the block floats: a percentage of the theme's largest shadow (0% is no shadow) or a level, LEVEL_0 to LEVEL_5, whose two shadows the theme holds (a menu is LEVEL_2, a dialog LEVEL_3). |
| `Shadows` | shadows | none | A list of Shadow blocks, the first on top; it replaces Elevation when both are written. |
| `Outline_Width` | number | `0` | The width of a line drawn outside the block, off its edge by Outline_Offset (the keyboard focus ring uses it, in :focused). 0 draws none. |
| `Outline_Offset` | number | `0` | The gap between the block and its outline. |
| `Outline_Color` | color | none | The color of the outline. |

Events it raises: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Changed`, `On_Released`.

### ScrollBox

A clipped viewport that scrolls its one content child.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Name` | name | none |  | The unique name of this block in the shell: letters, digits and _, starting with a letter. Actions and Attach_To refer to it. |
| `Part` | name | none |  | In a module's layout: names a part of the module that a stylesheet addresses as Module::part; unique in the module. |
| `Class` | list of name | none |  | One style class name, or a list of them; the rules of those classes apply to the block. |
| `Tooltip` | tooltip | none |  | What opens when the pointer rests on the block: the Name of a Popup, a short text or an inline Tooltip block. |
| `Density` | `DEFAULT` `COMPACT` `DENSE` | none |  | The density level of the sizes this block (a surface, or any block in it) and everything under it read: DEFAULT, COMPACT or DENSE (Spacing and Density). Left out, the nearest ancestor's applies, then the surface's, then the app density (Appearance.Density). A number written on a block wins over any level. A Popup takes its own Density, else its opener's, else the app density. |
| `Key` | text | none |  | The name of an entry of a list in a module's layout; an entry of a For has its repeater's key unless it writes one. A For may name several variables (For i, item In &lt;\| enumerate(items) \|>): each item is unpacked over them. |
| `Visible` | true or false | `true` |  | False hides the block from everyone, assistive technology included, and it takes no space. |
| `Enabled` | true or false | `true` |  | False disables the block: it ignores input, takes the disabled style state and is announced as disabled. |
| `Width` | length | `AUTO` |  | The width: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free space). |
| `Height` | length | `AUTO` |  | The height: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free space). |
| `Min_Width` | length | none |  | The least width the block may resolve to, in pixels or a percentage. |
| `Min_Height` | length | none |  | The least height the block may resolve to, in pixels or a percentage. |
| `Max_Width` | length | none |  | The greatest width the block may resolve to, in pixels or a percentage. |
| `Max_Height` | length | none |  | The greatest height the block may resolve to, in pixels or a percentage. |
| `Aspect_Ratio` | number | none |  | The width over the height, above 0; the other side follows from it. |
| `Margin` | sides | `0` |  | Transparent space around the block: one number or four (left, top, right, bottom). |
| `Flex_Grow` | number | `0` |  | How much of the free space along the parent's flex axis the block takes, relative to its siblings. |
| `Flex_Shrink` | number | `1` |  | How much the block gives up, relative to its siblings, when the parent is too small. |
| `Align_Self` | `START` `CENTER` `END` `STRETCH` | none |  | Where this block sits across its parent's flex axis, replacing the parent's Align_Items. |
| `Z_Index` | whole number | `0` |  | The paint order among siblings; a higher number paints later, on top. |
| `Label` | text | none |  | The name assistive technology reads aloud; a text node's words are not exposed alone, so the block carries the label. |
| `Tooltip_When_Disabled` | true or false | none |  | Lets a disabled block open its tooltip; without it a disabled block opens none. |
| `Tooltip_When_Cut` | true or false | none |  | Opens the block's tooltip only while a Text inside it is cut short (it does not fit its width); put it, with the Tooltip, on the block around the Text, since a Text raises no pointer events. |
| `A11y_Hidden` | true or false | `false` |  | Hides the block from assistive technology while it stays visible. |
| `Opacity` | number | `1` |  | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |
| `Position` | `RELATIVE` `ABSOLUTE` | `RELATIVE` |  | RELATIVE lays the block out in its parent; ABSOLUTE takes it out of the layout and places it by Left, Top, Right and Bottom. |
| `Left` | length | `AUTO` |  | The inset of an absolute block from its parent's left side. |
| `Top` | length | `AUTO` |  | The inset of an absolute block from its parent's top side. |
| `Right` | length | `AUTO` |  | The inset of an absolute block from its parent's right side. |
| `Bottom` | length | `AUTO` |  | The inset of an absolute block from its parent's bottom side. |
| `Translate_X` | number | `0` |  | Moves the painted block sideways without changing the layout. |
| `Translate_Y` | number | `0` |  | Moves the painted block up or down without changing the layout. |
| `Scale` | number | `1` |  | Scales the painted block around its center; 1 is its own size. |
| `Rotation` | number | `0` |  | Rotates the painted block, in degrees. |
| `Clip_Children` | true or false | `false` |  | Clips the children to the block; the block's own paint is not clipped. |
| `Role` | `BUTTON` `CHECKBOX` `RADIO` `SWITCH` `SLIDER` `PROGRESSBAR` `LINK` `TEXTBOX` `TAB` `TABLIST` `TABPANEL` `MENU` `MENUITEM` `DIALOG` `ALERT` `LIST` `LISTITEM` `LISTBOX` `OPTION` `TREE` `TREEITEM` `HEADING` `IMG` `GROUP` `NONE` `SEPARATOR` | none |  | What assistive technology announces the block as. |
| `Description` | text | none |  | A longer description for assistive technology; the text of a Tooltip (the text form, or the one Text of an inline Tooltip { }) is also the description, because the open tip is hidden from assistive technology. |
| `Live` | `POLITE` `ASSERTIVE` | none |  | Announces changes of the block: POLITE waits for a pause, ASSERTIVE interrupts. |
| `Focusable` | true or false | `false` |  | Whether the block takes keyboard focus. A block that takes input is focusable unless it says false: a Button, a Toggle, a Checkbox, a Slider, a List, a Menu and a TextField (a List and a Menu are one stop each); a disabled block takes none, nor does one that is not visible or sits in a closed Expander. Keyboard focus shows as a ring made of a shadow, so only a block that takes Shadows (a Box, FlexBox, Rectangle, ScrollBox or TextField) shows one: put Focusable on one of those, not on a Text, an SVG or a shape. |
| `Tab_Index` | whole number | none |  | Only 0 is accepted, and it changes nothing: the order Tab (and Shift+Tab) follows is the order of the file. A number above 0 is an error; tesserae-shell migrate rewrites a file that has one (a surface's goes into Focus_Order on the Shell). |
| `Reorder_Row` | true or false | `false` |  | Marks the block as a row of a Reorderable list (needed with Reorder_Items: MARKED). |
| `Reorder_Exempt` | true or false | `false` |  | A press on this row starts no drag (it has its own use of the press); Alt and an arrow still move it. |
| `Reorder_Handle` | true or false | `false` |  | Once any part of a row has it, only a press on such a part starts the row's drag. |
| `Value` | text or number | none |  | The accessible value of a control, a number or a string; set by a module, not written in a shell file. |
| `Value_Min` | number | none |  | The least value of a control, for assistive technology; set by a module. |
| `Value_Max` | number | none |  | The greatest value of a control, for assistive technology; set by a module. |
| `Value_Step` | number | none |  | The step of a control's value, for assistive technology; set by a module. |
| `Value_Text` | text | none |  | The value of a control in words for assistive technology ('45 percent', '1:23 of 3:45'); set by a module. |
| `Checked` | true or false | none |  | Whether the block is checked, for a toggle or a checkbox; set by a module. |
| `Selected` | true or false | none |  | Whether the block is the selected entry of a list; set by a module. |
| `Expanded` | true or false | none |  | Whether the block's submenu or section is open; set by a module. |
| `Toggles` | true or false | `false` |  | Makes a click flip Checked and raise On_Changed: the block acts as a toggle or a checkbox. |
| `Selection_Mode` | `NONE` `SINGLE` `MULTIPLE` | `NONE` |  | SINGLE makes the block's children the entries of a list of which one is chosen; MULTIPLE lets any set be chosen (the engine's container selection, tre 0.6.13); NONE is a plain block. |
| `Chosen` | text | none |  | The Key of the chosen entry of a list; the Keys of the chosen entries, joined by a comma, of a MULTIPLE one. |
| `Active_Descendant` | text | none |  | The node id of the list whose chosen entry a screen reader reads as the current item of this text field (the keyboard stays in the field). A module writes the List's Name on the TextInput call; the shell turns it into the id. |
| `Slides` | `NONE` `HORIZONTAL` `VERTICAL` | `NONE` |  | Makes the block a slider along its axis: HORIZONTAL or VERTICAL; NONE is a plain block. |
| `Reveals` | `NONE` `OPEN` `CLOSED` | `NONE` |  | Makes the block an expander: OPEN or CLOSED is the state the module wants; the block raises On_Changed (event.value true or false) when its size has finished easing there. NONE is a plain block. |
| `Menu_Item` | true or false | `false` |  | Makes the block take the pointer as a menu item. |
| `Opens` | text | none |  | The Name of the Popup this menu item opens as its submenu; empty opens nothing. |
| `Reorderable` | true or false | `false` |  | Lets the user reorder the block's children (the rows) by dragging one with the pointer, or with Alt and an arrow on the focused row; the block raises On_Reorder, and the module that holds the list moves the entry (the engine never changes the tree). Needs tesserae-engine 0.6.18, development channel only: on any other engine the key is accepted and has no effect, and the keyboard and menu paths of the module remain. |
| `Reorder_Axis` | `AUTO` `VERTICAL` `HORIZONTAL` | `AUTO` |  | How the rows lie: AUTO takes the flex direction of the rows' parent (sideways for a ScrollBox that scrolls sideways), VERTICAL or HORIZONTAL says it. A wrapping row finds the gap in the nearest line. |
| `Reorder_Items` | `ALL` `MARKED` | `ALL` |  | Which children are rows: ALL, or MARKED for only those with Reorder_Row (the indexes of On_Reorder count the rows). |
| `Reorder_Line_Color` | color | none |  | The color of the line that shows where a dropped row goes (the scheme's primary color when absent). |
| `Reorder_Line_Thickness` | number | `2` |  | The thickness of the drop line, in pixels (2). |
| `Reorder_Ghost` | true or false | `true` |  | Whether a copy of the dragged row follows the pointer (true). |
| `Reorder_Ghost_Opacity` | number | `0.92` |  | The opacity of that copy, 0.0 to 1.0 (0.92). |
| `Reorder_Announce` | text | none |  | What the engine says, politely, when a row moves, with {position} (from 1) and {count}. Empty when absent: the module announces the move itself, with the row's name. |
| `Orientation` | `VERTICAL` `HORIZONTAL` | `VERTICAL` |  | The scrolling direction: VERTICAL or HORIZONTAL. |
| `Scroll_Offset` | number | `0` |  | How far the content is scrolled, in pixels. |

A `Style { }` block of a ScrollBox takes:

| Style key | Value | Default | What it does |
|---|---|---|---|
| `Transition` | list of text | none | The keys whose change animates, a key name or a list of them. |
| `Duration` | milliseconds | `200` | How long a change of a Transition key takes, in milliseconds. |
| `Easing` | `STANDARD` `EMPHASIZED` `LINEAR` | `STANDARD` | The curve of the animation: STANDARD, EMPHASIZED or LINEAR. |
| `Opacity` | number | `1` | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |
| `Elevation` | percentage | `0%` | How high the block floats: a percentage of the theme's largest shadow (0% is no shadow) or a level, LEVEL_0 to LEVEL_5, whose two shadows the theme holds (a menu is LEVEL_2, a dialog LEVEL_3). |
| `Shadows` | shadows | none | A list of Shadow blocks, the first on top; it replaces Elevation when both are written. |
| `Outline_Width` | number | `0` | The width of a line drawn outside the block, off its edge by Outline_Offset (the keyboard focus ring uses it, in :focused). 0 draws none. |
| `Outline_Offset` | number | `0` | The gap between the block and its outline. |
| `Outline_Color` | color | none | The color of the outline. |
| `Scrollbar_Width` | number | `4` | The painted thickness of the scrollbar thumb, in pixels (the theme's scrollbar.width, 8). |
| `Scrollbar_Hit_Width` | number | `16` | The pointer-sensitive thickness of the scrollbar (12). |
| `Scrollbar_Margin` | number | `2` | The space between the thumb and the container's edge, and the lane's end (2). |
| `Scrollbar_Min_Length` | number | `32` | The shortest the thumb gets along its axis (32). |
| `Scrollbar_Gutter` | number | `0` | The space reserved at the end edge of an axis that overflows (12). |
| `Scrollbar_Radius` | number | `2` | The corner radius of the thumb (4). |
| `Scrollbar_Opacity` | number | `1` | The opacity of the thumb at rest, 0 to 1 (0.70). |
| `Scrollbar_Opacity_Hover` | number | `1` | The opacity of the thumb under the pointer (0.80). |
| `Scrollbar_Opacity_Drag` | number | `1` | The opacity of the thumb while it is dragged (1.00). |
| `Scrollbar_Fill` | color | none | The color of the thumb at rest (the theme's muted ink). |
| `Scrollbar_Fill_Hover` | color | none | The color of the thumb under the pointer. |
| `Scrollbar_Fill_Drag` | color | none | The color of the thumb while it is dragged. |
| `Scrollbar_Track_Fill` | color | none | The color of the lane the thumb runs in (none by default). |
| `Scroll_Wheel_Notch` | number | `40` | The distance of one wheel notch, in pixels (40). |
| `Scroll_Key_Line` | number | `40` | The distance of an arrow key, in pixels (40). |
| `Scroll_Page_Fraction` | number | `1` | The share of the viewport a Page key or a lane click moves (0.9). |
| `Scrollbar_Show` | `OVERFLOW` `ALWAYS` `AUTO_HIDE` `NEVER` | `OVERFLOW` | When the scrollbar shows: OVERFLOW (when the content overflows, the default), ALWAYS, AUTO_HIDE or NEVER. |

Events it raises: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Changed`, `On_Released`, `On_Reorder`.

Inside it: `Box`, `FlexBox`, `Text`, `Rectangle`, `ScrollBox`, `Spacer`, `Terminal`, `SVG`, `Bitmap`, `Circle`, `Ring`, `Path`, `Marquee`, `TextField`.

### Spacer

Takes the free space between its siblings in a flex container.

```tdl
Spacer { }
```

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Name` | name | none |  | The unique name of this block in the shell: letters, digits and _, starting with a letter. Actions and Attach_To refer to it. |
| `Part` | name | none |  | In a module's layout: names a part of the module that a stylesheet addresses as Module::part; unique in the module. |
| `Class` | list of name | none |  | One style class name, or a list of them; the rules of those classes apply to the block. |
| `Tooltip` | tooltip | none |  | What opens when the pointer rests on the block: the Name of a Popup, a short text or an inline Tooltip block. |
| `Density` | `DEFAULT` `COMPACT` `DENSE` | none |  | The density level of the sizes this block (a surface, or any block in it) and everything under it read: DEFAULT, COMPACT or DENSE (Spacing and Density). Left out, the nearest ancestor's applies, then the surface's, then the app density (Appearance.Density). A number written on a block wins over any level. A Popup takes its own Density, else its opener's, else the app density. |
| `Key` | text | none |  | The name of an entry of a list in a module's layout; an entry of a For has its repeater's key unless it writes one. A For may name several variables (For i, item In &lt;\| enumerate(items) \|>): each item is unpacked over them. |
| `Visible` | true or false | `true` |  | False hides the block from everyone, assistive technology included, and it takes no space. |
| `Enabled` | true or false | `true` |  | False disables the block: it ignores input, takes the disabled style state and is announced as disabled. |
| `Width` | length | `AUTO` |  | The width: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free space). |
| `Height` | length | `AUTO` |  | The height: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free space). |
| `Min_Width` | length | none |  | The least width the block may resolve to, in pixels or a percentage. |
| `Min_Height` | length | none |  | The least height the block may resolve to, in pixels or a percentage. |
| `Max_Width` | length | none |  | The greatest width the block may resolve to, in pixels or a percentage. |
| `Max_Height` | length | none |  | The greatest height the block may resolve to, in pixels or a percentage. |
| `Aspect_Ratio` | number | none |  | The width over the height, above 0; the other side follows from it. |
| `Margin` | sides | `0` |  | Transparent space around the block: one number or four (left, top, right, bottom). |
| `Flex_Grow` | number | `1` |  | How much of the free space along the parent's flex axis the block takes, relative to its siblings. |
| `Flex_Shrink` | number | `1` |  | How much the block gives up, relative to its siblings, when the parent is too small. |
| `Align_Self` | `START` `CENTER` `END` `STRETCH` | none |  | Where this block sits across its parent's flex axis, replacing the parent's Align_Items. |
| `Z_Index` | whole number | `0` |  | The paint order among siblings; a higher number paints later, on top. |
| `Label` | text | none |  | The name assistive technology reads aloud; a text node's words are not exposed alone, so the block carries the label. |
| `Tooltip_When_Disabled` | true or false | none |  | Lets a disabled block open its tooltip; without it a disabled block opens none. |
| `Tooltip_When_Cut` | true or false | none |  | Opens the block's tooltip only while a Text inside it is cut short (it does not fit its width); put it, with the Tooltip, on the block around the Text, since a Text raises no pointer events. |
| `A11y_Hidden` | true or false | `false` |  | Hides the block from assistive technology while it stays visible. |
| `Opacity` | number | `1` |  | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |
| `Position` | `RELATIVE` `ABSOLUTE` | `RELATIVE` |  | RELATIVE lays the block out in its parent; ABSOLUTE takes it out of the layout and places it by Left, Top, Right and Bottom. |
| `Left` | length | `AUTO` |  | The inset of an absolute block from its parent's left side. |
| `Top` | length | `AUTO` |  | The inset of an absolute block from its parent's top side. |
| `Right` | length | `AUTO` |  | The inset of an absolute block from its parent's right side. |
| `Bottom` | length | `AUTO` |  | The inset of an absolute block from its parent's bottom side. |
| `Translate_X` | number | `0` |  | Moves the painted block sideways without changing the layout. |
| `Translate_Y` | number | `0` |  | Moves the painted block up or down without changing the layout. |
| `Scale` | number | `1` |  | Scales the painted block around its center; 1 is its own size. |
| `Rotation` | number | `0` |  | Rotates the painted block, in degrees. |
| `Clip_Children` | true or false | `false` |  | Clips the children to the block; the block's own paint is not clipped. |
| `Role` | `BUTTON` `CHECKBOX` `RADIO` `SWITCH` `SLIDER` `PROGRESSBAR` `LINK` `TEXTBOX` `TAB` `TABLIST` `TABPANEL` `MENU` `MENUITEM` `DIALOG` `ALERT` `LIST` `LISTITEM` `LISTBOX` `OPTION` `TREE` `TREEITEM` `HEADING` `IMG` `GROUP` `NONE` `SEPARATOR` | none |  | What assistive technology announces the block as. |
| `Description` | text | none |  | A longer description for assistive technology; the text of a Tooltip (the text form, or the one Text of an inline Tooltip { }) is also the description, because the open tip is hidden from assistive technology. |
| `Live` | `POLITE` `ASSERTIVE` | none |  | Announces changes of the block: POLITE waits for a pause, ASSERTIVE interrupts. |
| `Focusable` | true or false | `false` |  | Whether the block takes keyboard focus. A block that takes input is focusable unless it says false: a Button, a Toggle, a Checkbox, a Slider, a List, a Menu and a TextField (a List and a Menu are one stop each); a disabled block takes none, nor does one that is not visible or sits in a closed Expander. Keyboard focus shows as a ring made of a shadow, so only a block that takes Shadows (a Box, FlexBox, Rectangle, ScrollBox or TextField) shows one: put Focusable on one of those, not on a Text, an SVG or a shape. |
| `Tab_Index` | whole number | none |  | Only 0 is accepted, and it changes nothing: the order Tab (and Shift+Tab) follows is the order of the file. A number above 0 is an error; tesserae-shell migrate rewrites a file that has one (a surface's goes into Focus_Order on the Shell). |
| `Reorder_Row` | true or false | `false` |  | Marks the block as a row of a Reorderable list (needed with Reorder_Items: MARKED). |
| `Reorder_Exempt` | true or false | `false` |  | A press on this row starts no drag (it has its own use of the press); Alt and an arrow still move it. |
| `Reorder_Handle` | true or false | `false` |  | Once any part of a row has it, only a press on such a part starts the row's drag. |
| `Value` | text or number | none |  | The accessible value of a control, a number or a string; set by a module, not written in a shell file. |
| `Value_Min` | number | none |  | The least value of a control, for assistive technology; set by a module. |
| `Value_Max` | number | none |  | The greatest value of a control, for assistive technology; set by a module. |
| `Value_Step` | number | none |  | The step of a control's value, for assistive technology; set by a module. |
| `Value_Text` | text | none |  | The value of a control in words for assistive technology ('45 percent', '1:23 of 3:45'); set by a module. |
| `Checked` | true or false | none |  | Whether the block is checked, for a toggle or a checkbox; set by a module. |
| `Selected` | true or false | none |  | Whether the block is the selected entry of a list; set by a module. |
| `Expanded` | true or false | none |  | Whether the block's submenu or section is open; set by a module. |
| `Toggles` | true or false | `false` |  | Makes a click flip Checked and raise On_Changed: the block acts as a toggle or a checkbox. |
| `Selection_Mode` | `NONE` `SINGLE` `MULTIPLE` | `NONE` |  | SINGLE makes the block's children the entries of a list of which one is chosen; MULTIPLE lets any set be chosen (the engine's container selection, tre 0.6.13); NONE is a plain block. |
| `Chosen` | text | none |  | The Key of the chosen entry of a list; the Keys of the chosen entries, joined by a comma, of a MULTIPLE one. |
| `Active_Descendant` | text | none |  | The node id of the list whose chosen entry a screen reader reads as the current item of this text field (the keyboard stays in the field). A module writes the List's Name on the TextInput call; the shell turns it into the id. |
| `Slides` | `NONE` `HORIZONTAL` `VERTICAL` | `NONE` |  | Makes the block a slider along its axis: HORIZONTAL or VERTICAL; NONE is a plain block. |
| `Reveals` | `NONE` `OPEN` `CLOSED` | `NONE` |  | Makes the block an expander: OPEN or CLOSED is the state the module wants; the block raises On_Changed (event.value true or false) when its size has finished easing there. NONE is a plain block. |
| `Menu_Item` | true or false | `false` |  | Makes the block take the pointer as a menu item. |
| `Opens` | text | none |  | The Name of the Popup this menu item opens as its submenu; empty opens nothing. |

Events it raises: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`.

### Terminal

A terminal emulator running a shell in a grid of Cols by Rows cells.

```tdl
Terminal { Cols: 100, Rows: 24 }
```

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Name` | name | none |  | The unique name of this block in the shell: letters, digits and _, starting with a letter. Actions and Attach_To refer to it. |
| `Part` | name | none |  | In a module's layout: names a part of the module that a stylesheet addresses as Module::part; unique in the module. |
| `Class` | list of name | none |  | One style class name, or a list of them; the rules of those classes apply to the block. |
| `Density` | `DEFAULT` `COMPACT` `DENSE` | none |  | The density level of the sizes this block (a surface, or any block in it) and everything under it read: DEFAULT, COMPACT or DENSE (Spacing and Density). Left out, the nearest ancestor's applies, then the surface's, then the app density (Appearance.Density). A number written on a block wins over any level. A Popup takes its own Density, else its opener's, else the app density. |
| `Key` | text | none |  | The name of an entry of a list in a module's layout; an entry of a For has its repeater's key unless it writes one. A For may name several variables (For i, item In &lt;\| enumerate(items) \|>): each item is unpacked over them. |
| `Visible` | true or false | `true` |  | False hides the block from everyone, assistive technology included, and it takes no space. |
| `Enabled` | true or false | `true` |  | False disables the block: it ignores input, takes the disabled style state and is announced as disabled. |
| `Min_Width` | length | none |  | The least width the block may resolve to, in pixels or a percentage. |
| `Min_Height` | length | none |  | The least height the block may resolve to, in pixels or a percentage. |
| `Max_Width` | length | none |  | The greatest width the block may resolve to, in pixels or a percentage. |
| `Max_Height` | length | none |  | The greatest height the block may resolve to, in pixels or a percentage. |
| `Aspect_Ratio` | number | none |  | The width over the height, above 0; the other side follows from it. |
| `Margin` | sides | `0` |  | Transparent space around the block: one number or four (left, top, right, bottom). |
| `Flex_Grow` | number | `0` |  | How much of the free space along the parent's flex axis the block takes, relative to its siblings. |
| `Flex_Shrink` | number | `1` |  | How much the block gives up, relative to its siblings, when the parent is too small. |
| `Align_Self` | `START` `CENTER` `END` `STRETCH` | none |  | Where this block sits across its parent's flex axis, replacing the parent's Align_Items. |
| `Z_Index` | whole number | `0` |  | The paint order among siblings; a higher number paints later, on top. |
| `Label` | text | none |  | The name assistive technology reads aloud; a text node's words are not exposed alone, so the block carries the label. |
| `Tooltip_When_Disabled` | true or false | none |  | Lets a disabled block open its tooltip; without it a disabled block opens none. |
| `Tooltip_When_Cut` | true or false | none |  | Opens the block's tooltip only while a Text inside it is cut short (it does not fit its width); put it, with the Tooltip, on the block around the Text, since a Text raises no pointer events. |
| `A11y_Hidden` | true or false | `false` |  | Hides the block from assistive technology while it stays visible. |
| `Opacity` | number | `1` |  | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |
| `Position` | `RELATIVE` `ABSOLUTE` | `RELATIVE` |  | RELATIVE lays the block out in its parent; ABSOLUTE takes it out of the layout and places it by Left, Top, Right and Bottom. |
| `Left` | length | `AUTO` |  | The inset of an absolute block from its parent's left side. |
| `Top` | length | `AUTO` |  | The inset of an absolute block from its parent's top side. |
| `Right` | length | `AUTO` |  | The inset of an absolute block from its parent's right side. |
| `Bottom` | length | `AUTO` |  | The inset of an absolute block from its parent's bottom side. |
| `Translate_X` | number | `0` |  | Moves the painted block sideways without changing the layout. |
| `Translate_Y` | number | `0` |  | Moves the painted block up or down without changing the layout. |
| `Scale` | number | `1` |  | Scales the painted block around its center; 1 is its own size. |
| `Rotation` | number | `0` |  | Rotates the painted block, in degrees. |
| `Clip_Children` | true or false | `false` |  | Clips the children to the block; the block's own paint is not clipped. |
| `Role` | `BUTTON` `CHECKBOX` `RADIO` `SWITCH` `SLIDER` `PROGRESSBAR` `LINK` `TEXTBOX` `TAB` `TABLIST` `TABPANEL` `MENU` `MENUITEM` `DIALOG` `ALERT` `LIST` `LISTITEM` `LISTBOX` `OPTION` `TREE` `TREEITEM` `HEADING` `IMG` `GROUP` `NONE` `SEPARATOR` | `TEXTBOX` |  | What assistive technology announces the block as. |
| `Description` | text | none |  | A longer description for assistive technology; the text of a Tooltip (the text form, or the one Text of an inline Tooltip { }) is also the description, because the open tip is hidden from assistive technology. |
| `Live` | `POLITE` `ASSERTIVE` | none |  | Announces changes of the block: POLITE waits for a pause, ASSERTIVE interrupts. |
| `Focusable` | true or false | `true` |  | Whether the block takes keyboard focus. A block that takes input is focusable unless it says false: a Button, a Toggle, a Checkbox, a Slider, a List, a Menu and a TextField (a List and a Menu are one stop each); a disabled block takes none, nor does one that is not visible or sits in a closed Expander. Keyboard focus shows as a ring made of a shadow, so only a block that takes Shadows (a Box, FlexBox, Rectangle, ScrollBox or TextField) shows one: put Focusable on one of those, not on a Text, an SVG or a shape. |
| `Tab_Index` | whole number | none |  | Only 0 is accepted, and it changes nothing: the order Tab (and Shift+Tab) follows is the order of the file. A number above 0 is an error; tesserae-shell migrate rewrites a file that has one (a surface's goes into Focus_Order on the Shell). |
| `Reorder_Row` | true or false | `false` |  | Marks the block as a row of a Reorderable list (needed with Reorder_Items: MARKED). |
| `Reorder_Exempt` | true or false | `false` |  | A press on this row starts no drag (it has its own use of the press); Alt and an arrow still move it. |
| `Reorder_Handle` | true or false | `false` |  | Once any part of a row has it, only a press on such a part starts the row's drag. |
| `Value` | text or number | none |  | The accessible value of a control, a number or a string; set by a module, not written in a shell file. |
| `Value_Min` | number | none |  | The least value of a control, for assistive technology; set by a module. |
| `Value_Max` | number | none |  | The greatest value of a control, for assistive technology; set by a module. |
| `Value_Step` | number | none |  | The step of a control's value, for assistive technology; set by a module. |
| `Value_Text` | text | none |  | The value of a control in words for assistive technology ('45 percent', '1:23 of 3:45'); set by a module. |
| `Checked` | true or false | none |  | Whether the block is checked, for a toggle or a checkbox; set by a module. |
| `Selected` | true or false | none |  | Whether the block is the selected entry of a list; set by a module. |
| `Expanded` | true or false | none |  | Whether the block's submenu or section is open; set by a module. |
| `Toggles` | true or false | `false` |  | Makes a click flip Checked and raise On_Changed: the block acts as a toggle or a checkbox. |
| `Selection_Mode` | `NONE` `SINGLE` `MULTIPLE` | `NONE` |  | SINGLE makes the block's children the entries of a list of which one is chosen; MULTIPLE lets any set be chosen (the engine's container selection, tre 0.6.13); NONE is a plain block. |
| `Chosen` | text | none |  | The Key of the chosen entry of a list; the Keys of the chosen entries, joined by a comma, of a MULTIPLE one. |
| `Active_Descendant` | text | none |  | The node id of the list whose chosen entry a screen reader reads as the current item of this text field (the keyboard stays in the field). A module writes the List's Name on the TextInput call; the shell turns it into the id. |
| `Slides` | `NONE` `HORIZONTAL` `VERTICAL` | `NONE` |  | Makes the block a slider along its axis: HORIZONTAL or VERTICAL; NONE is a plain block. |
| `Reveals` | `NONE` `OPEN` `CLOSED` | `NONE` |  | Makes the block an expander: OPEN or CLOSED is the state the module wants; the block raises On_Changed (event.value true or false) when its size has finished easing there. NONE is a plain block. |
| `Menu_Item` | true or false | `false` |  | Makes the block take the pointer as a menu item. |
| `Opens` | text | none |  | The Name of the Popup this menu item opens as its submenu; empty opens nothing. |
| `Shell` | text | none |  | Selects the login shell a Terminal runs: "$SHELL" (or the shell's own path); no other program is accepted. Your login shell when absent. |
| `Cols` | whole number | `80` |  | The columns of a Terminal's grid (default 80). |
| `Rows` | whole number | `24` |  | The rows of a Terminal's grid (default 24). |
| `Scrollback_Lines` | whole number | none |  | How many lines a Terminal keeps above the grid. |
| `Font_Family` | font | `"Hack Nerd Font Mono"` |  | A font family name, or a list of them in the order of fallback. |
| `Font_Size` | number | `14` |  | The size of the type, above 0. |

### SVG

An SVG image from a file or an icon set; it takes the Foreground color.

```tdl
SVG { Icon: "mdi:account", Width: 16, Height: 16 }
```

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Name` | name | none |  | The unique name of this block in the shell: letters, digits and _, starting with a letter. Actions and Attach_To refer to it. |
| `Part` | name | none |  | In a module's layout: names a part of the module that a stylesheet addresses as Module::part; unique in the module. |
| `Class` | list of name | none |  | One style class name, or a list of them; the rules of those classes apply to the block. |
| `Tooltip` | tooltip | none |  | What opens when the pointer rests on the block: the Name of a Popup, a short text or an inline Tooltip block. |
| `Density` | `DEFAULT` `COMPACT` `DENSE` | none |  | The density level of the sizes this block (a surface, or any block in it) and everything under it read: DEFAULT, COMPACT or DENSE (Spacing and Density). Left out, the nearest ancestor's applies, then the surface's, then the app density (Appearance.Density). A number written on a block wins over any level. A Popup takes its own Density, else its opener's, else the app density. |
| `Key` | text | none |  | The name of an entry of a list in a module's layout; an entry of a For has its repeater's key unless it writes one. A For may name several variables (For i, item In &lt;\| enumerate(items) \|>): each item is unpacked over them. |
| `Visible` | true or false | `true` |  | False hides the block from everyone, assistive technology included, and it takes no space. |
| `Enabled` | true or false | `true` |  | False disables the block: it ignores input, takes the disabled style state and is announced as disabled. |
| `Width` | length | `AUTO` |  | The width: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free space). |
| `Height` | length | `AUTO` |  | The height: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free space). |
| `Min_Width` | length | none |  | The least width the block may resolve to, in pixels or a percentage. |
| `Min_Height` | length | none |  | The least height the block may resolve to, in pixels or a percentage. |
| `Max_Width` | length | none |  | The greatest width the block may resolve to, in pixels or a percentage. |
| `Max_Height` | length | none |  | The greatest height the block may resolve to, in pixels or a percentage. |
| `Aspect_Ratio` | number | `1` |  | The width over the height, above 0; the other side follows from it. |
| `Margin` | sides | `0` |  | Transparent space around the block: one number or four (left, top, right, bottom). |
| `Flex_Grow` | number | `0` |  | How much of the free space along the parent's flex axis the block takes, relative to its siblings. |
| `Flex_Shrink` | number | `1` |  | How much the block gives up, relative to its siblings, when the parent is too small. |
| `Align_Self` | `START` `CENTER` `END` `STRETCH` | none |  | Where this block sits across its parent's flex axis, replacing the parent's Align_Items. |
| `Z_Index` | whole number | `0` |  | The paint order among siblings; a higher number paints later, on top. |
| `Label` | text | none |  | The name assistive technology reads aloud; a text node's words are not exposed alone, so the block carries the label. |
| `Tooltip_When_Disabled` | true or false | none |  | Lets a disabled block open its tooltip; without it a disabled block opens none. |
| `Tooltip_When_Cut` | true or false | none |  | Opens the block's tooltip only while a Text inside it is cut short (it does not fit its width); put it, with the Tooltip, on the block around the Text, since a Text raises no pointer events. |
| `A11y_Hidden` | true or false | `true` |  | Hides the block from assistive technology while it stays visible. |
| `Opacity` | number | `1` |  | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |
| `Position` | `RELATIVE` `ABSOLUTE` | `RELATIVE` |  | RELATIVE lays the block out in its parent; ABSOLUTE takes it out of the layout and places it by Left, Top, Right and Bottom. |
| `Left` | length | `AUTO` |  | The inset of an absolute block from its parent's left side. |
| `Top` | length | `AUTO` |  | The inset of an absolute block from its parent's top side. |
| `Right` | length | `AUTO` |  | The inset of an absolute block from its parent's right side. |
| `Bottom` | length | `AUTO` |  | The inset of an absolute block from its parent's bottom side. |
| `Translate_X` | number | `0` |  | Moves the painted block sideways without changing the layout. |
| `Translate_Y` | number | `0` |  | Moves the painted block up or down without changing the layout. |
| `Scale` | number | `1` |  | Scales the painted block around its center; 1 is its own size. |
| `Rotation` | number | `0` |  | Rotates the painted block, in degrees. |
| `Clip_Children` | true or false | `false` |  | Clips the children to the block; the block's own paint is not clipped. |
| `Role` | `BUTTON` `CHECKBOX` `RADIO` `SWITCH` `SLIDER` `PROGRESSBAR` `LINK` `TEXTBOX` `TAB` `TABLIST` `TABPANEL` `MENU` `MENUITEM` `DIALOG` `ALERT` `LIST` `LISTITEM` `LISTBOX` `OPTION` `TREE` `TREEITEM` `HEADING` `IMG` `GROUP` `NONE` `SEPARATOR` | none |  | What assistive technology announces the block as. |
| `Description` | text | none |  | A longer description for assistive technology; the text of a Tooltip (the text form, or the one Text of an inline Tooltip { }) is also the description, because the open tip is hidden from assistive technology. |
| `Live` | `POLITE` `ASSERTIVE` | none |  | Announces changes of the block: POLITE waits for a pause, ASSERTIVE interrupts. |
| `Focusable` | true or false | `false` |  | Whether the block takes keyboard focus. A block that takes input is focusable unless it says false: a Button, a Toggle, a Checkbox, a Slider, a List, a Menu and a TextField (a List and a Menu are one stop each); a disabled block takes none, nor does one that is not visible or sits in a closed Expander. Keyboard focus shows as a ring made of a shadow, so only a block that takes Shadows (a Box, FlexBox, Rectangle, ScrollBox or TextField) shows one: put Focusable on one of those, not on a Text, an SVG or a shape. |
| `Tab_Index` | whole number | none |  | Only 0 is accepted, and it changes nothing: the order Tab (and Shift+Tab) follows is the order of the file. A number above 0 is an error; tesserae-shell migrate rewrites a file that has one (a surface's goes into Focus_Order on the Shell). |
| `Reorder_Row` | true or false | `false` |  | Marks the block as a row of a Reorderable list (needed with Reorder_Items: MARKED). |
| `Reorder_Exempt` | true or false | `false` |  | A press on this row starts no drag (it has its own use of the press); Alt and an arrow still move it. |
| `Reorder_Handle` | true or false | `false` |  | Once any part of a row has it, only a press on such a part starts the row's drag. |
| `Value` | text or number | none |  | The accessible value of a control, a number or a string; set by a module, not written in a shell file. |
| `Value_Min` | number | none |  | The least value of a control, for assistive technology; set by a module. |
| `Value_Max` | number | none |  | The greatest value of a control, for assistive technology; set by a module. |
| `Value_Step` | number | none |  | The step of a control's value, for assistive technology; set by a module. |
| `Value_Text` | text | none |  | The value of a control in words for assistive technology ('45 percent', '1:23 of 3:45'); set by a module. |
| `Checked` | true or false | none |  | Whether the block is checked, for a toggle or a checkbox; set by a module. |
| `Selected` | true or false | none |  | Whether the block is the selected entry of a list; set by a module. |
| `Expanded` | true or false | none |  | Whether the block's submenu or section is open; set by a module. |
| `Toggles` | true or false | `false` |  | Makes a click flip Checked and raise On_Changed: the block acts as a toggle or a checkbox. |
| `Selection_Mode` | `NONE` `SINGLE` `MULTIPLE` | `NONE` |  | SINGLE makes the block's children the entries of a list of which one is chosen; MULTIPLE lets any set be chosen (the engine's container selection, tre 0.6.13); NONE is a plain block. |
| `Chosen` | text | none |  | The Key of the chosen entry of a list; the Keys of the chosen entries, joined by a comma, of a MULTIPLE one. |
| `Active_Descendant` | text | none |  | The node id of the list whose chosen entry a screen reader reads as the current item of this text field (the keyboard stays in the field). A module writes the List's Name on the TextInput call; the shell turns it into the id. |
| `Slides` | `NONE` `HORIZONTAL` `VERTICAL` | `NONE` |  | Makes the block a slider along its axis: HORIZONTAL or VERTICAL; NONE is a plain block. |
| `Reveals` | `NONE` `OPEN` `CLOSED` | `NONE` |  | Makes the block an expander: OPEN or CLOSED is the state the module wants; the block raises On_Changed (event.value true or false) when its size has finished easing there. NONE is a plain block. |
| `Menu_Item` | true or false | `false` |  | Makes the block take the pointer as a menu item. |
| `Opens` | text | none |  | The Name of the Popup this menu item opens as its submenu; empty opens nothing. |
| `Source` | path | none | one of | The SVG file, written relative to the file that names it. |
| `Icon` | icon | none | one of | An icon name such as mdi:account; a prefix selects an icon set. An SVG has a Source or an Icon, not both. |
| `Color` | color | none |  | The color that currentColor takes in the SVG; the Foreground style key sets it from the theme. |

A `Style { }` block of a SVG takes:

| Style key | Value | Default | What it does |
|---|---|---|---|
| `Transition` | list of text | none | The keys whose change animates, a key name or a list of them. |
| `Duration` | milliseconds | `200` | How long a change of a Transition key takes, in milliseconds. |
| `Easing` | `STANDARD` `EMPHASIZED` `LINEAR` | `STANDARD` | The curve of the animation: STANDARD, EMPHASIZED or LINEAR. |
| `Foreground` | color | `$color.on_surface` | The color that currentColor takes in the SVG. |
| `Opacity` | number | `1` | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |

Events it raises: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`.

### Bitmap

A raster image from a file.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Name` | name | none |  | The unique name of this block in the shell: letters, digits and _, starting with a letter. Actions and Attach_To refer to it. |
| `Part` | name | none |  | In a module's layout: names a part of the module that a stylesheet addresses as Module::part; unique in the module. |
| `Class` | list of name | none |  | One style class name, or a list of them; the rules of those classes apply to the block. |
| `Tooltip` | tooltip | none |  | What opens when the pointer rests on the block: the Name of a Popup, a short text or an inline Tooltip block. |
| `Density` | `DEFAULT` `COMPACT` `DENSE` | none |  | The density level of the sizes this block (a surface, or any block in it) and everything under it read: DEFAULT, COMPACT or DENSE (Spacing and Density). Left out, the nearest ancestor's applies, then the surface's, then the app density (Appearance.Density). A number written on a block wins over any level. A Popup takes its own Density, else its opener's, else the app density. |
| `Key` | text | none |  | The name of an entry of a list in a module's layout; an entry of a For has its repeater's key unless it writes one. A For may name several variables (For i, item In &lt;\| enumerate(items) \|>): each item is unpacked over them. |
| `Visible` | true or false | `true` |  | False hides the block from everyone, assistive technology included, and it takes no space. |
| `Enabled` | true or false | `true` |  | False disables the block: it ignores input, takes the disabled style state and is announced as disabled. |
| `Width` | length | `AUTO` |  | The width: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free space). |
| `Height` | length | `AUTO` |  | The height: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free space). |
| `Min_Width` | length | none |  | The least width the block may resolve to, in pixels or a percentage. |
| `Min_Height` | length | none |  | The least height the block may resolve to, in pixels or a percentage. |
| `Max_Width` | length | none |  | The greatest width the block may resolve to, in pixels or a percentage. |
| `Max_Height` | length | none |  | The greatest height the block may resolve to, in pixels or a percentage. |
| `Aspect_Ratio` | number | none |  | The width over the height, above 0; the other side follows from it. |
| `Margin` | sides | `0` |  | Transparent space around the block: one number or four (left, top, right, bottom). |
| `Flex_Grow` | number | `0` |  | How much of the free space along the parent's flex axis the block takes, relative to its siblings. |
| `Flex_Shrink` | number | `1` |  | How much the block gives up, relative to its siblings, when the parent is too small. |
| `Align_Self` | `START` `CENTER` `END` `STRETCH` | none |  | Where this block sits across its parent's flex axis, replacing the parent's Align_Items. |
| `Z_Index` | whole number | `0` |  | The paint order among siblings; a higher number paints later, on top. |
| `Label` | text | none |  | The name assistive technology reads aloud; a text node's words are not exposed alone, so the block carries the label. |
| `Tooltip_When_Disabled` | true or false | none |  | Lets a disabled block open its tooltip; without it a disabled block opens none. |
| `Tooltip_When_Cut` | true or false | none |  | Opens the block's tooltip only while a Text inside it is cut short (it does not fit its width); put it, with the Tooltip, on the block around the Text, since a Text raises no pointer events. |
| `A11y_Hidden` | true or false | `true` |  | Hides the block from assistive technology while it stays visible. |
| `Opacity` | number | `1` |  | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |
| `Position` | `RELATIVE` `ABSOLUTE` | `RELATIVE` |  | RELATIVE lays the block out in its parent; ABSOLUTE takes it out of the layout and places it by Left, Top, Right and Bottom. |
| `Left` | length | `AUTO` |  | The inset of an absolute block from its parent's left side. |
| `Top` | length | `AUTO` |  | The inset of an absolute block from its parent's top side. |
| `Right` | length | `AUTO` |  | The inset of an absolute block from its parent's right side. |
| `Bottom` | length | `AUTO` |  | The inset of an absolute block from its parent's bottom side. |
| `Translate_X` | number | `0` |  | Moves the painted block sideways without changing the layout. |
| `Translate_Y` | number | `0` |  | Moves the painted block up or down without changing the layout. |
| `Scale` | number | `1` |  | Scales the painted block around its center; 1 is its own size. |
| `Rotation` | number | `0` |  | Rotates the painted block, in degrees. |
| `Clip_Children` | true or false | `false` |  | Clips the children to the block; the block's own paint is not clipped. |
| `Role` | `BUTTON` `CHECKBOX` `RADIO` `SWITCH` `SLIDER` `PROGRESSBAR` `LINK` `TEXTBOX` `TAB` `TABLIST` `TABPANEL` `MENU` `MENUITEM` `DIALOG` `ALERT` `LIST` `LISTITEM` `LISTBOX` `OPTION` `TREE` `TREEITEM` `HEADING` `IMG` `GROUP` `NONE` `SEPARATOR` | none |  | What assistive technology announces the block as. |
| `Description` | text | none |  | A longer description for assistive technology; the text of a Tooltip (the text form, or the one Text of an inline Tooltip { }) is also the description, because the open tip is hidden from assistive technology. |
| `Live` | `POLITE` `ASSERTIVE` | none |  | Announces changes of the block: POLITE waits for a pause, ASSERTIVE interrupts. |
| `Focusable` | true or false | `false` |  | Whether the block takes keyboard focus. A block that takes input is focusable unless it says false: a Button, a Toggle, a Checkbox, a Slider, a List, a Menu and a TextField (a List and a Menu are one stop each); a disabled block takes none, nor does one that is not visible or sits in a closed Expander. Keyboard focus shows as a ring made of a shadow, so only a block that takes Shadows (a Box, FlexBox, Rectangle, ScrollBox or TextField) shows one: put Focusable on one of those, not on a Text, an SVG or a shape. |
| `Tab_Index` | whole number | none |  | Only 0 is accepted, and it changes nothing: the order Tab (and Shift+Tab) follows is the order of the file. A number above 0 is an error; tesserae-shell migrate rewrites a file that has one (a surface's goes into Focus_Order on the Shell). |
| `Reorder_Row` | true or false | `false` |  | Marks the block as a row of a Reorderable list (needed with Reorder_Items: MARKED). |
| `Reorder_Exempt` | true or false | `false` |  | A press on this row starts no drag (it has its own use of the press); Alt and an arrow still move it. |
| `Reorder_Handle` | true or false | `false` |  | Once any part of a row has it, only a press on such a part starts the row's drag. |
| `Value` | text or number | none |  | The accessible value of a control, a number or a string; set by a module, not written in a shell file. |
| `Value_Min` | number | none |  | The least value of a control, for assistive technology; set by a module. |
| `Value_Max` | number | none |  | The greatest value of a control, for assistive technology; set by a module. |
| `Value_Step` | number | none |  | The step of a control's value, for assistive technology; set by a module. |
| `Value_Text` | text | none |  | The value of a control in words for assistive technology ('45 percent', '1:23 of 3:45'); set by a module. |
| `Checked` | true or false | none |  | Whether the block is checked, for a toggle or a checkbox; set by a module. |
| `Selected` | true or false | none |  | Whether the block is the selected entry of a list; set by a module. |
| `Expanded` | true or false | none |  | Whether the block's submenu or section is open; set by a module. |
| `Toggles` | true or false | `false` |  | Makes a click flip Checked and raise On_Changed: the block acts as a toggle or a checkbox. |
| `Selection_Mode` | `NONE` `SINGLE` `MULTIPLE` | `NONE` |  | SINGLE makes the block's children the entries of a list of which one is chosen; MULTIPLE lets any set be chosen (the engine's container selection, tre 0.6.13); NONE is a plain block. |
| `Chosen` | text | none |  | The Key of the chosen entry of a list; the Keys of the chosen entries, joined by a comma, of a MULTIPLE one. |
| `Active_Descendant` | text | none |  | The node id of the list whose chosen entry a screen reader reads as the current item of this text field (the keyboard stays in the field). A module writes the List's Name on the TextInput call; the shell turns it into the id. |
| `Slides` | `NONE` `HORIZONTAL` `VERTICAL` | `NONE` |  | Makes the block a slider along its axis: HORIZONTAL or VERTICAL; NONE is a plain block. |
| `Reveals` | `NONE` `OPEN` `CLOSED` | `NONE` |  | Makes the block an expander: OPEN or CLOSED is the state the module wants; the block raises On_Changed (event.value true or false) when its size has finished easing there. NONE is a plain block. |
| `Menu_Item` | true or false | `false` |  | Makes the block take the pointer as a menu item. |
| `Opens` | text | none |  | The Name of the Popup this menu item opens as its submenu; empty opens nothing. |
| `Source` | path | none | yes | The image file, written relative to the file that names it; the shell decodes it. |
| `Fit` | `FILL` `CONTAIN` `COVER` `NONE` | `CONTAIN` |  | How the image fits its box: FILL stretches it, CONTAIN shows all of it, COVER fills the box and crops, NONE keeps its size. |

A `Style { }` block of a Bitmap takes:

| Style key | Value | Default | What it does |
|---|---|---|---|
| `Transition` | list of text | none | The keys whose change animates, a key name or a list of them. |
| `Duration` | milliseconds | `200` | How long a change of a Transition key takes, in milliseconds. |
| `Easing` | `STANDARD` `EMPHASIZED` `LINEAR` | `STANDARD` | The curve of the animation: STANDARD, EMPHASIZED or LINEAR. |
| `Opacity` | number | `1` | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |

Events it raises: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`.

### Circle

A filled circle sized by its Diameter.

```tdl
Circle { Diameter: 12, Fill: $color.error }
```

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Name` | name | none |  | The unique name of this block in the shell: letters, digits and _, starting with a letter. Actions and Attach_To refer to it. |
| `Part` | name | none |  | In a module's layout: names a part of the module that a stylesheet addresses as Module::part; unique in the module. |
| `Class` | list of name | none |  | One style class name, or a list of them; the rules of those classes apply to the block. |
| `Tooltip` | tooltip | none |  | What opens when the pointer rests on the block: the Name of a Popup, a short text or an inline Tooltip block. |
| `Density` | `DEFAULT` `COMPACT` `DENSE` | none |  | The density level of the sizes this block (a surface, or any block in it) and everything under it read: DEFAULT, COMPACT or DENSE (Spacing and Density). Left out, the nearest ancestor's applies, then the surface's, then the app density (Appearance.Density). A number written on a block wins over any level. A Popup takes its own Density, else its opener's, else the app density. |
| `Key` | text | none |  | The name of an entry of a list in a module's layout; an entry of a For has its repeater's key unless it writes one. A For may name several variables (For i, item In &lt;\| enumerate(items) \|>): each item is unpacked over them. |
| `Visible` | true or false | `true` |  | False hides the block from everyone, assistive technology included, and it takes no space. |
| `Enabled` | true or false | `true` |  | False disables the block: it ignores input, takes the disabled style state and is announced as disabled. |
| `Min_Width` | length | none |  | The least width the block may resolve to, in pixels or a percentage. |
| `Min_Height` | length | none |  | The least height the block may resolve to, in pixels or a percentage. |
| `Max_Width` | length | none |  | The greatest width the block may resolve to, in pixels or a percentage. |
| `Max_Height` | length | none |  | The greatest height the block may resolve to, in pixels or a percentage. |
| `Aspect_Ratio` | number | none |  | The width over the height, above 0; the other side follows from it. |
| `Margin` | sides | `0` |  | Transparent space around the block: one number or four (left, top, right, bottom). |
| `Flex_Grow` | number | `0` |  | How much of the free space along the parent's flex axis the block takes, relative to its siblings. |
| `Flex_Shrink` | number | `1` |  | How much the block gives up, relative to its siblings, when the parent is too small. |
| `Align_Self` | `START` `CENTER` `END` `STRETCH` | none |  | Where this block sits across its parent's flex axis, replacing the parent's Align_Items. |
| `Z_Index` | whole number | `0` |  | The paint order among siblings; a higher number paints later, on top. |
| `Label` | text | none |  | The name assistive technology reads aloud; a text node's words are not exposed alone, so the block carries the label. |
| `Tooltip_When_Disabled` | true or false | none |  | Lets a disabled block open its tooltip; without it a disabled block opens none. |
| `Tooltip_When_Cut` | true or false | none |  | Opens the block's tooltip only while a Text inside it is cut short (it does not fit its width); put it, with the Tooltip, on the block around the Text, since a Text raises no pointer events. |
| `A11y_Hidden` | true or false | `true` |  | Hides the block from assistive technology while it stays visible. |
| `Opacity` | number | `1` |  | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |
| `Position` | `RELATIVE` `ABSOLUTE` | `RELATIVE` |  | RELATIVE lays the block out in its parent; ABSOLUTE takes it out of the layout and places it by Left, Top, Right and Bottom. |
| `Left` | length | `AUTO` |  | The inset of an absolute block from its parent's left side. |
| `Top` | length | `AUTO` |  | The inset of an absolute block from its parent's top side. |
| `Right` | length | `AUTO` |  | The inset of an absolute block from its parent's right side. |
| `Bottom` | length | `AUTO` |  | The inset of an absolute block from its parent's bottom side. |
| `Translate_X` | number | `0` |  | Moves the painted block sideways without changing the layout. |
| `Translate_Y` | number | `0` |  | Moves the painted block up or down without changing the layout. |
| `Scale` | number | `1` |  | Scales the painted block around its center; 1 is its own size. |
| `Rotation` | number | `0` |  | Rotates the painted block, in degrees. |
| `Clip_Children` | true or false | `false` |  | Clips the children to the block; the block's own paint is not clipped. |
| `Role` | `BUTTON` `CHECKBOX` `RADIO` `SWITCH` `SLIDER` `PROGRESSBAR` `LINK` `TEXTBOX` `TAB` `TABLIST` `TABPANEL` `MENU` `MENUITEM` `DIALOG` `ALERT` `LIST` `LISTITEM` `LISTBOX` `OPTION` `TREE` `TREEITEM` `HEADING` `IMG` `GROUP` `NONE` `SEPARATOR` | none |  | What assistive technology announces the block as. |
| `Description` | text | none |  | A longer description for assistive technology; the text of a Tooltip (the text form, or the one Text of an inline Tooltip { }) is also the description, because the open tip is hidden from assistive technology. |
| `Live` | `POLITE` `ASSERTIVE` | none |  | Announces changes of the block: POLITE waits for a pause, ASSERTIVE interrupts. |
| `Focusable` | true or false | `false` |  | Whether the block takes keyboard focus. A block that takes input is focusable unless it says false: a Button, a Toggle, a Checkbox, a Slider, a List, a Menu and a TextField (a List and a Menu are one stop each); a disabled block takes none, nor does one that is not visible or sits in a closed Expander. Keyboard focus shows as a ring made of a shadow, so only a block that takes Shadows (a Box, FlexBox, Rectangle, ScrollBox or TextField) shows one: put Focusable on one of those, not on a Text, an SVG or a shape. |
| `Tab_Index` | whole number | none |  | Only 0 is accepted, and it changes nothing: the order Tab (and Shift+Tab) follows is the order of the file. A number above 0 is an error; tesserae-shell migrate rewrites a file that has one (a surface's goes into Focus_Order on the Shell). |
| `Reorder_Row` | true or false | `false` |  | Marks the block as a row of a Reorderable list (needed with Reorder_Items: MARKED). |
| `Reorder_Exempt` | true or false | `false` |  | A press on this row starts no drag (it has its own use of the press); Alt and an arrow still move it. |
| `Reorder_Handle` | true or false | `false` |  | Once any part of a row has it, only a press on such a part starts the row's drag. |
| `Value` | text or number | none |  | The accessible value of a control, a number or a string; set by a module, not written in a shell file. |
| `Value_Min` | number | none |  | The least value of a control, for assistive technology; set by a module. |
| `Value_Max` | number | none |  | The greatest value of a control, for assistive technology; set by a module. |
| `Value_Step` | number | none |  | The step of a control's value, for assistive technology; set by a module. |
| `Value_Text` | text | none |  | The value of a control in words for assistive technology ('45 percent', '1:23 of 3:45'); set by a module. |
| `Checked` | true or false | none |  | Whether the block is checked, for a toggle or a checkbox; set by a module. |
| `Selected` | true or false | none |  | Whether the block is the selected entry of a list; set by a module. |
| `Expanded` | true or false | none |  | Whether the block's submenu or section is open; set by a module. |
| `Toggles` | true or false | `false` |  | Makes a click flip Checked and raise On_Changed: the block acts as a toggle or a checkbox. |
| `Selection_Mode` | `NONE` `SINGLE` `MULTIPLE` | `NONE` |  | SINGLE makes the block's children the entries of a list of which one is chosen; MULTIPLE lets any set be chosen (the engine's container selection, tre 0.6.13); NONE is a plain block. |
| `Chosen` | text | none |  | The Key of the chosen entry of a list; the Keys of the chosen entries, joined by a comma, of a MULTIPLE one. |
| `Active_Descendant` | text | none |  | The node id of the list whose chosen entry a screen reader reads as the current item of this text field (the keyboard stays in the field). A module writes the List's Name on the TextInput call; the shell turns it into the id. |
| `Slides` | `NONE` `HORIZONTAL` `VERTICAL` | `NONE` |  | Makes the block a slider along its axis: HORIZONTAL or VERTICAL; NONE is a plain block. |
| `Reveals` | `NONE` `OPEN` `CLOSED` | `NONE` |  | Makes the block an expander: OPEN or CLOSED is the state the module wants; the block raises On_Changed (event.value true or false) when its size has finished easing there. NONE is a plain block. |
| `Menu_Item` | true or false | `false` |  | Makes the block take the pointer as a menu item. |
| `Opens` | text | none |  | The Name of the Popup this menu item opens as its submenu; empty opens nothing. |
| `Diameter` | whole number | none | yes | The width and the height of the shape, in whole pixels above 0. |
| `Transition` | list of text | none |  | The keys whose change animates, a key name or a list of them. |
| `Duration` | milliseconds | `200` |  | How long a change of a Transition key takes, in milliseconds. |
| `Easing` | `STANDARD` `EMPHASIZED` `LINEAR` | `STANDARD` |  | The curve of the animation: STANDARD, EMPHASIZED or LINEAR. |
| `Fill` | color | `"#00000000"` |  | The fill of the circle, a color or a theme token. |
| `Border_Width` | number | `0` |  | The width of the border line; 0 draws none. |
| `Border_Color` | color | `"#00000000"` |  | The color of the border line, a color or a theme token. |

A `Style { }` block of a Circle takes:

| Style key | Value | Default | What it does |
|---|---|---|---|
| `Transition` | list of text | none | The keys whose change animates, a key name or a list of them. |
| `Duration` | milliseconds | `200` | How long a change of a Transition key takes, in milliseconds. |
| `Easing` | `STANDARD` `EMPHASIZED` `LINEAR` | `STANDARD` | The curve of the animation: STANDARD, EMPHASIZED or LINEAR. |
| `Fill` | color | `"#00000000"` | The fill of the circle, a color or a theme token. |
| `Border_Width` | number | `0` | The width of the border line; 0 draws none. |
| `Border_Color` | color | `"#00000000"` | The color of the border line, a color or a theme token. |
| `Margin` | sides | `0` | Transparent space around the block: one number or four (left, top, right, bottom). |
| `Opacity` | number | `1` | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |

Events it raises: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`.

### Ring

A circle drawn as a border only; Border_Width is its thickness.

```tdl
Ring { Diameter: 12, Border_Width: 2, Border_Color: $color.primary }
```

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Name` | name | none |  | The unique name of this block in the shell: letters, digits and _, starting with a letter. Actions and Attach_To refer to it. |
| `Part` | name | none |  | In a module's layout: names a part of the module that a stylesheet addresses as Module::part; unique in the module. |
| `Class` | list of name | none |  | One style class name, or a list of them; the rules of those classes apply to the block. |
| `Tooltip` | tooltip | none |  | What opens when the pointer rests on the block: the Name of a Popup, a short text or an inline Tooltip block. |
| `Density` | `DEFAULT` `COMPACT` `DENSE` | none |  | The density level of the sizes this block (a surface, or any block in it) and everything under it read: DEFAULT, COMPACT or DENSE (Spacing and Density). Left out, the nearest ancestor's applies, then the surface's, then the app density (Appearance.Density). A number written on a block wins over any level. A Popup takes its own Density, else its opener's, else the app density. |
| `Key` | text | none |  | The name of an entry of a list in a module's layout; an entry of a For has its repeater's key unless it writes one. A For may name several variables (For i, item In &lt;\| enumerate(items) \|>): each item is unpacked over them. |
| `Visible` | true or false | `true` |  | False hides the block from everyone, assistive technology included, and it takes no space. |
| `Enabled` | true or false | `true` |  | False disables the block: it ignores input, takes the disabled style state and is announced as disabled. |
| `Min_Width` | length | none |  | The least width the block may resolve to, in pixels or a percentage. |
| `Min_Height` | length | none |  | The least height the block may resolve to, in pixels or a percentage. |
| `Max_Width` | length | none |  | The greatest width the block may resolve to, in pixels or a percentage. |
| `Max_Height` | length | none |  | The greatest height the block may resolve to, in pixels or a percentage. |
| `Aspect_Ratio` | number | none |  | The width over the height, above 0; the other side follows from it. |
| `Margin` | sides | `0` |  | Transparent space around the block: one number or four (left, top, right, bottom). |
| `Flex_Grow` | number | `0` |  | How much of the free space along the parent's flex axis the block takes, relative to its siblings. |
| `Flex_Shrink` | number | `1` |  | How much the block gives up, relative to its siblings, when the parent is too small. |
| `Align_Self` | `START` `CENTER` `END` `STRETCH` | none |  | Where this block sits across its parent's flex axis, replacing the parent's Align_Items. |
| `Z_Index` | whole number | `0` |  | The paint order among siblings; a higher number paints later, on top. |
| `Label` | text | none |  | The name assistive technology reads aloud; a text node's words are not exposed alone, so the block carries the label. |
| `Tooltip_When_Disabled` | true or false | none |  | Lets a disabled block open its tooltip; without it a disabled block opens none. |
| `Tooltip_When_Cut` | true or false | none |  | Opens the block's tooltip only while a Text inside it is cut short (it does not fit its width); put it, with the Tooltip, on the block around the Text, since a Text raises no pointer events. |
| `A11y_Hidden` | true or false | `true` |  | Hides the block from assistive technology while it stays visible. |
| `Opacity` | number | `1` |  | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |
| `Position` | `RELATIVE` `ABSOLUTE` | `RELATIVE` |  | RELATIVE lays the block out in its parent; ABSOLUTE takes it out of the layout and places it by Left, Top, Right and Bottom. |
| `Left` | length | `AUTO` |  | The inset of an absolute block from its parent's left side. |
| `Top` | length | `AUTO` |  | The inset of an absolute block from its parent's top side. |
| `Right` | length | `AUTO` |  | The inset of an absolute block from its parent's right side. |
| `Bottom` | length | `AUTO` |  | The inset of an absolute block from its parent's bottom side. |
| `Translate_X` | number | `0` |  | Moves the painted block sideways without changing the layout. |
| `Translate_Y` | number | `0` |  | Moves the painted block up or down without changing the layout. |
| `Scale` | number | `1` |  | Scales the painted block around its center; 1 is its own size. |
| `Rotation` | number | `0` |  | Rotates the painted block, in degrees. |
| `Clip_Children` | true or false | `false` |  | Clips the children to the block; the block's own paint is not clipped. |
| `Role` | `BUTTON` `CHECKBOX` `RADIO` `SWITCH` `SLIDER` `PROGRESSBAR` `LINK` `TEXTBOX` `TAB` `TABLIST` `TABPANEL` `MENU` `MENUITEM` `DIALOG` `ALERT` `LIST` `LISTITEM` `LISTBOX` `OPTION` `TREE` `TREEITEM` `HEADING` `IMG` `GROUP` `NONE` `SEPARATOR` | none |  | What assistive technology announces the block as. |
| `Description` | text | none |  | A longer description for assistive technology; the text of a Tooltip (the text form, or the one Text of an inline Tooltip { }) is also the description, because the open tip is hidden from assistive technology. |
| `Live` | `POLITE` `ASSERTIVE` | none |  | Announces changes of the block: POLITE waits for a pause, ASSERTIVE interrupts. |
| `Focusable` | true or false | `false` |  | Whether the block takes keyboard focus. A block that takes input is focusable unless it says false: a Button, a Toggle, a Checkbox, a Slider, a List, a Menu and a TextField (a List and a Menu are one stop each); a disabled block takes none, nor does one that is not visible or sits in a closed Expander. Keyboard focus shows as a ring made of a shadow, so only a block that takes Shadows (a Box, FlexBox, Rectangle, ScrollBox or TextField) shows one: put Focusable on one of those, not on a Text, an SVG or a shape. |
| `Tab_Index` | whole number | none |  | Only 0 is accepted, and it changes nothing: the order Tab (and Shift+Tab) follows is the order of the file. A number above 0 is an error; tesserae-shell migrate rewrites a file that has one (a surface's goes into Focus_Order on the Shell). |
| `Reorder_Row` | true or false | `false` |  | Marks the block as a row of a Reorderable list (needed with Reorder_Items: MARKED). |
| `Reorder_Exempt` | true or false | `false` |  | A press on this row starts no drag (it has its own use of the press); Alt and an arrow still move it. |
| `Reorder_Handle` | true or false | `false` |  | Once any part of a row has it, only a press on such a part starts the row's drag. |
| `Value` | text or number | none |  | The accessible value of a control, a number or a string; set by a module, not written in a shell file. |
| `Value_Min` | number | none |  | The least value of a control, for assistive technology; set by a module. |
| `Value_Max` | number | none |  | The greatest value of a control, for assistive technology; set by a module. |
| `Value_Step` | number | none |  | The step of a control's value, for assistive technology; set by a module. |
| `Value_Text` | text | none |  | The value of a control in words for assistive technology ('45 percent', '1:23 of 3:45'); set by a module. |
| `Checked` | true or false | none |  | Whether the block is checked, for a toggle or a checkbox; set by a module. |
| `Selected` | true or false | none |  | Whether the block is the selected entry of a list; set by a module. |
| `Expanded` | true or false | none |  | Whether the block's submenu or section is open; set by a module. |
| `Toggles` | true or false | `false` |  | Makes a click flip Checked and raise On_Changed: the block acts as a toggle or a checkbox. |
| `Selection_Mode` | `NONE` `SINGLE` `MULTIPLE` | `NONE` |  | SINGLE makes the block's children the entries of a list of which one is chosen; MULTIPLE lets any set be chosen (the engine's container selection, tre 0.6.13); NONE is a plain block. |
| `Chosen` | text | none |  | The Key of the chosen entry of a list; the Keys of the chosen entries, joined by a comma, of a MULTIPLE one. |
| `Active_Descendant` | text | none |  | The node id of the list whose chosen entry a screen reader reads as the current item of this text field (the keyboard stays in the field). A module writes the List's Name on the TextInput call; the shell turns it into the id. |
| `Slides` | `NONE` `HORIZONTAL` `VERTICAL` | `NONE` |  | Makes the block a slider along its axis: HORIZONTAL or VERTICAL; NONE is a plain block. |
| `Reveals` | `NONE` `OPEN` `CLOSED` | `NONE` |  | Makes the block an expander: OPEN or CLOSED is the state the module wants; the block raises On_Changed (event.value true or false) when its size has finished easing there. NONE is a plain block. |
| `Menu_Item` | true or false | `false` |  | Makes the block take the pointer as a menu item. |
| `Opens` | text | none |  | The Name of the Popup this menu item opens as its submenu; empty opens nothing. |
| `Diameter` | whole number | none | yes | The width and the height of the shape, in whole pixels above 0. |
| `Transition` | list of text | none |  | The keys whose change animates, a key name or a list of them. |
| `Duration` | milliseconds | `200` |  | How long a change of a Transition key takes, in milliseconds. |
| `Easing` | `STANDARD` `EMPHASIZED` `LINEAR` | `STANDARD` |  | The curve of the animation: STANDARD, EMPHASIZED or LINEAR. |
| `Border_Width` | number | `2` |  | The width of the border line; 0 draws none. |
| `Border_Color` | color | `"#00000000"` |  | The color of the border line, a color or a theme token. |

A `Style { }` block of a Ring takes:

| Style key | Value | Default | What it does |
|---|---|---|---|
| `Transition` | list of text | none | The keys whose change animates, a key name or a list of them. |
| `Duration` | milliseconds | `200` | How long a change of a Transition key takes, in milliseconds. |
| `Easing` | `STANDARD` `EMPHASIZED` `LINEAR` | `STANDARD` | The curve of the animation: STANDARD, EMPHASIZED or LINEAR. |
| `Border_Width` | number | `2` | The width of the border line; 0 draws none. |
| `Border_Color` | color | `"#00000000"` | The color of the border line, a color or a theme token. |
| `Margin` | sides | `0` | Transparent space around the block: one number or four (left, top, right, bottom). |
| `Opacity` | number | `1` | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |

Events it raises: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`.

### Path

A vector path in SVG path syntax.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Name` | name | none |  | The unique name of this block in the shell: letters, digits and _, starting with a letter. Actions and Attach_To refer to it. |
| `Part` | name | none |  | In a module's layout: names a part of the module that a stylesheet addresses as Module::part; unique in the module. |
| `Class` | list of name | none |  | One style class name, or a list of them; the rules of those classes apply to the block. |
| `Tooltip` | tooltip | none |  | What opens when the pointer rests on the block: the Name of a Popup, a short text or an inline Tooltip block. |
| `Density` | `DEFAULT` `COMPACT` `DENSE` | none |  | The density level of the sizes this block (a surface, or any block in it) and everything under it read: DEFAULT, COMPACT or DENSE (Spacing and Density). Left out, the nearest ancestor's applies, then the surface's, then the app density (Appearance.Density). A number written on a block wins over any level. A Popup takes its own Density, else its opener's, else the app density. |
| `Key` | text | none |  | The name of an entry of a list in a module's layout; an entry of a For has its repeater's key unless it writes one. A For may name several variables (For i, item In &lt;\| enumerate(items) \|>): each item is unpacked over them. |
| `Visible` | true or false | `true` |  | False hides the block from everyone, assistive technology included, and it takes no space. |
| `Enabled` | true or false | `true` |  | False disables the block: it ignores input, takes the disabled style state and is announced as disabled. |
| `Width` | length | `AUTO` |  | The width: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free space). |
| `Height` | length | `AUTO` |  | The height: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free space). |
| `Min_Width` | length | none |  | The least width the block may resolve to, in pixels or a percentage. |
| `Min_Height` | length | none |  | The least height the block may resolve to, in pixels or a percentage. |
| `Max_Width` | length | none |  | The greatest width the block may resolve to, in pixels or a percentage. |
| `Max_Height` | length | none |  | The greatest height the block may resolve to, in pixels or a percentage. |
| `Aspect_Ratio` | number | none |  | The width over the height, above 0; the other side follows from it. |
| `Margin` | sides | `0` |  | Transparent space around the block: one number or four (left, top, right, bottom). |
| `Flex_Grow` | number | `0` |  | How much of the free space along the parent's flex axis the block takes, relative to its siblings. |
| `Flex_Shrink` | number | `1` |  | How much the block gives up, relative to its siblings, when the parent is too small. |
| `Align_Self` | `START` `CENTER` `END` `STRETCH` | none |  | Where this block sits across its parent's flex axis, replacing the parent's Align_Items. |
| `Z_Index` | whole number | `0` |  | The paint order among siblings; a higher number paints later, on top. |
| `Label` | text | none |  | The name assistive technology reads aloud; a text node's words are not exposed alone, so the block carries the label. |
| `Tooltip_When_Disabled` | true or false | none |  | Lets a disabled block open its tooltip; without it a disabled block opens none. |
| `Tooltip_When_Cut` | true or false | none |  | Opens the block's tooltip only while a Text inside it is cut short (it does not fit its width); put it, with the Tooltip, on the block around the Text, since a Text raises no pointer events. |
| `A11y_Hidden` | true or false | `true` |  | Hides the block from assistive technology while it stays visible. |
| `Opacity` | number | `1` |  | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |
| `Position` | `RELATIVE` `ABSOLUTE` | `RELATIVE` |  | RELATIVE lays the block out in its parent; ABSOLUTE takes it out of the layout and places it by Left, Top, Right and Bottom. |
| `Left` | length | `AUTO` |  | The inset of an absolute block from its parent's left side. |
| `Top` | length | `AUTO` |  | The inset of an absolute block from its parent's top side. |
| `Right` | length | `AUTO` |  | The inset of an absolute block from its parent's right side. |
| `Bottom` | length | `AUTO` |  | The inset of an absolute block from its parent's bottom side. |
| `Translate_X` | number | `0` |  | Moves the painted block sideways without changing the layout. |
| `Translate_Y` | number | `0` |  | Moves the painted block up or down without changing the layout. |
| `Scale` | number | `1` |  | Scales the painted block around its center; 1 is its own size. |
| `Rotation` | number | `0` |  | Rotates the painted block, in degrees. |
| `Clip_Children` | true or false | `false` |  | Clips the children to the block; the block's own paint is not clipped. |
| `Role` | `BUTTON` `CHECKBOX` `RADIO` `SWITCH` `SLIDER` `PROGRESSBAR` `LINK` `TEXTBOX` `TAB` `TABLIST` `TABPANEL` `MENU` `MENUITEM` `DIALOG` `ALERT` `LIST` `LISTITEM` `LISTBOX` `OPTION` `TREE` `TREEITEM` `HEADING` `IMG` `GROUP` `NONE` `SEPARATOR` | none |  | What assistive technology announces the block as. |
| `Description` | text | none |  | A longer description for assistive technology; the text of a Tooltip (the text form, or the one Text of an inline Tooltip { }) is also the description, because the open tip is hidden from assistive technology. |
| `Live` | `POLITE` `ASSERTIVE` | none |  | Announces changes of the block: POLITE waits for a pause, ASSERTIVE interrupts. |
| `Focusable` | true or false | `false` |  | Whether the block takes keyboard focus. A block that takes input is focusable unless it says false: a Button, a Toggle, a Checkbox, a Slider, a List, a Menu and a TextField (a List and a Menu are one stop each); a disabled block takes none, nor does one that is not visible or sits in a closed Expander. Keyboard focus shows as a ring made of a shadow, so only a block that takes Shadows (a Box, FlexBox, Rectangle, ScrollBox or TextField) shows one: put Focusable on one of those, not on a Text, an SVG or a shape. |
| `Tab_Index` | whole number | none |  | Only 0 is accepted, and it changes nothing: the order Tab (and Shift+Tab) follows is the order of the file. A number above 0 is an error; tesserae-shell migrate rewrites a file that has one (a surface's goes into Focus_Order on the Shell). |
| `Reorder_Row` | true or false | `false` |  | Marks the block as a row of a Reorderable list (needed with Reorder_Items: MARKED). |
| `Reorder_Exempt` | true or false | `false` |  | A press on this row starts no drag (it has its own use of the press); Alt and an arrow still move it. |
| `Reorder_Handle` | true or false | `false` |  | Once any part of a row has it, only a press on such a part starts the row's drag. |
| `Value` | text or number | none |  | The accessible value of a control, a number or a string; set by a module, not written in a shell file. |
| `Value_Min` | number | none |  | The least value of a control, for assistive technology; set by a module. |
| `Value_Max` | number | none |  | The greatest value of a control, for assistive technology; set by a module. |
| `Value_Step` | number | none |  | The step of a control's value, for assistive technology; set by a module. |
| `Value_Text` | text | none |  | The value of a control in words for assistive technology ('45 percent', '1:23 of 3:45'); set by a module. |
| `Checked` | true or false | none |  | Whether the block is checked, for a toggle or a checkbox; set by a module. |
| `Selected` | true or false | none |  | Whether the block is the selected entry of a list; set by a module. |
| `Expanded` | true or false | none |  | Whether the block's submenu or section is open; set by a module. |
| `Toggles` | true or false | `false` |  | Makes a click flip Checked and raise On_Changed: the block acts as a toggle or a checkbox. |
| `Selection_Mode` | `NONE` `SINGLE` `MULTIPLE` | `NONE` |  | SINGLE makes the block's children the entries of a list of which one is chosen; MULTIPLE lets any set be chosen (the engine's container selection, tre 0.6.13); NONE is a plain block. |
| `Chosen` | text | none |  | The Key of the chosen entry of a list; the Keys of the chosen entries, joined by a comma, of a MULTIPLE one. |
| `Active_Descendant` | text | none |  | The node id of the list whose chosen entry a screen reader reads as the current item of this text field (the keyboard stays in the field). A module writes the List's Name on the TextInput call; the shell turns it into the id. |
| `Slides` | `NONE` `HORIZONTAL` `VERTICAL` | `NONE` |  | Makes the block a slider along its axis: HORIZONTAL or VERTICAL; NONE is a plain block. |
| `Reveals` | `NONE` `OPEN` `CLOSED` | `NONE` |  | Makes the block an expander: OPEN or CLOSED is the state the module wants; the block raises On_Changed (event.value true or false) when its size has finished easing there. NONE is a plain block. |
| `Menu_Item` | true or false | `false` |  | Makes the block take the pointer as a menu item. |
| `Opens` | text | none |  | The Name of the Popup this menu item opens as its submenu; empty opens nothing. |
| `Transition` | list of text | none |  | The keys whose change animates, a key name or a list of them. |
| `Duration` | milliseconds | `200` |  | How long a change of a Transition key takes, in milliseconds. |
| `Easing` | `STANDARD` `EMPHASIZED` `LINEAR` | `STANDARD` |  | The curve of the animation: STANDARD, EMPHASIZED or LINEAR. |
| `Fill` | color | `"#00000000"` |  | The fill of the shape, a color or a theme token. |
| `Border_Width` | number | `0` |  | The width of the border line; 0 draws none. |
| `Border_Color` | color | `"#00000000"` |  | The color of the border line, a color or a theme token. |
| `Data` | text | none | yes | The path in SVG path syntax. |
| `View_Box` | list of number | none |  | The part of the path's coordinates that is drawn: [min_x, min_y, width, height]. |
| `Trim_Start` | number | `0` |  | Where along the path the line starts, from 0.0 to 1.0. |
| `Trim_End` | number | `1` |  | Where along the path the line ends, from 0.0 to 1.0. |
| `Hit_Shape` | `PAINTED` `BOX` | `PAINTED` |  | Where the pointer hits the path: PAINTED only on its paint, BOX anywhere in its box. |

A `Style { }` block of a Path takes:

| Style key | Value | Default | What it does |
|---|---|---|---|
| `Transition` | list of text | none | The keys whose change animates, a key name or a list of them. |
| `Duration` | milliseconds | `200` | How long a change of a Transition key takes, in milliseconds. |
| `Easing` | `STANDARD` `EMPHASIZED` `LINEAR` | `STANDARD` | The curve of the animation: STANDARD, EMPHASIZED or LINEAR. |
| `Fill` | color | `"#00000000"` | The fill of the shape, a color or a theme token. |
| `Border_Width` | number | `0` | The width of the border line; 0 draws none. |
| `Border_Color` | color | `"#00000000"` | The color of the border line, a color or a theme token. |
| `Margin` | sides | `0` | Transparent space around the block: one number or four (left, top, right, bottom). |
| `Opacity` | number | `1` | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |

Events it raises: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`.

### Marquee

A line of text that scrolls when it is wider than its box.

```tdl
Marquee { Text: "A long title", Width: 120, Speed: 30 }
```

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Name` | name | none |  | The unique name of this block in the shell: letters, digits and _, starting with a letter. Actions and Attach_To refer to it. |
| `Part` | name | none |  | In a module's layout: names a part of the module that a stylesheet addresses as Module::part; unique in the module. |
| `Class` | list of name | none |  | One style class name, or a list of them; the rules of those classes apply to the block. |
| `Tooltip` | tooltip | none |  | What opens when the pointer rests on the block: the Name of a Popup, a short text or an inline Tooltip block. |
| `Density` | `DEFAULT` `COMPACT` `DENSE` | none |  | The density level of the sizes this block (a surface, or any block in it) and everything under it read: DEFAULT, COMPACT or DENSE (Spacing and Density). Left out, the nearest ancestor's applies, then the surface's, then the app density (Appearance.Density). A number written on a block wins over any level. A Popup takes its own Density, else its opener's, else the app density. |
| `Key` | text | none |  | The name of an entry of a list in a module's layout; an entry of a For has its repeater's key unless it writes one. A For may name several variables (For i, item In &lt;\| enumerate(items) \|>): each item is unpacked over them. |
| `Visible` | true or false | `true` |  | False hides the block from everyone, assistive technology included, and it takes no space. |
| `Enabled` | true or false | `true` |  | False disables the block: it ignores input, takes the disabled style state and is announced as disabled. |
| `Width` | length | `AUTO` |  | The width: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free space). |
| `Height` | length | `AUTO` |  | The height: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free space). |
| `Min_Width` | length | `0` |  | The least width the block may resolve to, in pixels or a percentage. |
| `Min_Height` | length | none |  | The least height the block may resolve to, in pixels or a percentage. |
| `Max_Width` | length | none |  | The greatest width the block may resolve to, in pixels or a percentage. |
| `Max_Height` | length | none |  | The greatest height the block may resolve to, in pixels or a percentage. |
| `Aspect_Ratio` | number | none |  | The width over the height, above 0; the other side follows from it. |
| `Margin` | sides | `0` |  | Transparent space around the block: one number or four (left, top, right, bottom). |
| `Flex_Grow` | number | `0` |  | How much of the free space along the parent's flex axis the block takes, relative to its siblings. |
| `Flex_Shrink` | number | `1` |  | How much the block gives up, relative to its siblings, when the parent is too small. |
| `Align_Self` | `START` `CENTER` `END` `STRETCH` | none |  | Where this block sits across its parent's flex axis, replacing the parent's Align_Items. |
| `Z_Index` | whole number | `0` |  | The paint order among siblings; a higher number paints later, on top. |
| `Label` | text | none |  | The name assistive technology reads aloud; a text node's words are not exposed alone, so the block carries the label. |
| `Tooltip_When_Disabled` | true or false | none |  | Lets a disabled block open its tooltip; without it a disabled block opens none. |
| `Tooltip_When_Cut` | true or false | none |  | Opens the block's tooltip only while a Text inside it is cut short (it does not fit its width); put it, with the Tooltip, on the block around the Text, since a Text raises no pointer events. |
| `A11y_Hidden` | true or false | `false` |  | Hides the block from assistive technology while it stays visible. |
| `Opacity` | number | `1` |  | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |
| `Position` | `RELATIVE` `ABSOLUTE` | `RELATIVE` |  | RELATIVE lays the block out in its parent; ABSOLUTE takes it out of the layout and places it by Left, Top, Right and Bottom. |
| `Left` | length | `AUTO` |  | The inset of an absolute block from its parent's left side. |
| `Top` | length | `AUTO` |  | The inset of an absolute block from its parent's top side. |
| `Right` | length | `AUTO` |  | The inset of an absolute block from its parent's right side. |
| `Bottom` | length | `AUTO` |  | The inset of an absolute block from its parent's bottom side. |
| `Translate_X` | number | `0` |  | Moves the painted block sideways without changing the layout. |
| `Translate_Y` | number | `0` |  | Moves the painted block up or down without changing the layout. |
| `Scale` | number | `1` |  | Scales the painted block around its center; 1 is its own size. |
| `Rotation` | number | `0` |  | Rotates the painted block, in degrees. |
| `Clip_Children` | true or false | `true` |  | Clips the children to the block; the block's own paint is not clipped. |
| `Role` | `BUTTON` `CHECKBOX` `RADIO` `SWITCH` `SLIDER` `PROGRESSBAR` `LINK` `TEXTBOX` `TAB` `TABLIST` `TABPANEL` `MENU` `MENUITEM` `DIALOG` `ALERT` `LIST` `LISTITEM` `LISTBOX` `OPTION` `TREE` `TREEITEM` `HEADING` `IMG` `GROUP` `NONE` `SEPARATOR` | none |  | What assistive technology announces the block as. |
| `Description` | text | none |  | A longer description for assistive technology; the text of a Tooltip (the text form, or the one Text of an inline Tooltip { }) is also the description, because the open tip is hidden from assistive technology. |
| `Live` | `POLITE` `ASSERTIVE` | none |  | Announces changes of the block: POLITE waits for a pause, ASSERTIVE interrupts. |
| `Focusable` | true or false | `false` |  | Whether the block takes keyboard focus. A block that takes input is focusable unless it says false: a Button, a Toggle, a Checkbox, a Slider, a List, a Menu and a TextField (a List and a Menu are one stop each); a disabled block takes none, nor does one that is not visible or sits in a closed Expander. Keyboard focus shows as a ring made of a shadow, so only a block that takes Shadows (a Box, FlexBox, Rectangle, ScrollBox or TextField) shows one: put Focusable on one of those, not on a Text, an SVG or a shape. |
| `Tab_Index` | whole number | none |  | Only 0 is accepted, and it changes nothing: the order Tab (and Shift+Tab) follows is the order of the file. A number above 0 is an error; tesserae-shell migrate rewrites a file that has one (a surface's goes into Focus_Order on the Shell). |
| `Reorder_Row` | true or false | `false` |  | Marks the block as a row of a Reorderable list (needed with Reorder_Items: MARKED). |
| `Reorder_Exempt` | true or false | `false` |  | A press on this row starts no drag (it has its own use of the press); Alt and an arrow still move it. |
| `Reorder_Handle` | true or false | `false` |  | Once any part of a row has it, only a press on such a part starts the row's drag. |
| `Value` | text or number | none |  | The accessible value of a control, a number or a string; set by a module, not written in a shell file. |
| `Value_Min` | number | none |  | The least value of a control, for assistive technology; set by a module. |
| `Value_Max` | number | none |  | The greatest value of a control, for assistive technology; set by a module. |
| `Value_Step` | number | none |  | The step of a control's value, for assistive technology; set by a module. |
| `Value_Text` | text | none |  | The value of a control in words for assistive technology ('45 percent', '1:23 of 3:45'); set by a module. |
| `Checked` | true or false | none |  | Whether the block is checked, for a toggle or a checkbox; set by a module. |
| `Selected` | true or false | none |  | Whether the block is the selected entry of a list; set by a module. |
| `Expanded` | true or false | none |  | Whether the block's submenu or section is open; set by a module. |
| `Toggles` | true or false | `false` |  | Makes a click flip Checked and raise On_Changed: the block acts as a toggle or a checkbox. |
| `Selection_Mode` | `NONE` `SINGLE` `MULTIPLE` | `NONE` |  | SINGLE makes the block's children the entries of a list of which one is chosen; MULTIPLE lets any set be chosen (the engine's container selection, tre 0.6.13); NONE is a plain block. |
| `Chosen` | text | none |  | The Key of the chosen entry of a list; the Keys of the chosen entries, joined by a comma, of a MULTIPLE one. |
| `Active_Descendant` | text | none |  | The node id of the list whose chosen entry a screen reader reads as the current item of this text field (the keyboard stays in the field). A module writes the List's Name on the TextInput call; the shell turns it into the id. |
| `Slides` | `NONE` `HORIZONTAL` `VERTICAL` | `NONE` |  | Makes the block a slider along its axis: HORIZONTAL or VERTICAL; NONE is a plain block. |
| `Reveals` | `NONE` `OPEN` `CLOSED` | `NONE` |  | Makes the block an expander: OPEN or CLOSED is the state the module wants; the block raises On_Changed (event.value true or false) when its size has finished easing there. NONE is a plain block. |
| `Menu_Item` | true or false | `false` |  | Makes the block take the pointer as a menu item. |
| `Opens` | text | none |  | The Name of the Popup this menu item opens as its submenu; empty opens nothing. |
| `Text` | text | `""` |  | The words; they scroll when wider than the box. |
| `Speed` | number | `30` |  | How fast the text scrolls, in pixels a second, above 0. |
| `Pause` | milliseconds | `1500` |  | How long the text waits at each end, in milliseconds. |
| `Direction` | `LEFT` `RIGHT` | `LEFT` |  | The way the text moves: LEFT shows its start first, RIGHT its end first. |
| `Loop` | `RESTART` `BOUNCE` | `RESTART` |  | RESTART jumps back to the start; BOUNCE scrolls back. |
| `Animated` | true or false | `true` |  | False keeps a text that does not fit still, cut with an ellipsis. |
| `Tooltip_Auto` | true or false | `true` |  | False turns off the tooltip a Marquee opens by itself with the whole text when it is cut: write it when the Marquee is inside a control that has its own tooltip (one tooltip per control). |

A `Style { }` block of a Marquee takes:

| Style key | Value | Default | What it does |
|---|---|---|---|
| `Foreground` | color | `"#1d1b20"` | The color of the text or of the icon, a color or a theme token. |
| `Font_Family` | font | `"Roboto"` | A font family name, or a list of them in the order of fallback. |
| `Font_Size` | number | `16` | The size of the type, above 0. |
| `Font_Weight` | whole number | `400` | The weight of the type as a whole number, 400 regular, 700 bold. |
| `Line_Height` | number | none | The height of one line in pixels, above 0 (tre takes a multiple of the font size; the binder divides). |
| `Margin` | sides | `0` | Transparent space around the block: one number or four (left, top, right, bottom). |
| `Opacity` | number | `1` | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |
| `Transition` | list of text | none | The keys whose change animates, a key name or a list of them. |
| `Duration` | milliseconds | `200` | How long a change of a Transition key takes, in milliseconds. |
| `Easing` | `STANDARD` `EMPHASIZED` `LINEAR` | `STANDARD` | The curve of the animation: STANDARD, EMPHASIZED or LINEAR. |

Events it raises: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`.

### TextField

An editable text field, single line or multi-line.

| Key | Value | Default | Required | What it does |
|---|---|---|---|---|
| `Name` | name | none |  | The unique name of this block in the shell: letters, digits and _, starting with a letter. Actions and Attach_To refer to it. |
| `Part` | name | none |  | In a module's layout: names a part of the module that a stylesheet addresses as Module::part; unique in the module. |
| `Class` | list of name | none |  | One style class name, or a list of them; the rules of those classes apply to the block. |
| `Tooltip` | tooltip | none |  | What opens when the pointer rests on the block: the Name of a Popup, a short text or an inline Tooltip block. |
| `Density` | `DEFAULT` `COMPACT` `DENSE` | none |  | The density level of the sizes this block (a surface, or any block in it) and everything under it read: DEFAULT, COMPACT or DENSE (Spacing and Density). Left out, the nearest ancestor's applies, then the surface's, then the app density (Appearance.Density). A number written on a block wins over any level. A Popup takes its own Density, else its opener's, else the app density. |
| `Key` | text | none |  | The name of an entry of a list in a module's layout; an entry of a For has its repeater's key unless it writes one. A For may name several variables (For i, item In &lt;\| enumerate(items) \|>): each item is unpacked over them. |
| `Visible` | true or false | `true` |  | False hides the block from everyone, assistive technology included, and it takes no space. |
| `Enabled` | true or false | `true` |  | False disables the block: it ignores input, takes the disabled style state and is announced as disabled. |
| `Width` | length | `200` |  | The width: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free space). |
| `Height` | length | `AUTO` |  | The height: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free space). |
| `Min_Width` | length | none |  | The least width the block may resolve to, in pixels or a percentage. |
| `Min_Height` | length | none |  | The least height the block may resolve to, in pixels or a percentage. |
| `Max_Width` | length | none |  | The greatest width the block may resolve to, in pixels or a percentage. |
| `Max_Height` | length | none |  | The greatest height the block may resolve to, in pixels or a percentage. |
| `Aspect_Ratio` | number | none |  | The width over the height, above 0; the other side follows from it. |
| `Margin` | sides | `0` |  | Transparent space around the block: one number or four (left, top, right, bottom). |
| `Flex_Grow` | number | `0` |  | How much of the free space along the parent's flex axis the block takes, relative to its siblings. |
| `Flex_Shrink` | number | `1` |  | How much the block gives up, relative to its siblings, when the parent is too small. |
| `Align_Self` | `START` `CENTER` `END` `STRETCH` | none |  | Where this block sits across its parent's flex axis, replacing the parent's Align_Items. |
| `Z_Index` | whole number | `0` |  | The paint order among siblings; a higher number paints later, on top. |
| `Label` | text | none |  | The name assistive technology reads aloud for the field. |
| `Tooltip_When_Disabled` | true or false | none |  | Lets a disabled block open its tooltip; without it a disabled block opens none. |
| `Tooltip_When_Cut` | true or false | none |  | Opens the block's tooltip only while a Text inside it is cut short (it does not fit its width); put it, with the Tooltip, on the block around the Text, since a Text raises no pointer events. |
| `A11y_Hidden` | true or false | `false` |  | Hides the block from assistive technology while it stays visible. |
| `Opacity` | number | `1` |  | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |
| `Position` | `RELATIVE` `ABSOLUTE` | `RELATIVE` |  | RELATIVE lays the block out in its parent; ABSOLUTE takes it out of the layout and places it by Left, Top, Right and Bottom. |
| `Left` | length | `AUTO` |  | The inset of an absolute block from its parent's left side. |
| `Top` | length | `AUTO` |  | The inset of an absolute block from its parent's top side. |
| `Right` | length | `AUTO` |  | The inset of an absolute block from its parent's right side. |
| `Bottom` | length | `AUTO` |  | The inset of an absolute block from its parent's bottom side. |
| `Translate_X` | number | `0` |  | Moves the painted block sideways without changing the layout. |
| `Translate_Y` | number | `0` |  | Moves the painted block up or down without changing the layout. |
| `Scale` | number | `1` |  | Scales the painted block around its center; 1 is its own size. |
| `Rotation` | number | `0` |  | Rotates the painted block, in degrees. |
| `Clip_Children` | true or false | `false` |  | Clips the children to the block; the block's own paint is not clipped. |
| `Role` | `BUTTON` `CHECKBOX` `RADIO` `SWITCH` `SLIDER` `PROGRESSBAR` `LINK` `TEXTBOX` `TAB` `TABLIST` `TABPANEL` `MENU` `MENUITEM` `DIALOG` `ALERT` `LIST` `LISTITEM` `LISTBOX` `OPTION` `TREE` `TREEITEM` `HEADING` `IMG` `GROUP` `NONE` `SEPARATOR` | none |  | What assistive technology announces the block as. |
| `Description` | text | none |  | A longer description for assistive technology; the text of a Tooltip (the text form, or the one Text of an inline Tooltip { }) is also the description, because the open tip is hidden from assistive technology. |
| `Live` | `POLITE` `ASSERTIVE` | none |  | Announces changes of the block: POLITE waits for a pause, ASSERTIVE interrupts. |
| `Focusable` | true or false | `true` |  | Whether the block takes keyboard focus. A block that takes input is focusable unless it says false: a Button, a Toggle, a Checkbox, a Slider, a List, a Menu and a TextField (a List and a Menu are one stop each); a disabled block takes none, nor does one that is not visible or sits in a closed Expander. Keyboard focus shows as a ring made of a shadow, so only a block that takes Shadows (a Box, FlexBox, Rectangle, ScrollBox or TextField) shows one: put Focusable on one of those, not on a Text, an SVG or a shape. |
| `Tab_Index` | whole number | none |  | Only 0 is accepted, and it changes nothing: the order Tab (and Shift+Tab) follows is the order of the file. A number above 0 is an error; tesserae-shell migrate rewrites a file that has one (a surface's goes into Focus_Order on the Shell). |
| `Reorder_Row` | true or false | `false` |  | Marks the block as a row of a Reorderable list (needed with Reorder_Items: MARKED). |
| `Reorder_Exempt` | true or false | `false` |  | A press on this row starts no drag (it has its own use of the press); Alt and an arrow still move it. |
| `Reorder_Handle` | true or false | `false` |  | Once any part of a row has it, only a press on such a part starts the row's drag. |
| `Value` | text or number | none |  | The accessible value of a control, a number or a string; set by a module, not written in a shell file. |
| `Value_Min` | number | none |  | The least value of a control, for assistive technology; set by a module. |
| `Value_Max` | number | none |  | The greatest value of a control, for assistive technology; set by a module. |
| `Value_Step` | number | none |  | The step of a control's value, for assistive technology; set by a module. |
| `Value_Text` | text | none |  | The value of a control in words for assistive technology ('45 percent', '1:23 of 3:45'); set by a module. |
| `Checked` | true or false | none |  | Whether the block is checked, for a toggle or a checkbox; set by a module. |
| `Selected` | true or false | none |  | Whether the block is the selected entry of a list; set by a module. |
| `Expanded` | true or false | none |  | Whether the block's submenu or section is open; set by a module. |
| `Toggles` | true or false | `false` |  | Makes a click flip Checked and raise On_Changed: the block acts as a toggle or a checkbox. |
| `Selection_Mode` | `NONE` `SINGLE` `MULTIPLE` | `NONE` |  | SINGLE makes the block's children the entries of a list of which one is chosen; MULTIPLE lets any set be chosen (the engine's container selection, tre 0.6.13); NONE is a plain block. |
| `Chosen` | text | none |  | The Key of the chosen entry of a list; the Keys of the chosen entries, joined by a comma, of a MULTIPLE one. |
| `Active_Descendant` | text | none |  | The node id of the list whose chosen entry a screen reader reads as the current item of this text field (the keyboard stays in the field). A module writes the List's Name on the TextInput call; the shell turns it into the id. |
| `Slides` | `NONE` `HORIZONTAL` `VERTICAL` | `NONE` |  | Makes the block a slider along its axis: HORIZONTAL or VERTICAL; NONE is a plain block. |
| `Reveals` | `NONE` `OPEN` `CLOSED` | `NONE` |  | Makes the block an expander: OPEN or CLOSED is the state the module wants; the block raises On_Changed (event.value true or false) when its size has finished easing there. NONE is a plain block. |
| `Menu_Item` | true or false | `false` |  | Makes the block take the pointer as a menu item. |
| `Opens` | text | none |  | The Name of the Popup this menu item opens as its submenu; empty opens nothing. |
| `Padding` | sides | `$density.field_padding` |  | Space between the content and the four sides: one number or four (left, top, right, bottom). |
| `Text` | text | `""` |  | The value of the field; edits come out through On_Changed. |
| `Placeholder` | text | `""` |  | The text shown while the field is empty. |
| `Multiline` | true or false | `false` |  | Makes the field several lines; Enter then inserts a new line. |
| `Selection` | list of whole number | `[0, 0]` |  | The selected text as [start, end], in byte offsets. |
| `Show_Whitespace` | true or false | `false` |  | Draws marks for spaces and tabs, for a code editor. |
| `Wrap` | `WORD` `NONE` | none |  | WORD or NONE for a multi-line field; has no effect on a single-line one. |
| `Lines` | whole number | `1` |  | How many lines high a multi-line field is, 1 or more. |
| `Read_Only` | true or false | `false` |  | The text can be selected and copied but not changed. |
| `Caret_Blink` | number | none |  | Milliseconds the text caret is on, then off; 0 keeps it steady. The theme's $motion.caret_blink (530, the Windows default) when not written; reduced motion makes it steady. |
| `Max_Length` | whole number | `0` |  | The most characters the field takes; 0 is no limit. |
| `Password` | true or false | `false` |  | Hides the characters as dots in a single-line field. |
| `Invalid` | true or false | `false` |  | Marks the field as holding a refused value: it takes the :invalid look (the error color outline, also while hovered or focused) and assistive technology reads it as invalid. |

A `Style { }` block of a TextField takes:

| Style key | Value | Default | What it does |
|---|---|---|---|
| `Transition` | list of text | none | The keys whose change animates, a key name or a list of them. |
| `Duration` | milliseconds | `200` | How long a change of a Transition key takes, in milliseconds. |
| `Easing` | `STANDARD` `EMPHASIZED` `LINEAR` | `STANDARD` | The curve of the animation: STANDARD, EMPHASIZED or LINEAR. |
| `Background` | color | `"#00000000"` | The fill behind the block's content, a color or a theme token. |
| `Border_Width` | number | `0` | The width of the border line; 0 draws none. |
| `Border_Color` | color | `"#00000000"` | The color of the border line, a color or a theme token. |
| `Corner_Radius` | radius | `0` | The radius of the corners: one number, or four from the top-left corner clockwise. |
| `Padding` | sides | `$density.field_padding` | Space between the content and the four sides: one number or four (left, top, right, bottom). |
| `Margin` | sides | `0` | Transparent space around the block: one number or four (left, top, right, bottom). |
| `Opacity` | number | `1` | How opaque the block and what it holds is painted, from 0 (invisible) to 1. |
| `Elevation` | percentage | `0%` | How high the block floats: a percentage of the theme's largest shadow (0% is no shadow) or a level, LEVEL_0 to LEVEL_5, whose two shadows the theme holds (a menu is LEVEL_2, a dialog LEVEL_3). |
| `Shadows` | shadows | none | A list of Shadow blocks, the first on top; it replaces Elevation when both are written. |
| `Hover_Layer` | color | none | The color of the layer drawn over the block while the pointer is on it, at the theme's $state.hover opacity (0.08); a color with its own alpha is drawn as written. Needs tre 0.6.11. |
| `Pressed_Layer` | color | none | The color of the layer drawn while the block is pressed, at $state.pressed (0.10). |
| `Focus_Layer` | color | none | The color of the layer drawn while the block has keyboard focus, at $state.focus (0.10); a click draws none. |
| `Outline_Width` | number | `0` | The width of a line drawn outside the block, off its edge by Outline_Offset (the keyboard focus ring uses it, in :focused). 0 draws none. |
| `Outline_Offset` | number | `0` | The gap between the block and its outline. |
| `Outline_Color` | color | none | The color of the outline. |
| `Hover_Layer_Ms` | number | none | How long the hover layer takes to fade in or out, in milliseconds (the theme's $state.hover_ms, 15 as ADR-0009 asks). Needs tre 0.6.13: tre 0.6.12 left one residual layer pixel on a real compositor at this time. |
| `Pressed_Layer_Ms` | number | none | The fade time of the pressed layer ($state.pressed_ms, 105). Needs tre 0.6.12. |
| `Focus_Layer_Ms` | number | none | The fade time of the focus layer ($state.focus_ms, 150). Needs tre 0.6.12. |
| `Foreground` | color | `"#1d1b20"` | The color of the text or of the icon, a color or a theme token. |
| `Font_Family` | font | `"Roboto"` | A font family name, or a list of them in the order of fallback. |
| `Font_Size` | number | `16` | The size of the type, above 0. |
| `Font_Weight` | whole number | `400` | The weight of the type as a whole number, 400 regular, 700 bold. |
| `Overflow` | `SCROLL` `ELLIPSIS` `CLIP` | none | What a single-line field does with text that does not fit: SCROLL, ELLIPSIS or CLIP. |
| `Placeholder_Foreground` | color | none | The color of the placeholder text. |

Events it raises: `On_Click`, `On_Secondary_Click`, `On_Middle_Click`, `On_Scroll`, `On_Changed`, `On_Submit`, `On_Text_Commit`, `On_Key_Down`.

<!-- END generated: tdl-blocks -->

## Choices

The words a key takes from a fixed list.

<!-- BEGIN generated: tdl-enums -->
| Choice | Values |
|---|---|
| `Align` | `START`, `CENTER`, `END`, `STRETCH` |
| `Justify` | `START`, `CENTER`, `END`, `SPACE_BETWEEN`, `SPACE_AROUND`, `SPACE_EVENLY` |
| `Role` | `BUTTON`, `CHECKBOX`, `RADIO`, `SWITCH`, `SLIDER`, `PROGRESSBAR`, `LINK`, `TEXTBOX`, `TAB`, `TABLIST`, `TABPANEL`, `MENU`, `MENUITEM`, `DIALOG`, `ALERT`, `LIST`, `LISTITEM`, `LISTBOX`, `OPTION`, `TREE`, `TREEITEM`, `HEADING`, `IMG`, `GROUP`, `NONE`, `SEPARATOR` |
| `Easing` | `STANDARD`, `EMPHASIZED`, `LINEAR` |
| `Edge` | `TOP`, `BOTTOM`, `LEFT`, `RIGHT` |
| `Layer` | `BOTTOM`, `TOP`, `OVERLAY` |
| `Keyboard` | `NONE`, `ON_DEMAND`, `EXCLUSIVE` |
| `Position` | `RELATIVE`, `ABSOLUTE` |
| `Orientation` | `VERTICAL`, `HORIZONTAL` |
| `Alignment` | `START`, `CENTER`, `END` |
| `Peek_Trigger` | `HOVER`, `CLICK`, `DRAG` |
| `Peek_Handle` | `AUTO`, `NONE`, `DOTS`, `BAR`, `CHEVRON` |
| `Log_Level` | `TRACE`, `DEBUG`, `INFO`, `SUCCESS`, `WARNING`, `ERROR`, `CRITICAL` |

<!-- END generated: tdl-enums -->

## Events

<!-- BEGIN generated: ref:events -->
| Event | Raised by | What it is |
|---|---|---|
| `On_Open` | Panel | A Panel is about to show. |
| `On_Close` | Panel | A Panel is about to hide. |
| `On_Visible` | Panel | A Panel has shown. |
| `On_Hidden` | Panel | A Panel has hidden. |
| `On_Focus` | nothing yet | The block took keyboard focus. Not raised yet. |
| `On_Unfocus` | nothing yet | The block lost keyboard focus. Not raised yet. |
| `On_Toggle` | Panel | A Panel was toggled. |
| `On_Click` | 12 block types | A click: the mouse, Space or Enter on a focused block, or assistive activation. A pointer event (this, On_Secondary_Click, On_Middle_Click, On_Scroll) gives a module's action event.rect: the block's (x, y, width, height) on the output, None inside a Popup. |
| `On_Secondary_Click` | 12 block types | A click with the secondary (right) button; event.button is "secondary". It does not run On_Click. |
| `On_Middle_Click` | 12 block types | A click with the middle button (a press and a release on the block); event.button is "middle". It does not run On_Click. |
| `On_Scroll` | 12 block types | One step of the mouse wheel over the block (the nearest block with the handler takes it); event.delta is +1 for a step down and -1 for a step up. |
| `On_Anim_Start` | Panel | A Panel's animation started. |
| `On_Anim_End` | Panel | A Panel's animation ended. |
| `On_Changed` | 5 block types | A control's value changed by the user: a toggle flipped (a click, or Space), an entry chosen (a click, or an arrow key), a slider moved (for each new value while the pointer moves, and for each key step). A TextField raises it for each change of its text. An Expander raises it when an opening or a closing has finished (event.value is whether it is open), whoever set the new state. |
| `On_Released` | Box, FlexBox, Rectangle, ScrollBox | A slider's press ended, once, with the final value; a key step (an arrow, Page Up or Down, Home or End) raises it at once after its On_Changed. |
| `On_Change` | nothing yet | Reserved: the old spelling of On_Changed. |
| `On_Submit` | TextField | Enter in a single-line TextField. |
| `On_Text_Commit` | TextField | Committed text in a TextField, such as an input-method composition. |
| `On_Key_Down` | Box, FlexBox, TextField | A key went down in a TextField (event.key, event.ctrl, event.shift, event.alt, event.meta, event.repeat), before the field acts on it; the field acts whatever the handler does, and event.stop() keeps the surface above from hearing the key (a Panel's Escape). A Box or FlexBox that has the keyboard raises it too, for the keys of a control (Delete on a task, Menu on a tray item); event.rect is the block's rectangle. |
| `On_Reorder` | Box, FlexBox, ScrollBox | The user moved a row of a Reorderable list: event.from_index and event.to_index (0 is the first row), event.count (the rows) and event.reason (pointer or keyboard). Nothing has moved: the module changes its own list, and the block is moved to match. A drag that is canceled raises nothing. |

<!-- END generated: ref:events -->

## Actions

<!-- BEGIN generated: ref:actions -->
| Action | Arguments | What it does |
|---|---|---|
| `Show` | `Target` (required), `Data` | Shows the Panel or strip named by Target; Data is given to a Popup as caller.data. |
| `Hide` | `Target` (required) | Hides the Panel or strip named by Target. |
| `Toggle` | `Target` (required), `Data` | Shows the Panel or strip named by Target if it is hidden, else hides it. |
| `Close` | none | Closes the Popup that holds the block. |
| `Call` | `Target` (required) | Runs a module's @action: Target is Module.action, the other keys are its arguments. |
| `Run` | `Command` (required), `Working_Directory` | Starts a program written in the file: Command is a list of words (the program first, then its arguments, run as they are with no shell and no expansion), Working_Directory an optional folder. It starts in its own scope like an application, with no output kept. A Popup with a button that runs it asks for a confirmation. |

<!-- END generated: ref:actions -->

## Theme tokens

<!-- BEGIN generated: ref:tokens -->
### Color

| Token | Value | Default | The built-in modes change it in | What it is |
|---|---|---|---|---|
| `$color.surface` | color | `"#12171D"` | light, high contrast | The ground of bars and panels. |
| `$color.surface_raised` | color | `"#1B222B"` | light, high contrast | A surface above the ground: popups, buttons, tooltips. |
| `$color.on_surface` | color | `"#E4EAF1"` | light, high contrast | Text and icons on a surface. |
| `$color.on_surface_muted` | color | `"#9FAEBF"` | light, high contrast | Secondary text and icons on a surface, and a disabled state. |
| `$color.primary` | color | `"#5B97C9"` | light, high contrast | The main color of controls: a filled slider, a checked toggle. |
| `$color.on_primary` | color | `"#08121C"` | light, high contrast | Text and icons on the primary color. |
| `$color.accent` | color | `"#4682B4"` | high contrast | The accent color; DESKTOP follows the desktop's accent. |
| `$color.error` | color | `"#F2958C"` | light, high contrast | An error or a critical state. |
| `$color.warning` | color | `"#E6BB6A"` | light, high contrast | A warning or a low state. |
| `$color.success` | color | `"#8CCB9A"` | light, high contrast | A success state. |
| `$color.outline` | color | `"#5F7188"` | light, high contrast | Borders, dividers and tracks. |
| `$color.inverse_surface` | color | `"#E4EAF1"` | light, high contrast | The fill of a plain tooltip: the opposite of the surface (light on a dark desktop, dark on a light one). |
| `$color.inverse_on_surface` | color | `"#12171D"` | light, high contrast | Text and icons on the inverse surface. |
| `$color.scrim` | color | `"#000000"` | never | The color laid over what a modal surface covers. |

### Type

| Token | Value | Default | The built-in modes change it in | What it is |
|---|---|---|---|---|
| `$type.caption.font_size` | number | `12` | never | The size of caption type. |
| `$type.caption.font_weight` | whole number | `400` | never | The weight of caption type. |
| `$type.caption.line_height` | number | `16` | never | The line height of caption type. |
| `$type.label.font_size` | number | `13` | never | The size of label type. |
| `$type.label.font_weight` | whole number | `500` | never | The weight of label type. |
| `$type.label.line_height` | number | `18` | never | The line height of label type. |
| `$type.body.font_size` | number | `14` | never | The size of body type. |
| `$type.body.font_weight` | whole number | `400` | never | The weight of body type. |
| `$type.body.line_height` | number | `20` | never | The line height of body type. |
| `$type.title.font_size` | number | `18` | never | The size of title type. |
| `$type.title.font_weight` | whole number | `500` | never | The weight of title type. |
| `$type.title.line_height` | number | `24` | never | The line height of title type. |
| `$type.display.font_size` | number | `28` | never | The size of display type. |
| `$type.display.font_weight` | whole number | `400` | never | The weight of display type. |
| `$type.display.line_height` | number | `36` | never | The line height of display type. |

### Shape

| Token | Value | Default | The built-in modes change it in | What it is |
|---|---|---|---|---|
| `$shape.none` | number | `0` | never | No rounding. |
| `$shape.small` | number | `4` | never | Slightly rounded corners. |
| `$shape.medium` | number | `8` | never | Rounded corners. |
| `$shape.medium_large` | number | `12` | never | Between medium and large rounding: a rich tooltip or a card (12). |
| `$shape.large` | number | `16` | never | Strongly rounded corners. |
| `$shape.extra_large` | number | `28` | never | Very strongly rounded corners: a dialog (28). |
| `$shape.full` | number | `999` | never | Fully rounded: a pill or a circle. |

### Space

| Token | Value | Default | The built-in modes change it in | What it is |
|---|---|---|---|---|
| `$space.step_1` | number | `2` | never | The smallest step of spacing. |
| `$space.step_2` | number | `4` | never | A small step of spacing. |
| `$space.step_3` | number | `8` | never | A step of spacing between small things. |
| `$space.step_4` | number | `12` | never | A step of spacing inside controls. |
| `$space.step_5` | number | `16` | never | A step of spacing between controls. |
| `$space.step_6` | number | `24` | never | A step of spacing between groups. |
| `$space.step_7` | number | `32` | never | A large step of spacing. |
| `$space.step_8` | number | `48` | never | The largest step of spacing. |
| `$space.focus_ring_width` | number | `3` | never | The width of the ring that shows keyboard focus (3). |
| `$space.focus_ring_offset` | number | `2` | never | The gap between a block and its focus ring (2). |

### Density

| Token | Value | Default | The built-in modes change it in | What it is |
|---|---|---|---|---|
| `$density.control_height` | number | `40` | compact, dense | The height of a button, a text field, a switch row and an icon button: 40, 32 or 28 at the default, compact and dense levels. |
| `$density.row_height` | number | `40` | compact, dense | The height of a one-line list or tree row: 40, 32 or 24. |
| `$density.menu_item_height` | number | `40` | compact, dense | The height of a menu item: 40, 32 or 28. |
| `$density.icon_size` | number | `24` | compact, dense | The painted size of an icon in an icon button, a menu item and an Icon with no Size: 24, 20 or 20. |
| `$density.item_size` | number | `32` | compact, dense | The size of a tray item, a task button and a workspace button (the pointer target of a Bar item): 32, 24 or 24 (24 is the least a pointer target may be). |
| `$density.item_icon_size` | number | `20` | compact, dense | The icon of a tray item and a task button: 20, 18 or 18. |
| `$density.row_padding_x` | number | `12` | compact, dense | The side padding of a list row, a tree row and a menu item: 12, 8 or 4. |
| `$density.icon_label_gap` | number | `8` | compact, dense | The gap between an icon and its label: 8, 8 or 4. |
| `$density.field_padding` | sides | `[12, 12, 12, 12]` | compact, dense | The padding of a text field (left, top, right, bottom): [12, 12, 12, 12], [8, 8, 8, 8] or [8, 6, 8, 6]. With the 16 px line of 14 px body text the field is 40, 32 or 28 high (the spec's 20 px line would take 10, 6 and 4). |
| `$density.tree_indent` | number | `20` | compact, dense | The indent of one tree level: 20, 16 or 12. |
| `$density.chevron_box` | number | `24` | compact, dense | The size of a tree's chevron box and a menu item's submenu arrow: 24, 20 or 16. |

### State

| Token | Value | Default | The built-in modes change it in | What it is |
|---|---|---|---|---|
| `$state.hover` | number | `0.08` | never | The opacity of the hover state layer (0.08): a Hover_Layer color is drawn at this alpha. |
| `$state.focus` | number | `0.10` | never | The opacity of the keyboard-focus state layer (0.10). |
| `$state.pressed` | number | `0.10` | never | The opacity of the pressed state layer (0.10). |
| `$state.dragged` | number | `0.16` | never | The opacity of the dragged state layer (0.16); no block takes it yet. |
| `$state.hover_ms` | number | `15` | never | The fade time of the hover layer, in milliseconds (15, ADR-0009). |
| `$state.pressed_ms` | number | `105` | never | The fade time of the pressed layer (105). |
| `$state.focus_ms` | number | `150` | never | The fade time of the focus layer (150). |

### Scrollbar

| Token | Value | Default | The built-in modes change it in | What it is |
|---|---|---|---|---|
| `$scrollbar.width` | number | `8` | never | The thickness of the scrollbar thumb: 8. |
| `$scrollbar.hit_width` | number | `12` | never | The pointer-sensitive thickness of the scrollbar: 12. |
| `$scrollbar.margin` | number | `2` | never | The space around the thumb: 2. |
| `$scrollbar.min_length` | number | `32` | never | The shortest thumb: 32. |
| `$scrollbar.gutter` | number | `12` | never | The space reserved for the scrollbar: 12. |
| `$scrollbar.radius` | number | `4` | never | The corner radius of the thumb: 4. |
| `$scrollbar.opacity` | number | `0.70` | never | The thumb's opacity at rest: 0.70. |
| `$scrollbar.opacity_hover` | number | `0.80` | never | The thumb's opacity under the pointer: 0.80. |
| `$scrollbar.opacity_drag` | number | `1.00` | never | The thumb's opacity while dragged: 1.00. |
| `$scrollbar.wheel_notch` | number | `40` | never | The distance of one wheel notch: 40. |
| `$scrollbar.key_line` | number | `40` | never | The distance of an arrow key in a scroll view: 40. |
| `$scrollbar.page_fraction` | number | `0.9` | never | The share of the viewport a Page key moves: 0.9. |

### Elevation

| Token | Value | Default | The built-in modes change it in | What it is |
|---|---|---|---|---|
| `$elevation.reach` | number | `64` | never | How far the largest shadow reaches, in pixels. |
| `$elevation.max` | shadows | `Max { Shadows { Shadow { Color: "#00000066", X: 0, Y: 16, Blur: 48, Spread: 0 } } }` | never | The shadow list at 100% elevation; a smaller Elevation scales it. |
| `$elevation.level_1` | shadows | `Level_1 { Shadows { Shadow { Color: "#0000004D", X: 0, Y: 1, Blur: 2, Spread: 0 }, Shadow { Color: "#00000026", X: 0, Y: 1, Blur: 3, Spread: 1 } } }` | never | The shadows of Elevation: LEVEL_1 (1 dp): a key and an ambient shadow. |
| `$elevation.level_2` | shadows | `Level_2 { Shadows { Shadow { Color: "#0000004D", X: 0, Y: 1, Blur: 2, Spread: 0 }, Shadow { Color: "#00000026", X: 0, Y: 2, Blur: 6, Spread: 2 } } }` | never | The shadows of Elevation: LEVEL_2 (3 dp): a menu, a tooltip, a popup. |
| `$elevation.level_3` | shadows | `Level_3 { Shadows { Shadow { Color: "#0000004D", X: 0, Y: 1, Blur: 3, Spread: 0 }, Shadow { Color: "#00000026", X: 0, Y: 4, Blur: 8, Spread: 3 } } }` | never | The shadows of Elevation: LEVEL_3 (6 dp): a dialog. |
| `$elevation.level_4` | shadows | `Level_4 { Shadows { Shadow { Color: "#0000004D", X: 0, Y: 2, Blur: 3, Spread: 0 }, Shadow { Color: "#00000026", X: 0, Y: 6, Blur: 10, Spread: 4 } } }` | never | The shadows of Elevation: LEVEL_4 (8 dp). |
| `$elevation.level_5` | shadows | `Level_5 { Shadows { Shadow { Color: "#0000004D", X: 0, Y: 4, Blur: 4, Spread: 0 }, Shadow { Color: "#00000026", X: 0, Y: 8, Blur: 12, Spread: 6 } } }` | never | The shadows of Elevation: LEVEL_5 (12 dp). |

### Motion

| Token | Value | Default | The built-in modes change it in | What it is |
|---|---|---|---|---|
| `$motion.duration.short` | number | `100` | reduced motion | A short animation, in milliseconds. |
| `$motion.duration.medium` | number | `200` | reduced motion | A medium animation, in milliseconds. |
| `$motion.duration.long` | number | `400` | reduced motion | A long animation, in milliseconds. |
| `$motion.caret_blink` | number | `530` | reduced motion | How long the text caret of a text field is on, then off, in milliseconds; 0 keeps it steady (so does reduced motion). 530 follows the Windows default. |
| `$motion.easing.standard` | number | `standard` | never | The standard curve. |
| `$motion.easing.emphasized` | number | `emphasized` | never | The emphasised curve. |

<!-- END generated: ref:tokens -->

The token the desktop supplies:

<!-- BEGIN generated: ref:system-tokens -->
| Token | Value | Default | What it is |
|---|---|---|---|
| `$type.system.font_family` | font | `Roboto` | The family of the desktop's UI font (the family of the Settings portal's font-name, without its style and size), for a Font_Family: $type.system.font_family. While the desktop names no font it holds the family the shell uses for text that sets none (the default, Roboto, which the shell's renderer bundles). A theme that sets this token itself keeps its own value over the desktop's. |

<!-- END generated: ref:system-tokens -->

## Shortcuts and key names

<!-- BEGIN generated: ref:shortcut-forms -->
| Entry in `Shortcuts { }` | What it does |
|---|---|
| `Toggle_<Name>` | Toggle_&lt;Name>: "keys" toggles the Panel, Bar or Frame called &lt;Name>. |
| `Show_<Name>` | Show_&lt;Name>: "keys" shows the Panel, Bar or Frame called &lt;Name>. |
| `Hide_<Name>` | Hide_&lt;Name>: "keys" hides the Panel, Bar or Frame called &lt;Name>. |
| `<Any_Name> { Keys, Action }` | &lt;Any_Name> { Keys: "keys", Action: ... } runs a handler of Events and Actions (Show, Hide, Toggle or Call, with its arguments) when the key is pressed; its name is what the desktop's shortcut settings show. |

The five fixed actions are `Enter_Shortcut_Mode`, `Exit_Shortcut_Mode`, `Set_Shortcut_Mode`, `Next_Focus`, `Previous_Focus`.

| Surface | Key | Meaning |
|---|---|---|
| `Panel` | `Shortcut` | the same as `Toggle_<Name>` |
| `Frame` | `Shortcut` | the same as `Toggle_<Name>` |

A surface's own key and a Shortcuts entry for the same action: the entry wins, with one warning. Two actions with the same key (any case, order or alias) are both left without it, with one warning. A name that matches no surface is a warning and the shortcut is not registered.

<!-- END generated: ref:shortcut-forms -->

<!-- BEGIN generated: ref:key-names -->
A key is the modifiers `Ctrl`, `Alt`, `Shift`, `Meta` and one key, joined by `+`, for example `Ctrl+Shift+F1`. Case and order do not matter. These are the key names:

| Group | Names |
|---|---|
| Letters | `A`, `B`, `C`, `D`, `E`, `F`, `G`, `H`, `I`, `J`, `K`, `L`, `M`, `N`, `O`, `P`, `Q`, `R`, `S`, `T`, `U`, `V`, `W`, `X`, `Y`, `Z` |
| Digits | `0`, `1`, `2`, `3`, `4`, `5`, `6`, `7`, `8`, `9` |
| Function | `F1`, `F2`, `F3`, `F4`, `F5`, `F6`, `F7`, `F8`, `F9`, `F10`, `F11`, `F12`, `F13`, `F14`, `F15`, `F16`, `F17`, `F18`, `F19`, `F20`, `F21`, `F22`, `F23`, `F24` |
| Named | `Enter`, `Escape`, `Tab`, `Space`, `Backspace`, `Delete`, `Insert`, `Home`, `End`, `Left`, `Up`, `Right`, `Down`, `PageUp`, `PageDown`, `Plus`, `Print`, `Pause`, `Menu` |
| Hardware | `AudioRaiseVolume`, `AudioLowerVolume`, `AudioMute`, `AudioMicMute`, `AudioPlay`, `AudioPause`, `AudioStop`, `AudioNext`, `AudioPrev`, `AudioRecord`, `AudioRewind`, `AudioForward`, `AudioMedia`, `MonBrightnessUp`, `MonBrightnessDown`, `KbdLightOnOff`, `KbdBrightnessUp`, `KbdBrightnessDown`, `PowerOff`, `WakeUp`, `Eject`, `ScreenSaver`, `WWW`, `Sleep`, `Suspend`, `Hibernate`, `Standby`, `HomePage`, `Favorites`, `Search`, `Mail`, `Calculator`, `Calendar`, `Explorer`, `Documents`, `Tools`, `Music`, `Video`, `Display`, `Battery`, `Bluetooth`, `WLAN`, `TouchpadToggle`, `ZoomIn`, `ZoomOut`, `Back`, `Forward`, `Refresh`, `Launch0`, `Launch1`, `Launch2`, `Launch3`, `Launch4`, `Launch5`, `Launch6`, `Launch7`, `Launch8`, `Launch9`, `LaunchA`, `LaunchB`, `LaunchC`, `LaunchD`, `LaunchE`, `LaunchF` |

Other spellings that are read:

| Written | Read as |
|---|---|
| `Return` | `Enter` |
| `Esc` | `Escape` |
| `Del` | `Delete` |
| `Ins` | `Insert` |
| `PgUp` | `PageUp` |
| `PgDown` | `PageDown` |

Every key of the hardware group may also be written with the `XF86` prefix of its X name.

<!-- END generated: ref:key-names -->

## `settings.tdl`

<!-- BEGIN generated: tdl-settings -->
### Settings

| Key | Value | Default | What it does |
|---|---|---|---|
| `Main_Shell` | path | `"Main_Shell.tdl"` | The shell file to start, looked up in the Shells directories. |
| `Registry` | path | none | The registry file that remembers UIDs and positions; an absolute path. |
| `Directories` | block | none | Extra folders to search for each kind of file. |
| `Logging` | block | none | Where and how the shell logs. |
| `Validation` | block | none | Whether files are validated at load. |
| `Hot_Reload` | true or false | `true` | Applies a saved file to the running shell. |
| `Reload_Debounce` | number | `200` | How long files must be quiet before a reload, in milliseconds. |
| `Appearance` | block | none | The theme and the stylesheets in use. |
| `Debug` | block | none | Switches for finding a fault. |
| `Control` | true or false | `true` | Whether the shell exports its control interface on the session bus (the tesserae-shell commands); a restart applies it. |
| `Shortcuts` | block | none | The shell's global keys, one Name: "keys" entry for each action; a hot reload applies it. |
| `Global_Shortcuts` | true or false | `true` | Whether the shell registers its keys with the desktop's shortcut service; false makes no call to it at all. A hot reload applies it. |
| `KWin` | block | none | What the shell does with KWin: its script and fullscreen hiding. |

### Directories

| Key | Value | Default | What it does |
|---|---|---|---|
| `Shells` | path | none | Folders searched for shell files. |
| `Modules` | path | none | Folders searched for module files. |
| `Styles` | path | none | Folders searched for style files. |
| `Themes` | path | none | Folders searched for theme files. |
| `Stylesheets` | path | none | Folders searched for stylesheet files. |
| `Icons` | path | none | Folders searched for icon sets. |

### Logging

| Key | Value | Default | What it does |
|---|---|---|---|
| `Level` | `TRACE` `DEBUG` `INFO` `SUCCESS` `WARNING` `ERROR` `CRITICAL` | `INFO` | The least severe message that is logged. |
| `Directory` | path | none | The folder of the log files; the default is logs in the config directory. |
| `Retention` | whole number | none | How many days of log files are kept; leaving it out keeps them all. |
| `Format` | `TEXT` `JSON` | `TEXT` | TEXT for lines a person reads, JSON for lines a program reads. |
| `Diagnose` | true or false | `false` | Adds the values of variables to a logged traceback. |
| `Console` | true or false | `true` | Also logs to the terminal. |
| `Capture_Stderr` | true or false | `true` | Routes the standard error stream into the log. |

### Validation

| Key | Value | Default | What it does |
|---|---|---|---|
| `Enabled` | true or false | `true` | Whether files are checked against the schema at load. |

### Shortcuts

| Key | Value | Default | What it does |
|---|---|---|---|
| `Enter_Shortcut_Mode` | key | none | The key that puts the shell in shortcut mode: the one global key of the mode, registered with the desktop. |
| `Exit_Shortcut_Mode` | key | none | The key that leaves shortcut mode. It acts inside the mode only (a key event on the surface that has the keyboard); it is not registered with the desktop. |
| `Set_Shortcut_Mode` | key | none | The key that turns shortcut mode on or off for the focused surface. It acts inside the mode only; it is not registered with the desktop. |
| `Next_Focus` | key | none | The key that moves focus to the next surface in shortcut mode. It acts inside the mode only; it is not registered with the desktop. |
| `Previous_Focus` | key | none | The key that moves focus to the previous surface in shortcut mode. It acts inside the mode only; it is not registered with the desktop. |

### Appearance

| Key | Value | Default | What it does |
|---|---|---|---|
| `Theme` | text | none | The Name of the theme to use; the shell's Default theme when left out. |
| `Stylesheets` | list of text | `[Default]` | The Name of a stylesheet or a list of them, lowest priority first. Left out, it is [Default], the shipped stylesheet; write [] for none (the text field and the list then have the engine's black text). |
| `Follow_Desktop` | true or false | `true` | Follows the desktop's color scheme, accent, contrast and reduced-motion settings. |
| `Density` | `DEFAULT` `COMPACT` `DENSE` | `COMPACT` | The density level of the shell's own sizes: DEFAULT (40 px controls), COMPACT (32 px, the default) or DENSE (28 px). A surface can set its own with Density. See Spacing and Density. |
| `Scheme` | `DEFAULT` `LIGHT` `DARK` | `DEFAULT` | The color scheme: DEFAULT follows the desktop (the Settings portal), LIGHT or DARK always uses that one and ignores a change of the desktop's. |
| `Primary_From_Accent` | true or false | `false` | True sets the primary color (sliders, checked toggles) to the desktop's accent and its on-color to the better-contrasting of the theme's On_Primary and On_Surface. Off by default. No effect with Follow_Desktop false, with no desktop accent, in High_Contrast, or when your theme writes its own Primary. |

### KWin

| Key | Value | Default | What it does |
|---|---|---|---|
| `Script` | `RUNTIME` `PERSISTENT` `OFF` | `RUNTIME` | How the shell's KWin script runs: RUNTIME loads it into KWin when the shell starts and unloads it at stop, PERSISTENT leaves it to the one installed by tesserae-shell kwin script install, OFF loads nothing (no fullscreen hiding, no window list). A restart applies it. |
| `Hide_On_Fullscreen` | true or false | `true` | Hides the shell's surfaces on an output while a fullscreen window is active there, and shows them again when it leaves. A restart applies it. |

### Debug

| Key | Value | Default | What it does |
|---|---|---|---|
| `Panel_Hide` | `CLOSE` `KEEP` | `KEEP` | How a Panel is hidden: KEEP leaves the surface mapped and draws nothing, CLOSE destroys the window. |
| `Frame_Join` | `SMIL` `CONCAVE` `SHADER` `STRUCTURE` `PARAM` | `PARAM` | How the join of a melded Panel animates: PARAM, SMIL, CONCAVE, SHADER or STRUCTURE. A restart applies it. |
| `Frame_Blend` | `SRGB` `LINEAR` | `LINEAR` | How the Frame's ring is blended: LINEAR in linear light or SRGB. A restart applies it. |
| `Mode_Keyboard` | `EXCLUSIVE` `ON_DEMAND` | `EXCLUSIVE` | The keyboard mode the surface that has the focus takes while the shell is in shortcut mode: EXCLUSIVE (the one way a layer surface takes the keyboard without a click) or ON_DEMAND (for a compositor that hands focus over after a global key). A restart applies it. |
| `User_Modules_In_Process` | true or false | `false` | Keeps the Python of your own modules in the shell's process instead of a process each (the default, false): a module that hangs or crashes then freezes or ends the shell, and Event.stop() works. A restart applies it. |

<!-- END generated: tdl-settings -->
