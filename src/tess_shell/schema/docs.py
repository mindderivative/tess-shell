"""The authored text of the schema export: one line for every key, form groups, units, defaults the
code states only inside the loader, examples (Block Reference, Style Schema, Settings File).

The export (:mod:`tess_shell.schema.export`) walks the tables the loader uses and takes this text
from here; ``tests/test_schema_export.py`` requires a line for every key the loader accepts and
refuses a line for a key nothing accepts, so the two cannot drift. Nothing in this module is read
by the loader.
"""

from __future__ import annotations

# -- keys: one line each; a (spec, key) entry in ``SPEC_DOCS`` says it better for that spec --------

KEY_DOCS: dict[str, str] = {
    # identity and state
    "Name": "The unique name of this block in the shell: letters, digits and _, starting with a "
    "letter. Actions and Attach_To refer to it.",
    "Part": "In a module's layout: names a part of the module that a stylesheet addresses as "
    "Module::part; unique in the module.",
    "Class": "One style class name, or a list of them; the rules of those classes apply to the "
    "block.",
    "Tooltip": "What opens when the pointer rests on the block: the Name of a Popup, a short text "
    "or an inline Tooltip block.",
    "Key": "The name of an entry of a list in a module's layout; an entry of a For has its "
    "repeater's key unless it writes one. A For may name several variables (For i, item In "
    "<| enumerate(items) |>): each item is unpacked over them.",
    "Visible": "False hides the block from everyone, assistive technology included, and it takes "
    "no space.",
    "Enabled": "False disables the block: it ignores input, takes the disabled style state and "
    "is announced as disabled.",
    "Tooltip_When_Disabled": "Lets a disabled block open its tooltip; without it a disabled "
    "block opens none.",
    "Tooltip_When_Cut": "Opens the block's tooltip only while a Text inside it is cut short (it "
    "does not fit its width); put it, with the Tooltip, on the block around the Text, since a "
    "Text raises no pointer events.",
    "Focusable": "Whether the block takes keyboard focus. A block that takes input is focusable "
    "unless it says false: a Button, a Toggle, a Checkbox, a Slider, a List, a Menu and a "
    "TextField (a List and a Menu are one stop each); a disabled block takes none, nor does one "
    "that is not visible or sits in a closed Expander. Keyboard focus shows as a ring made of a "
    "shadow, so only a block that takes Shadows (a Box, FlexBox, Rectangle, ScrollBox or "
    "TextField) shows one: put Focusable on one of those, not on a Text, an SVG or a shape.",
    "Tab_Index": "Only 0 is accepted, and it changes nothing: the order Tab (and Shift+Tab) "
    "follows is the order of the file. A number above 0 is an error; tesserae-shell migrate "
    "rewrites a file that has one (a surface's goes into Focus_Order on the Shell).",
    "Focus_Order": "The surfaces that come first, in this order, when focus moves between "
    "surfaces (Next_Focus, Previous_Focus, and the first surface of shortcut mode with no Frame): "
    "a Name or a list of them, a Frame's strip as <Frame>.<side>. The other surfaces follow in "
    "the order of the file.",
    # size
    "Width": "The width: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free "
    "space).",
    "Height": "The height: pixels, a percentage, AUTO (fit the content) or EXPAND (take the free "
    "space).",
    "Min_Width": "The least width the block may resolve to, in pixels or a percentage.",
    "Min_Height": "The least height the block may resolve to, in pixels or a percentage.",
    "Max_Width": "The greatest width the block may resolve to, in pixels or a percentage.",
    "Max_Height": "The greatest height the block may resolve to, in pixels or a percentage.",
    "Aspect_Ratio": "The width over the height, above 0; the other side follows from it.",
    # placement
    "Margin": "Transparent space around the block: one number or four (left, top, right, bottom).",
    "Padding": "Space between the content and the four sides: one number or four (left, top, "
    "right, bottom).",
    "Position": "RELATIVE lays the block out in its parent; ABSOLUTE takes it out of the layout "
    "and places it by Left, Top, Right and Bottom.",
    "Left": "The inset of an absolute block from its parent's left side.",
    "Top": "The inset of an absolute block from its parent's top side.",
    "Right": "The inset of an absolute block from its parent's right side.",
    "Bottom": "The inset of an absolute block from its parent's bottom side.",
    "Z_Index": "The paint order among siblings; a higher number paints later, on top.",
    "Flex_Grow": "How much of the free space along the parent's flex axis the block takes, "
    "relative to its siblings.",
    "Flex_Shrink": "How much the block gives up, relative to its siblings, when the parent is "
    "too small.",
    "Align_Self": "Where this block sits across its parent's flex axis, replacing the parent's "
    "Align_Items.",
    # transform
    "Translate_X": "Moves the painted block sideways without changing the layout.",
    "Translate_Y": "Moves the painted block up or down without changing the layout.",
    "Scale": "Scales the painted block around its center; 1 is its own size.",
    "Rotation": "Rotates the painted block, in degrees.",
    "Clip_Children": "Clips the children to the block; the block's own paint is not clipped.",
    # appearance
    "Opacity": "How opaque the block and what it holds is painted, from 0 (invisible) to 1.",
    "Background": "The fill behind the block's content, a color or a theme token.",
    "Fill": "The fill of the shape, a color or a theme token.",
    "Foreground": "The color of the text or of the icon, a color or a theme token.",
    "Color": "The color that currentColor takes in the SVG; the Foreground style key sets it "
    "from the theme.",
    "Border_Width": "The width of the border line; 0 draws none.",
    "Border_Color": "The color of the border line, a color or a theme token.",
    "Corner_Radius": "The radius of the corners: one number, or four from the top-left corner "
    "clockwise.",
    "Elevation": "How high the block floats: a percentage of the theme's largest shadow (0% is no "
    "shadow) or a level, LEVEL_0 to LEVEL_5, whose two shadows the theme holds (a menu is "
    "LEVEL_2, a dialog LEVEL_3).",
    "Hover_Layer": "The color of the layer drawn over the block while the pointer is on it, at "
    "the theme's $state.hover opacity (0.08); a color with its own alpha is drawn as written. "
    "Needs tre 0.6.11.",
    "Pressed_Layer": "The color of the layer drawn while the block is pressed, at $state.pressed "
    "(0.10).",
    "Focus_Layer": "The color of the layer drawn while the block has keyboard focus, at "
    "$state.focus (0.10); a click draws none.",
    "Outline_Width": "The width of a line drawn outside the block, off its edge by Outline_Offset "
    "(the keyboard focus ring uses it, in :focused). 0 draws none.",
    "Outline_Offset": "The gap between the block and its outline.",
    "Outline_Color": "The color of the outline.",
    "Scrollbar_Width": "The painted thickness of the scrollbar thumb, in pixels (the theme's "
    "scrollbar.width, 8).",
    "Scrollbar_Hit_Width": "The pointer-sensitive thickness of the scrollbar (12).",
    "Scrollbar_Margin": "The space between the thumb and the container's edge, and the lane's "
    "end (2).",
    "Scrollbar_Min_Length": "The shortest the thumb gets along its axis (32).",
    "Scrollbar_Gutter": "The space reserved at the end edge of an axis that overflows (12).",
    "Scrollbar_Radius": "The corner radius of the thumb (4).",
    "Scrollbar_Opacity": "The opacity of the thumb at rest, 0 to 1 (0.70).",
    "Scrollbar_Opacity_Hover": "The opacity of the thumb under the pointer (0.80).",
    "Scrollbar_Opacity_Drag": "The opacity of the thumb while it is dragged (1.00).",
    "Scrollbar_Fill": "The color of the thumb at rest (the theme's muted ink).",
    "Scrollbar_Fill_Hover": "The color of the thumb under the pointer.",
    "Scrollbar_Fill_Drag": "The color of the thumb while it is dragged.",
    "Scrollbar_Track_Fill": "The color of the lane the thumb runs in (none by default).",
    "Scrollbar_Show": "When the scrollbar shows: OVERFLOW (when the content overflows, the "
    "default), ALWAYS, AUTO_HIDE or NEVER.",
    "Scroll_Wheel_Notch": "The distance of one wheel notch, in pixels (40).",
    "Scroll_Key_Line": "The distance of an arrow key, in pixels (40).",
    "Scroll_Page_Fraction": "The share of the viewport a Page key or a lane click moves (0.9).",
    "Hover_Layer_Ms": "How long the hover layer takes to fade in or out, in milliseconds (the "
    "theme's $state.hover_ms, 15 as ADR-0009 asks). Needs tre 0.6.13: tre 0.6.12 left one "
    "residual layer pixel on a real compositor at this time.",
    "Pressed_Layer_Ms": "The fade time of the pressed layer ($state.pressed_ms, 105). Needs tre "
    "0.6.12.",
    "Focus_Layer_Ms": "The fade time of the focus layer ($state.focus_ms, 150). Needs tre 0.6.12.",
    "Shadows": "A list of Shadow blocks, the first on top; it replaces Elevation when both are "
    "written.",
    "Shadow_Bleed": "The transparent margin a surface keeps around its body for the shadow: AUTO "
    "computes it from the shadow, or one number or four.",
    # motion
    "Transition": "The keys whose change animates, a key name or a list of them.",
    "Duration": "How long a change of a Transition key takes, in milliseconds.",
    "Easing": "The curve of the animation: STANDARD, EMPHASIZED or LINEAR.",
    # accessibility
    "Role": "What assistive technology announces the block as.",
    "Label": "The name assistive technology reads aloud; a text node's words are not exposed "
    "alone, so the block carries the label.",
    "Description": "A longer description for assistive technology; the text of a Tooltip (the "
    "text form, or the one Text of an inline Tooltip { }) is also the description, because the "
    "open tip is hidden from assistive technology.",
    "Live": "Announces changes of the block: POLITE waits for a pause, ASSERTIVE interrupts.",
    "A11y_Hidden": "Hides the block from assistive technology while it stays visible.",
    "Value": "The accessible value of a control, a number or a string; set by a module, not "
    "written in a shell file.",
    "Value_Min": "The least value of a control, for assistive technology; set by a module.",
    "Value_Max": "The greatest value of a control, for assistive technology; set by a module.",
    "Value_Step": "The step of a control's value, for assistive technology; set by a module.",
    "Value_Text": "The value of a control in words for assistive technology ('45 percent', "
    "'1:23 of 3:45'); set by a module.",
    "Checked": "Whether the block is checked, for a toggle or a checkbox; set by a module.",
    "Selected": "Whether the block is the selected entry of a list; set by a module.",
    "Expanded": "Whether the block's submenu or section is open; set by a module.",
    # controls
    "Toggles": "Makes a click flip Checked and raise On_Changed: the block acts as a toggle or a "
    "checkbox.",
    "Selection_Mode": "SINGLE makes the block's children the entries of a list of which one is "
    "chosen; MULTIPLE lets any set be chosen (the engine's container selection, tre 0.6.13); NONE "
    "is a plain block.",
    "Chosen": "The Key of the chosen entry of a list; the Keys of the chosen entries, joined by a "
    "comma, of a MULTIPLE one.",
    "Active_Descendant": "The node id of the list whose chosen entry a screen reader reads as "
    "the current item of this text field (the keyboard stays in the field). A module writes the "
    "List's Name on the TextInput call; the shell turns it into the id.",
    "Slides": "Makes the block a slider along its axis: HORIZONTAL or VERTICAL; NONE is a plain "
    "block.",
    "Reorderable": "Lets the user reorder the block's children (the rows) by dragging one with "
    "the pointer, or with Alt and an arrow on the focused row; the block raises On_Reorder, and "
    "the module that holds the list moves the entry (the engine never changes the tree). Needs "
    "tesserae-engine 0.6.18, development channel only: on any other engine the key is accepted "
    "and has no effect, and the keyboard and menu paths of the module remain.",
    "Reorder_Axis": "How the rows lie: AUTO takes the flex direction of the rows' parent "
    "(sideways for a ScrollBox that scrolls sideways), VERTICAL or HORIZONTAL says it. A wrapping "
    "row finds the gap in the nearest line.",
    "Reorder_Items": "Which children are rows: ALL, or MARKED for only those with Reorder_Row "
    "(the indexes of On_Reorder count the rows).",
    "Reorder_Line_Color": "The color of the line that shows where a dropped row goes (the "
    "scheme's primary color when absent).",
    "Reorder_Line_Thickness": "The thickness of the drop line, in pixels (2).",
    "Reorder_Ghost": "Whether a copy of the dragged row follows the pointer (true).",
    "Reorder_Ghost_Opacity": "The opacity of that copy, 0.0 to 1.0 (0.92).",
    "Reorder_Announce": "What the engine says, politely, when a row moves, with {position} "
    "(from 1) and {count}. Empty when absent: the module announces the move itself, with the "
    "row's name.",
    "Reorder_Row": "Marks the block as a row of a Reorderable list (needed with Reorder_Items: "
    "MARKED).",
    "Reorder_Exempt": "A press on this row starts no drag (it has its own use of the press); "
    "Alt and an arrow still move it.",
    "Reorder_Handle": "Once any part of a row has it, only a press on such a part starts the "
    "row's drag.",
    "Reveals": "Makes the block an expander: OPEN or CLOSED is the state the module wants; the "
    "block raises On_Changed (event.value true or false) when its size has finished easing there. "
    "NONE is a plain block.",
    "Menu_Item": "Makes the block take the pointer as a menu item.",
    "Opens": "The Name of the Popup this menu item opens as its submenu; empty opens nothing.",
    # flex
    "Flex": "How the children are stacked: HORIZONTAL (a row) or VERTICAL (a column).",
    "Wrap": "Wraps the children onto further lines.",
    "Align_Items": "Where the children sit across the stacking direction.",
    "Justify_Content": "How the children share the space along the stacking direction.",
    "Spacing": "The space between the children, in pixels.",
    # text
    "Text": "The words; may hold <| |> slots in a module.",
    "Selectable": "Lets the user select the text.",
    "Max_Lines": "Cuts the text after this many lines; 0 is no limit.",
    "Font_Family": "A font family name, or a list of them in the order of fallback.",
    "Font_Size": "The size of the type, above 0.",
    "Font_Weight": "The weight of the type as a whole number, 400 regular, 700 bold.",
    "Line_Height": "The height of one line in pixels, above 0 (tre takes a multiple of the font "
    "size; the binder divides).",
    "Text_Align": "How a line sits in the text's box: START, CENTER or END.",
    "Overflow": "What happens to text that does not fit: CLIP cuts it, ELLIPSIS ends it with "
    "dots (a TextField also has SCROLL).",
    # text field
    "Placeholder": "The text shown while the field is empty.",
    "Placeholder_Foreground": "The color of the placeholder text.",
    "Multiline": "Makes the field several lines; Enter then inserts a new line.",
    "Selection": "The selected text as [start, end], in byte offsets.",
    "Show_Whitespace": "Draws marks for spaces and tabs, for a code editor.",
    "Lines": "How many lines high a multi-line field is, 1 or more.",
    "Read_Only": "The text can be selected and copied but not changed.",
    "Caret_Blink": "Milliseconds the text caret is on, then off; 0 keeps it steady. The theme's "
    "$motion.caret_blink (530, the Windows default) when not written; reduced motion makes it "
    "steady.",
    "Max_Length": "The most characters the field takes; 0 is no limit.",
    "Password": "Hides the characters as dots in a single-line field.",
    "Invalid": "Marks the field as holding a refused value: it takes the :invalid look (the error "
    "color outline, also while hovered or focused) and assistive technology reads it as invalid.",
    # graphics
    "Source": "The file to show, written relative to the file that names it.",
    "Icon": "An icon name such as mdi:account; a prefix selects an icon set. An SVG has a "
    "Source or an Icon, not both.",
    "Fit": "How the image fits its box: FILL stretches it, CONTAIN shows all of it, COVER fills "
    "the box and crops, NONE keeps its size.",
    "Diameter": "The width and the height of the shape, in whole pixels above 0.",
    "Data": "The path in SVG path syntax.",
    "View_Box": "The part of the path's coordinates that is drawn: [min_x, min_y, width, height].",
    "Trim_Start": "Where along the path the line starts, from 0.0 to 1.0.",
    "Trim_End": "Where along the path the line ends, from 0.0 to 1.0.",
    "Hit_Shape": "Where the pointer hits the path: PAINTED only on its paint, BOX anywhere in its "
    "box.",
    # scroll box and marquee
    "Orientation": "The scrolling direction: VERTICAL or HORIZONTAL.",
    "Scroll_Offset": "How far the content is scrolled, in pixels.",
    "Shell": 'Selects the login shell a Terminal runs: "$SHELL" (or the shell\'s own path); '
    "no other program is accepted. Your login shell when absent.",
    "Cols": "The columns of a Terminal's grid (default 80).",
    "Rows": "The rows of a Terminal's grid (default 24).",
    "Scrollback_Lines": "How many lines a Terminal keeps above the grid.",
    "Speed": "How fast the text scrolls, in pixels a second, above 0.",
    "Pause": "How long the text waits at each end, in milliseconds.",
    "Direction": "The way the text moves: LEFT shows its start first, RIGHT its end first.",
    "Loop": "RESTART jumps back to the start; BOUNCE scrolls back.",
    "Animated": "False keeps a text that does not fit still, cut with an ellipsis.",
    "Tooltip_Auto": "False turns off the tooltip a Marquee opens by itself with the whole text "
    "when it is cut: write it when the Marquee is inside a control that has its own tooltip "
    "(one tooltip per control).",
    # surfaces
    "Edge": "The screen edge the Bar attaches to.",
    "Layer": "The layer of the compositor the surface is drawn in.",
    "Alignment": "Where the surface sits along the edge it shares: START, CENTER or END.",
    "Offset": "Moves the Bar along its edge, in pixels, forward or back.",
    "Gap": "The space between the surface and what it is placed against, in pixels.",
    "Reserve": "Whether the Bar keeps its space free of windows (its size across the edge plus "
    "the Gap).",
    "Keyboard": "Whether the surface takes the keyboard: NONE never, ON_DEMAND on a click, "
    "EXCLUSIVE all keys.",
    "Density": "The density level of the sizes this block (a surface, or any block in it) and "
    "everything under it read: DEFAULT, COMPACT or DENSE (Spacing and Density). Left out, the "
    "nearest ancestor's applies, then the surface's, then the app density (Appearance.Density). "
    "A number written on a block wins over any level. A Popup takes its own Density, else "
    "its opener's, else the app density.",
    "Input_Region": "Which part of the surface takes the pointer: [] none (clicks pass through) "
    "or AUTO the drawn shapes; leaving it out is the whole surface.",
    "Exclusive_Zone": "The raw space to reserve, in pixels. Not built.",
    "Auto_Hide": "Slides the Bar out past its screen edge when the pointer has left it for "
    "Auto_Hide_Delay, leaving a 1 px hover strip that brings it back; the Bar gives its space "
    "back while it is out. Off by default: write true to opt in. A Bar that has the "
    "keyboard, or a Popup of its own open, stays.",
    "Auto_Hide_Delay": "How long the pointer is away before the Bar hides, in milliseconds "
    "(default 1000).",
    "Shortcut": "The global key that toggles the Panel or Frame, written as Meta+Space; the same "
    "as Toggle_<Name> in Shortcuts. The Shortcuts entry wins when both are written.",
    "Shortcut_Mode": "Whether this surface is the one in shortcut mode: the shell's keyboard "
    "mode, entered with Enter_Shortcut_Mode, in which the shortcut keys act on the surfaces "
    "(Next_Focus, Previous_Focus, Set_Shortcut_Mode, Exit_Shortcut_Mode). At most one surface is "
    "true at a time: setting one true sets every other false, and writing it false on the one "
    "that is true leaves the mode. Written true on a surface it makes the shell start in the "
    "mode on that surface; two surfaces written true are a warning and the first keeps it.",
    "Text_Rotation": "Rotates the text of a vertical Bar. Not built.",
    "Attach_To": "The Name of the Bar, Panel or Frame this Panel is placed against.",
    "Attach": "The edge of the target the surface meets: LEFT, RIGHT, TOP or BOTTOM.",
    "Meld": "Draws the surface inside its Frame's surface instead of in a window of its own.",
    "Anchor": "The screen edges the Panel is anchored to: one or a list; none is a floating "
    "Panel centerd by the compositor.",
    "Inset": "The distance from the anchored edges: one number, four (left, top, right, bottom) "
    "or named sides.",
    "Hide_After": "Hides the Panel after this many milliseconds; showing it again restarts the "
    "time.",
    "Movable": "Lets the pointer move the Panel; its position is saved.",
    "Content_Fade": "Whether the content's opacity follows the slide of the Panel.",
    "Depth": "A melded Panel's extent away from the Frame's edge.",
    "Length": "A melded Panel's extent along the Frame's edge.",
    "Open_With_Target": "Opening the target also opens this Panel. Not built.",
    "Animation": "How the surface comes and goes: an Animation block with Type and Duration.",
    # popup
    "Adjust": "What the compositor may do to keep the popup on screen: one or a list of "
    "FLIP_X, FLIP_Y, SLIDE_X, SLIDE_Y, RESIZE_X, RESIZE_Y; [] asks for nothing.",
    "Focus": "Takes the keyboard and the pointer while open.",
    "Open_On_Enter": "Opens when the pointer enters the block it is the tooltip of.",
    "Enter_Delay": "How long the pointer rests before it opens, in milliseconds.",
    "Close_On_Exit": "Closes when the pointer leaves.",
    "Exit_Delay": "How long the pointer is away before it closes, in milliseconds.",
    # frame
    "Thickness": "The thickness of the Frame's ring: one number, four (left, top, right, bottom) "
    "or named sides.",
    "Inner_Radius": "The radius of the corners of the opening inside the ring: one number or "
    "four from the top-left clockwise.",
    "Inner_Border": "A line along the inside of the ring: a block with Width and Color.",
    "Outer_Border": "A line along the outside of the ring: a block with Width and Color.",
    "Edges": "The sides of the Frame that have their own thickness or are strips: a block with "
    "Left, Top, Right and Bottom.",
    "Border_Tile": "A tiled border image. Not built.",
    "Children": "The blocks inside, in order.",
    # peek
    "Peek": "Makes the Panel or strip rest as a sliver that comes out when asked: a Peek block.",
    "Size": "How many pixels show at rest, 1 or more.",
    "Trigger": "What opens it: HOVER, CLICK or DRAG.",
    "Handle": "The icon on its tab: AUTO, NONE, DOTS, BAR or CHEVRON.",
    "Handle_Opacity": "How bright the handle is at rest, from 0 to 1; hover raises it.",
    "Slide_From": "For a Panel in a Frame corner: the edge it slides out of.",
    # monitor, shell, files
    "Index": "The position of the monitor (0, 1, ...) or default for the ones nothing else names.",
    "Connector": "The connector of the monitor, such as DP-1.",
    "Selector": 'What a rule styles: a block type ("Text"), a class (".warning"), a name '
    '("#clock") or a module ("Slider::track"), with an optional ":state".',
    "Kind": "The block type a class is for.",
    "Type": "The kind of value: string, number, boolean, path or icon.",
    "Default": "The value used when a call gives none.",
    # shadow
    "X": "The shadow's offset to the right, in pixels.",
    "Y": "The shadow's offset downward, in pixels.",
    "Blur": "How far the shadow's edge softens, in pixels, 0 or more.",
    "Spread": "How much the shadow grows beyond the block, in pixels.",
}

# the lines that say it better for one spec: (spec, key) -> line
SPEC_DOCS: dict[tuple[str, str], str] = {
    ("Needs", "Commands"): "Programs the module starts; each is looked up on the path.",
    ("Needs", "Services"): "D-Bus names the module talks to, `session:` or `system:` in front "
    "(default session). `check` asks the bus daemon who owns the name; it never calls the service.",
    ("Needs", "Compositor"): "The compositor it works on: ANY or KWIN.",
    ("Capabilities", "Network"): "The module opens network connections (default false).",
    ("Capabilities", "Process"): "The module starts processes (default false).",
    ("Capabilities", "Files"): "Paths outside the module's own folder it reads or writes; no "
    "secret values.",
    ("Bar", "Width"): "The Bar's width: pixels, a percentage, AUTO or EXPAND (edge to edge along "
    "the Edge).",
    ("Bar", "Height"): "The Bar's height: pixels, a percentage, AUTO or EXPAND (edge to edge "
    "along the Edge).",
    ("Bar", "Min_Width"): "The least width of the Bar, in pixels.",
    ("Bar", "Min_Height"): "The least height of the Bar, in pixels.",
    ("Bar", "Max_Width"): "The greatest width of the Bar, in pixels.",
    ("Bar", "Max_Height"): "The greatest height of the Bar, in pixels.",
    ("Bar", "Visible"): "Starts the Bar shown (true) or hidden (false). A hidden Bar reserves no "
    "space; Show, Hide and Toggle (and a Show_, Hide_ or Toggle_ shortcut) change it.",
    ("Bar", "Keyboard"): "Whether the Bar takes the keyboard: NONE never (Tab does nothing in "
    "it), ON_DEMAND on a click.",
    ("Bar", "Input_Region"): "Which part of the Bar takes the pointer. Not built.",
    ("Bar", "Meld"): "Draws the Bar inside its Frame. Not built.",
    ("Bar", "Padding"): "Space between the Bar's children and its sides: a number or four sides "
    "(left, top, right, bottom). It is inside the Bar's Width and Height.",
    ("Bar", "Class"): "A style class for the Bar. Not built.",
    ("Bar", "Attach_To"): "Attaches the Bar to a Frame. Not built.",
    ("Bar", "Animation"): "How an Auto_Hide Bar slides out and comes back: an Animation block with "
    "Type (SLIDE, FADE or NONE) and Duration. A Bar with no Animation slides for 200 ms; "
    "the desktop's reduced-motion setting makes every Bar change at once.",
    ("Bar", "Alignment"): "Where a Bar shorter than the edge sits along it: START, CENTER or "
    "END; no effect on an EXPAND axis.",
    ("Bar", "Gap"): "The space between the screen edge and the Bar, in pixels; the reserved "
    "space includes it.",
    ("Bar", "Layer"): "The layer the Bar is drawn in: BOTTOM, TOP or OVERLAY.",
    ("Bar", "Name"): "The unique name of the Bar; required.",
    ("Panel", "Name"): "The unique name of the Panel; Show, Hide, Toggle and Attach_To use it.",
    ("Panel", "Width"): "The Panel's width in pixels or a percentage, or AUTO: the width of its "
    "content, padding included, followed while the Panel is open (not with Attach_To, Movable or "
    "Meld, or between two opposite anchors). EXPAND is not built. 0 stretches between two "
    "opposite anchors.",
    ("Panel", "Height"): "The Panel's height in pixels or a percentage, or AUTO: the height of its "
    "content, padding included, followed while the Panel is open (not with Attach_To, Movable or "
    "Meld, or between two opposite anchors). EXPAND is not built. 0 stretches between two "
    "opposite anchors.",
    ("Panel", "Max_Width"): "The greatest width of a Panel whose Width is AUTO, in pixels.",
    ("Panel", "Max_Height"): "The greatest height of a Panel whose Height is AUTO, in pixels; "
    "content beyond it is clipped, so put it in a scroll view.",
    ("Panel", "Depth"): "The extent of a Panel with Meld: true away from the Frame's edge.",
    ("Panel", "Length"): "The extent of a Panel with Meld: true along the Frame's edge.",
    ("Panel", "Visible"): "Starts the Panel shown (true) or hidden (false).",
    ("Panel", "Layer"): "The layer the Panel is drawn in: BOTTOM, TOP or OVERLAY.",
    ("Panel", "Keyboard"): "Whether the Panel takes the keyboard: NONE never, ON_DEMAND on a "
    "click, EXCLUSIVE all keys.",
    ("Panel", "Gap"): "The space between the Panel and its target, in pixels (with Attach_To).",
    ("Panel", "Alignment"): "How the Panel lines up along the edge it shares with its target: "
    "START, CENTER or END (with Attach_To).",
    ("Panel", "Attach"): "The edge of the target the Panel meets (needs Attach_To).",
    ("Panel", "Margin"): "Space around the Panel. Not built.",
    ("Panel", "Padding"): "Space between the children and the Panel's sides: a number or four "
    "sides (left, top, right, bottom). Not for a Panel with Meld: true. It is inside the Panel's "
    "Width and Height, or added to a content-sized one.",
    ("Panel", "Class"): "A style class for the Panel. Not built.",
    ("Panel", "Exclusive_Zone"): "Space the Panel reserves. Not built.",
    ("Panel", "Peek"): "Makes a melded Panel rest as a tab of Size pixels that comes out when "
    "asked.",
    ("Panel", "Meld"): "True draws the Panel inside the Frame it is attached to; needs "
    "Attach_To a Frame.",
    ("Panel", "Input_Region"): "Which part of the Panel takes the pointer: [] none, AUTO the "
    "drawn shapes; leaving it out is the whole Panel.",
    ("Popup", "Name"): "The unique name of the Popup; Show, Toggle and Tooltip use it.",
    ("Popup", "Width"): "The Popup's width in pixels or AUTO.",
    ("Popup", "Height"): "The Popup's height in pixels or AUTO.",
    ("Popup", "Max_Width"): "The greatest width of the Popup, in pixels.",
    ("Popup", "Max_Height"): "The greatest height of the Popup, in pixels, or a percentage "
    "(above 0, at most 100) of the output's height; a taller content scrolls.",
    ("Popup", "Attach"): "The edge of the block it opens from that the Popup meets.",
    ("Popup", "Alignment"): "How the Popup lines up along the edge it shares with the block: "
    "START, CENTER or END.",
    ("Popup", "Gap"): "The space between the block and the Popup, in pixels.",
    ("Popup", "Tooltip"): "Makes the Popup a tooltip: it takes no focus, opens when the pointer "
    "enters the block and closes when it leaves.",
    ("Popup", "Attach_To"): "A Popup opened with no module as the caller. Not built.",
    ("Popup", "Animation"): "How the Popup opens and closes: an Animation block with Type FADE or "
    "NONE (the default) and Duration (200 ms). SLIDE is not built. Reduced motion shows and hides "
    "it at once.",
    ("Frame", "Name"): "The unique name of the Frame; Attach_To of a melded Panel uses it.",
    ("Frame", "Layer"): "The layer the Frame is drawn in; only TOP is built.",
    ("Frame", "Margin"): "Space around the Frame's ring: one number, four or named sides.",
    ("Frame", "Padding"): "Space between a strip's children and its sides, for every strip.",
    ("Frame", "Corner_Radius"): "The radius of the outer corners of the ring: one number or "
    "four from the top-left clockwise.",
    ("Frame", "Visible"): "Starts the Frame shown (true) or hidden (false).",
    ("Frame", "Keyboard"): "Whether the Frame's surface takes the keyboard: NONE or ON_DEMAND.",
    ("Frame", "Children"): "Not built: a Frame holds its blocks in the strips of Edges.",
    ("Frame", "Meld"): "Not built.",
    ("Frame", "Exclusive_Zone"): "Space the Frame reserves. Not built.",
    ("Frame", "Input_Region"): "Which part of the Frame takes the pointer. Not built.",
    ("Frame", "Class"): "A style class for the Frame. Not built.",
    ("Frame", "Background"): "The color of the ring, a color or a theme token.",
    ("Frame", "Opacity"): "How opaque the ring is painted, from 0 to 1.",
    ("Frame", "Border_Width"): "The width of the inner border: shorthand for Inner_Border.",
    ("Frame", "Border_Color"): "The color of the inner border: shorthand for Inner_Border.",
    ("Frame", "Elevation"): "The shadow the ring casts into the opening: a percentage of the "
    "theme's largest shadow or a level (LEVEL_1 to LEVEL_5 once the theme has them). A ring "
    "has no direction, so the shadow's x and y are not used. Drawn by the ring shader only.",
    ("Frame", "Shadows"): "Shadows the ring casts into the opening (blur and spread, the first on "
    "top, up to four; x and y are not used). Drawn by the ring shader only.",
    ("Frame", "Shadow_Bleed"): "Accepted and without effect: the painter covers the output, so a "
    "Frame's shadow needs no transparent margin.",
    ("Edge", "Name"): "The target of Show, Hide and Toggle; only a strip with a Peek has one.",
    ("Edge", "Thickness"): "The thickness of this side's strip in pixels, replacing the "
    "Frame's for this side (the full extent of a strip with a Peek).",
    ("Edge", "Padding"): "Space between the strip's children and its sides, replacing the Frame's.",
    ("Edge", "Content_Fade"): "Whether the strip's children fade with its slide.",
    ("Edge", "Peek"): "Makes the strip rest as a sliver of Size pixels that comes out when "
    "asked; needs Children.",
    ("Edge_Peek", "Size"): "How many pixels of the strip show at rest, 1 or more and below the "
    "strip's thickness.",
    ("Border", "Width"): "The width of the border line, in pixels, 0 or more.",
    ("Border", "Color"): "The color of the border line, a color or a theme token.",
    ("Animation", "Type"): "How the Panel or the Bar comes and goes: SLIDE, FADE or NONE.",
    ("Animation", "Duration"): "How long it takes, in milliseconds; 0 is no animation.",
    ("Panel", "Animation"): "How the Panel comes and goes: an Animation block with Type and "
    "Duration.",
    ("FlexBox", "Wrap"): "Wraps the children onto further lines.",
    ("Text", "Wrap"): "WORD wraps the text at word ends, NONE keeps it on one line.",
    ("TextField", "Wrap"): "WORD or NONE for a multi-line field; has no effect on a single-line "
    "one.",
    ("TextField", "Overflow"): "What a single-line field does with text that does not fit: "
    "SCROLL, ELLIPSIS or CLIP.",
    ("TextField", "Label"): "The name assistive technology reads aloud for the field.",
    ("TextField", "Text"): "The value of the field; edits come out through On_Changed.",
    ("Marquee", "Text"): "The words; they scroll when wider than the box.",
    ("SVG", "Foreground"): "The color that currentColor takes in the SVG.",
    ("Bitmap", "Source"): "The image file, written relative to the file that names it; the "
    "shell decodes it.",
    ("SVG", "Source"): "The SVG file, written relative to the file that names it.",
    ("Circle", "Fill"): "The fill of the circle, a color or a theme token.",
    ("Rule", "Selector"): "What the rule styles: a block type, a .class, a #name or a "
    "Module::part, with an optional :state.",
    ("Peek", "Size"): "How many pixels of the Panel show at rest, 1 or more and below its Depth.",
    ("Shadow", "Color"): "The color of the shadow, with its alpha.",
    ("Sides", "Left"): "The left side; unnamed sides are 0.",
    ("Sides", "Top"): "The top side; unnamed sides are 0.",
    ("Sides", "Right"): "The right side; unnamed sides are 0.",
    ("Sides", "Bottom"): "The bottom side; unnamed sides are 0.",
    ("Monitor", "Description"): "The description of the monitor, as the compositor reports it.",
    ("Class", "Kind"): "The block type this class is for; its style keys are that block's.",
    ("Param", "Type"): "The kind of value the param takes: string, number, boolean, path or icon.",
    ("Param", "Default"): "The value used when a call gives none; a param with none is required.",
    ("Rule", "Opacity"): "How opaque the block is painted, from 0 to 1.",
}
# a key a spec has only as a block's own accessible text
for _spec in ("Box", "FlexBox", "Text", "Rectangle", "ScrollBox", "Spacer", "SVG", "Bitmap"):
    SPEC_DOCS.setdefault((_spec, "Description"), KEY_DOCS["Description"])
del _spec

# -- form groups: how an editor lays the keys out ------------------------------------------------

GROUPS: dict[str, tuple[str, ...]] = {
    "Identity": (
        "Name",
        "Part",
        "Class",
        "Tooltip",
        "Key",
        "Label",
        "Index",
        "Connector",
        "Selector",
        "Kind",
        "Type",
        "Default",
    ),
    "State": (
        "Visible",
        "Enabled",
        "Tooltip_When_Disabled",
        "Tooltip_When_Cut",
        "Focusable",
        "Tab_Index",
        "Focus_Order",
    ),
    "Size": (
        "Width",
        "Height",
        "Min_Width",
        "Min_Height",
        "Max_Width",
        "Max_Height",
        "Aspect_Ratio",
        "Diameter",
        "Depth",
        "Length",
        "Size",
        "Thickness",
    ),
    "Placement": (
        "Position",
        "Left",
        "Top",
        "Right",
        "Bottom",
        "Z_Index",
        "Flex_Grow",
        "Flex_Shrink",
        "Align_Self",
        "Margin",
        "Anchor",
        "Inset",
        "Edge",
        "Layer",
        "Alignment",
        "Offset",
        "Gap",
        "Reserve",
        "Attach_To",
        "Attach",
        "Meld",
        "Movable",
        "Slide_From",
        "Exclusive_Zone",
        "Edges",
        "Children",
    ),
    "Layout": (
        "Padding",
        "Flex",
        "Wrap",
        "Align_Items",
        "Justify_Content",
        "Spacing",
        "Orientation",
        "Scroll_Offset",
    ),
    "Transform": ("Translate_X", "Translate_Y", "Scale", "Rotation", "Clip_Children"),
    "Fill": (
        "Background",
        "Fill",
        "Foreground",
        "Color",
        "Opacity",
        "Elevation",
        "Hover_Layer",
        "Pressed_Layer",
        "Focus_Layer",
        "Outline_Width",
        "Outline_Offset",
        "Outline_Color",
        "Scrollbar_Width",
        "Scrollbar_Hit_Width",
        "Scrollbar_Margin",
        "Scrollbar_Min_Length",
        "Scrollbar_Gutter",
        "Scrollbar_Radius",
        "Scrollbar_Opacity",
        "Scrollbar_Opacity_Hover",
        "Scrollbar_Opacity_Drag",
        "Scrollbar_Fill",
        "Scrollbar_Fill_Hover",
        "Scrollbar_Fill_Drag",
        "Scrollbar_Track_Fill",
        "Scrollbar_Show",
        "Scroll_Wheel_Notch",
        "Scroll_Key_Line",
        "Scroll_Page_Fraction",
        "Hover_Layer_Ms",
        "Pressed_Layer_Ms",
        "Focus_Layer_Ms",
        "Shadows",
        "Shadow_Bleed",
        "Placeholder_Foreground",
        "X",
        "Y",
        "Blur",
        "Spread",
    ),
    "Border": (
        "Border_Width",
        "Border_Color",
        "Corner_Radius",
        "Inner_Radius",
        "Inner_Border",
        "Outer_Border",
        "Border_Tile",
    ),
    "Text": (
        "Font_Family",
        "Font_Size",
        "Font_Weight",
        "Line_Height",
        "Text_Align",
        "Overflow",
        "Max_Lines",
        "Selectable",
    ),
    "Content": (
        "Text",
        "Placeholder",
        "Source",
        "Icon",
        "Fit",
        "Data",
        "View_Box",
        "Trim_Start",
        "Trim_End",
        "Hit_Shape",
        "Multiline",
        "Selection",
        "Show_Whitespace",
        "Lines",
        "Read_Only",
        "Caret_Blink",
        "Max_Length",
        "Password",
        "Invalid",
        "Shell",
        "Cols",
        "Rows",
        "Scrollback_Lines",
        "Speed",
        "Pause",
        "Direction",
        "Loop",
        "Animated",
        "Tooltip_Auto",
    ),
    "Motion": ("Transition", "Duration", "Easing", "Animation", "Content_Fade"),
    "Accessibility": (
        "Role",
        "Description",
        "Live",
        "A11y_Hidden",
        "Value",
        "Value_Min",
        "Value_Max",
        "Value_Step",
        "Value_Text",
        "Checked",
        "Selected",
        "Expanded",
    ),
    "Behavior": (
        "Toggles",
        "Selection_Mode",
        "Chosen",
        "Active_Descendant",
        "Slides",
        "Reveals",
        "Reorderable",
        "Reorder_Axis",
        "Reorder_Items",
        "Reorder_Line_Color",
        "Reorder_Line_Thickness",
        "Reorder_Ghost",
        "Reorder_Ghost_Opacity",
        "Reorder_Announce",
        "Reorder_Row",
        "Reorder_Exempt",
        "Reorder_Handle",
        "Menu_Item",
        "Opens",
        "Keyboard",
        "Density",
        "Input_Region",
        "Hide_After",
        "Open_With_Target",
        "Adjust",
        "Focus",
        "Open_On_Enter",
        "Enter_Delay",
        "Close_On_Exit",
        "Exit_Delay",
        "Peek",
        "Trigger",
        "Handle",
        "Handle_Opacity",
        "Auto_Hide",
        "Auto_Hide_Delay",
        "Shortcut",
        "Shortcut_Mode",
        "Text_Rotation",
    ),
}

# a key whose group differs on one spec: (spec, key) -> group
SPEC_GROUPS: dict[tuple[str, str], str] = {
    **{
        (spec, key): "Behavior"
        for spec, keys in {
            "Needs": ("Commands", "Services", "Compositor"),
            "Capabilities": ("Network", "Process", "Files"),
        }.items()
        for key in keys
    },
    ("Animation", "Duration"): "Motion",
    ("Border", "Width"): "Border",
    ("Border", "Color"): "Border",
    ("Animation", "Type"): "Motion",
    ("Peek", "Size"): "Size",
    ("Edge_Peek", "Size"): "Size",
    ("Edge", "Padding"): "Layout",
    ("Frame", "Padding"): "Layout",
    ("Sides", "Left"): "Placement",
    ("Sides", "Top"): "Placement",
    ("Sides", "Right"): "Placement",
    ("Sides", "Bottom"): "Placement",
    ("Frame", "Background"): "Fill",
    ("Frame", "Margin"): "Placement",
}

# -- units of number keys, where the reference says them -----------------------------------------

UNITS: dict[str, str] = {
    "Offset": "px",
    "Gap": "px",
    "Spacing": "px",
    "Border_Width": "px",
    "Width": "px",  # of a border line: a size key is a length, which carries its own units
    "Translate_X": "px",
    "Translate_Y": "px",
    "Rotation": "deg",
    "Scroll_Offset": "px",
    "Reorder_Line_Thickness": "px",
    "Hide_After": "ms",
    "Auto_Hide_Delay": "ms",
    "Enter_Delay": "ms",
    "Exit_Delay": "ms",
    "Pause": "ms",
    "Duration": "ms",
    "Speed": "px/s",
    "Size": "px",
    "Thickness": "px",
    "Blur": "px",
    "Spread": "px",
    "X": "px",
    "Y": "px",
    "Font_Size": "px",
    "Line_Height": "px",
    "Corner_Radius": "px",
    "Inner_Radius": "px",
    "Diameter": "px",
    "Left": "px",
    "Top": "px",
    "Right": "px",
    "Bottom": "px",
    "Inset": "px",
    "Margin": "px",
    "Padding": "px",
    "Depth": "px",
    "Length": "px",
    "Shadow_Bleed": "px",
}

# -- defaults the loader states in its own code, not in a model field ------------------------------
# (spec, key) -> the default as TDL text; each is checked against the loader in the export tests

LITERAL_DEFAULTS: dict[tuple[str, str], str] = {
    ("Animation", "Type"): "SLIDE",  # shell._animation
    ("Marquee", "Direction"): "LEFT",  # binder.marquee.MarqueeRunner
    ("Marquee", "Loop"): "RESTART",
    ("Marquee", "Animated"): "true",
    ("Marquee", "Tooltip_Auto"): "true",
    ("Popup", "Adjust"): "[FLIP_Y, SLIDE_X]",  # PopupDef.adjust, written the way the file does
    ("Popup", "Focus"): "true",  # false for a tooltip
    ("Bar", "Shortcut_Mode"): "false",  # the model holds where it is written true, or None
    ("Panel", "Shortcut_Mode"): "false",
    ("Frame", "Shortcut_Mode"): "false",
    ("Edge", "Shortcut_Mode"): "false",
}

# -- the events, the actions, the tokens -----------------------------------------------------------

EVENT_DOCS: dict[str, str] = {
    "On_Open": "A Panel is about to show.",
    "On_Close": "A Panel is about to hide.",
    "On_Visible": "A Panel has shown.",
    "On_Hidden": "A Panel has hidden.",
    "On_Focus": "The block took keyboard focus. Not raised yet.",
    "On_Unfocus": "The block lost keyboard focus. Not raised yet.",
    "On_Toggle": "A Panel was toggled.",
    "On_Click": "A click: the mouse, Space or Enter on a focused block, or assistive activation. "
    "A pointer event (this, On_Secondary_Click, On_Middle_Click, On_Scroll) gives a module's "
    "action event.rect: the block's (x, y, width, height) on the output, None inside a Popup.",
    "On_Secondary_Click": "A click with the secondary (right) button; event.button is "
    '"secondary". It does not run On_Click.',
    "On_Middle_Click": "A click with the middle button (a press and a release on the block); "
    'event.button is "middle". It does not run On_Click.',
    "On_Scroll": "One step of the mouse wheel over the block (the nearest block with the handler "
    "takes it); event.delta is +1 for a step down and -1 for a step up.",
    "On_Reorder": "The user moved a row of a Reorderable list: event.from_index and "
    "event.to_index (0 is the first row), event.count (the rows) and event.reason (pointer or "
    "keyboard). Nothing has moved: the module changes its own list, and the block is moved to "
    "match. A drag that is canceled raises nothing.",
    "On_Anim_Start": "A Panel's animation started.",
    "On_Anim_End": "A Panel's animation ended.",
    "On_Changed": "A control's value changed by the user: a toggle flipped (a click, or Space), "
    "an entry chosen (a click, or an arrow key), a slider moved (for each new value while the "
    "pointer moves, and for each key step). A TextField raises it for each change of its text. "
    "An Expander raises it when an opening or a closing has finished (event.value is whether it "
    "is open), whoever set the new state.",
    "On_Released": "A slider's press ended, once, with the final value; a key step (an arrow, "
    "Page Up or Down, Home or End) raises it at once after its On_Changed.",
    "On_Change": "Reserved: the old spelling of On_Changed.",
    "On_Submit": "Enter in a single-line TextField.",
    "On_Text_Commit": "Committed text in a TextField, such as an input-method composition.",
    "On_Key_Down": "A key went down in a TextField (event.key, event.ctrl, event.shift, "
    "event.alt, event.meta, event.repeat), before the field acts on it; the field acts whatever "
    "the handler does, and event.stop() keeps the surface above from hearing the key (a Panel's "
    "Escape). A Box or FlexBox that has the keyboard raises it too, for the keys of a control "
    "(Delete on a task, Menu on a tray item); event.rect is the block's rectangle.",
}

ACTION_DOCS: dict[str, str] = {
    "Show": "Shows the Panel or strip named by Target; Data is given to a Popup as caller.data.",
    "Hide": "Hides the Panel or strip named by Target.",
    "Toggle": "Shows the Panel or strip named by Target if it is hidden, else hides it.",
    "Close": "Closes the Popup that holds the block.",
    "Run": "Starts a program written in the file: Command is a list of words (the program first, "
    "then its arguments, run as they are with no shell and no expansion), Working_Directory an "
    "optional folder. It starts in its own scope like an application, with no output kept. A "
    "Popup with a button that runs it asks for a confirmation.",
    "Call": "Runs a module's @action: Target is Module.action, the other keys are its arguments.",
}

SYSTEM_TOKEN_DOCS: dict[str, str] = {
    "type.system.font_family": "The family of the desktop's UI font (the family of the Settings "
    "portal's font-name, without its style and size), for a Font_Family: $type.system.font_family. "
    "While the desktop names no font it holds the family the shell uses for text that sets none "
    "(the default, Roboto, which the shell's renderer bundles). A theme that sets this token "
    "itself keeps its own value over the desktop's.",
}

TOKEN_DOCS: dict[str, str] = {
    "color.surface": "The ground of bars and panels.",
    "color.surface_raised": "A surface above the ground: popups, buttons, tooltips.",
    "color.on_surface": "Text and icons on a surface.",
    "color.on_surface_muted": "Secondary text and icons on a surface, and a disabled state.",
    "color.primary": "The main color of controls: a filled slider, a checked toggle.",
    "color.on_primary": "Text and icons on the primary color.",
    "color.accent": "The accent color; DESKTOP follows the desktop's accent.",
    "color.error": "An error or a critical state.",
    "color.warning": "A warning or a low state.",
    "color.success": "A success state.",
    "color.outline": "Borders, dividers and tracks.",
    "color.inverse_surface": "The fill of a plain tooltip: the opposite of the surface (light on "
    "a dark desktop, dark on a light one).",
    "color.inverse_on_surface": "Text and icons on the inverse surface.",
    "color.scrim": "The color laid over what a modal surface covers.",
    "type.caption.font_size": "The size of caption type.",
    "type.caption.font_weight": "The weight of caption type.",
    "type.caption.line_height": "The line height of caption type.",
    "type.label.font_size": "The size of label type.",
    "type.label.font_weight": "The weight of label type.",
    "type.label.line_height": "The line height of label type.",
    "type.body.font_size": "The size of body type.",
    "type.body.font_weight": "The weight of body type.",
    "type.body.line_height": "The line height of body type.",
    "type.title.font_size": "The size of title type.",
    "type.title.font_weight": "The weight of title type.",
    "type.title.line_height": "The line height of title type.",
    "type.display.font_size": "The size of display type.",
    "type.display.font_weight": "The weight of display type.",
    "type.display.line_height": "The line height of display type.",
    "shape.none": "No rounding.",
    "shape.small": "Slightly rounded corners.",
    "shape.medium": "Rounded corners.",
    "shape.medium_large": "Between medium and large rounding: a rich tooltip or a card (12).",
    "shape.large": "Strongly rounded corners.",
    "shape.extra_large": "Very strongly rounded corners: a dialog (28).",
    "shape.full": "Fully rounded: a pill or a circle.",
    "space.step_1": "The smallest step of spacing.",
    "space.step_2": "A small step of spacing.",
    "space.step_3": "A step of spacing between small things.",
    "space.step_4": "A step of spacing inside controls.",
    "space.step_5": "A step of spacing between controls.",
    "space.step_6": "A step of spacing between groups.",
    "space.step_7": "A large step of spacing.",
    "space.step_8": "The largest step of spacing.",
    "space.focus_ring_width": "The width of the ring that shows keyboard focus (3).",
    "space.focus_ring_offset": "The gap between a block and its focus ring (2).",
    "density.control_height": "The height of a button, a text field, a switch row and an icon "
    "button: 40, 32 or 28 at the default, compact and dense levels.",
    "density.row_height": "The height of a one-line list or tree row: 40, 32 or 24.",
    "density.menu_item_height": "The height of a menu item: 40, 32 or 28.",
    "density.icon_size": "The painted size of an icon in an icon button, a menu item and an Icon "
    "with no Size: 24, 20 or 20.",
    "density.item_size": "The size of a tray item, a task button and a workspace button (the "
    "pointer target of a Bar item): 32, 24 or 24 (24 is the least a pointer target may be).",
    "density.item_icon_size": "The icon of a tray item and a task button: 20, 18 or 18.",
    "density.row_padding_x": "The side padding of a list row, a tree row and a menu item: 12, 8 "
    "or 4.",
    "density.icon_label_gap": "The gap between an icon and its label: 8, 8 or 4.",
    "density.field_padding": "The padding of a text field (left, top, right, bottom): [12, 12, 12, "
    "12], [8, 8, 8, 8] or [8, 6, 8, 6]. With the 16 px line of 14 px body text the field is 40, 32 "
    "or 28 high (the spec's 20 px line would take 10, 6 and 4).",
    "density.tree_indent": "The indent of one tree level: 20, 16 or 12.",
    "density.chevron_box": "The size of a tree's chevron box and a menu item's submenu arrow: "
    "24, 20 or 16.",
    "scrollbar.width": "The thickness of the scrollbar thumb: 8.",
    "scrollbar.hit_width": "The pointer-sensitive thickness of the scrollbar: 12.",
    "scrollbar.margin": "The space around the thumb: 2.",
    "scrollbar.min_length": "The shortest thumb: 32.",
    "scrollbar.gutter": "The space reserved for the scrollbar: 12.",
    "scrollbar.radius": "The corner radius of the thumb: 4.",
    "scrollbar.opacity": "The thumb's opacity at rest: 0.70.",
    "scrollbar.opacity_hover": "The thumb's opacity under the pointer: 0.80.",
    "scrollbar.opacity_drag": "The thumb's opacity while dragged: 1.00.",
    "scrollbar.wheel_notch": "The distance of one wheel notch: 40.",
    "scrollbar.key_line": "The distance of an arrow key in a scroll view: 40.",
    "scrollbar.page_fraction": "The share of the viewport a Page key moves: 0.9.",
    "elevation.reach": "How far the largest shadow reaches, in pixels.",
    "state.hover": "The opacity of the hover state layer (0.08): a Hover_Layer color is drawn at "
    "this alpha.",
    "state.focus": "The opacity of the keyboard-focus state layer (0.10).",
    "state.pressed": "The opacity of the pressed state layer (0.10).",
    "state.hover_ms": "The fade time of the hover layer, in milliseconds (15, ADR-0009).",
    "state.pressed_ms": "The fade time of the pressed layer (105).",
    "state.focus_ms": "The fade time of the focus layer (150).",
    "state.dragged": "The opacity of the dragged state layer (0.16); no block takes it yet.",
    "elevation.max": "The shadow list at 100% elevation; a smaller Elevation scales it.",
    "elevation.level_1": "The shadows of Elevation: LEVEL_1 (1 dp): a key and an ambient shadow.",
    "elevation.level_2": "The shadows of Elevation: LEVEL_2 (3 dp): a menu, a tooltip, a popup.",
    "elevation.level_3": "The shadows of Elevation: LEVEL_3 (6 dp): a dialog.",
    "elevation.level_4": "The shadows of Elevation: LEVEL_4 (8 dp).",
    "elevation.level_5": "The shadows of Elevation: LEVEL_5 (12 dp).",
    "motion.duration.short": "A short animation, in milliseconds.",
    "motion.duration.medium": "A medium animation, in milliseconds.",
    "motion.duration.long": "A long animation, in milliseconds.",
    "motion.caret_blink": "How long the text caret of a text field is on, then off, in "
    "milliseconds; 0 keeps it steady (so does reduced motion). 530 follows the Windows default.",
    "motion.easing.standard": "The standard curve.",
    "motion.easing.emphasized": "The emphasised curve.",
}

# settings.tdl: (section, key) -> line; the sections are "Settings" (the root) and its blocks
SETTINGS_DOCS: dict[tuple[str, str], str] = {
    ("Settings", "Main_Shell"): "The shell file to start, looked up in the Shells directories.",
    ("Settings", "Registry"): "The registry file that remembers UIDs and positions; an absolute "
    "path.",
    ("Settings", "Directories"): "Extra folders to search for each kind of file.",
    ("Settings", "Logging"): "Where and how the shell logs.",
    ("Settings", "Validation"): "Whether files are validated at load.",
    ("Settings", "Hot_Reload"): "Applies a saved file to the running shell.",
    ("Settings", "Reload_Debounce"): "How long files must be quiet before a reload, in "
    "milliseconds.",
    ("Settings", "Appearance"): "The theme and the stylesheets in use.",
    ("Settings", "Debug"): "Switches for finding a fault.",
    ("Settings", "Control"): "Whether the shell exports its control interface on the session bus "
    "(the tesserae-shell commands); a restart applies it.",
    ("Directories", "Shells"): "Folders searched for shell files.",
    ("Directories", "Modules"): "Folders searched for module files.",
    ("Directories", "Styles"): "Folders searched for style files.",
    ("Directories", "Themes"): "Folders searched for theme files.",
    ("Directories", "Stylesheets"): "Folders searched for stylesheet files.",
    ("Directories", "Icons"): "Folders searched for icon sets.",
    ("Logging", "Level"): "The least severe message that is logged.",
    ("Logging", "Directory"): "The folder of the log files; the default is logs in the config "
    "directory.",
    ("Logging", "Retention"): "How many days of log files are kept; leaving it out keeps them all.",
    ("Logging", "Format"): "TEXT for lines a person reads, JSON for lines a program reads.",
    ("Logging", "Diagnose"): "Adds the values of variables to a logged traceback.",
    ("Logging", "Console"): "Also logs to the terminal.",
    ("Logging", "Capture_Stderr"): "Routes the standard error stream into the log.",
    ("Validation", "Enabled"): "Whether files are checked against the schema at load.",
    ("Appearance", "Theme"): "The Name of the theme to use; the shell's Default theme when left "
    "out.",
    ("Appearance", "Stylesheets"): "The Name of a stylesheet or a list of them, lowest priority "
    "first. Left out, it is [Default], the shipped stylesheet; write [] for none (the text "
    "field and the list then have the engine's black text).",
    ("Appearance", "Follow_Desktop"): "Follows the desktop's color scheme, accent, contrast "
    "and reduced-motion settings.",
    ("Appearance", "Scheme"): "The color scheme: DEFAULT follows the desktop (the Settings "
    "portal), LIGHT or DARK always uses that one and ignores a change of the desktop's.",
    ("Appearance", "Primary_From_Accent"): "True sets the primary color (sliders, checked "
    "toggles) to the desktop's accent and its on-color to the better-contrasting of the theme's "
    "On_Primary and On_Surface. Off by default. No effect with Follow_Desktop false, with no "
    "desktop accent, in High_Contrast, or when your theme writes its own Primary.",
    ("Appearance", "Density"): "The density level of the shell's own sizes: DEFAULT (40 px "
    "controls), COMPACT (32 px, the default) or DENSE (28 px). A surface can set its own with "
    "Density. See Spacing and Density.",
    ("Settings", "KWin"): "What the shell does with KWin: its script and fullscreen hiding.",
    ("KWin", "Script"): "How the shell's KWin script runs: RUNTIME loads it into KWin when the "
    "shell starts and unloads it at stop, PERSISTENT leaves it to the one installed by "
    "tesserae-shell kwin script install, OFF loads nothing (no fullscreen hiding, no window list). "
    "A restart applies it.",
    ("KWin", "Hide_On_Fullscreen"): "Hides the shell's surfaces on an output while a fullscreen "
    "window is active there, and shows them again when it leaves. A restart applies it.",
    ("Debug", "Panel_Hide"): "How a Panel is hidden: KEEP leaves the surface mapped and draws "
    "nothing, CLOSE destroys the window.",
    ("Debug", "Frame_Join"): "How the join of a melded Panel animates: PARAM, SMIL, CONCAVE, "
    "SHADER or STRUCTURE. A restart applies it.",
    ("Debug", "Frame_Blend"): "How the Frame's ring is blended: LINEAR in linear light or SRGB. "
    "A restart applies it.",
    ("Debug", "Mode_Keyboard"): "The keyboard mode the surface that has the focus takes while the "
    "shell is in shortcut mode: EXCLUSIVE (the one way a layer surface takes the keyboard without "
    "a click) or ON_DEMAND (for a compositor that hands focus over after a global key). A "
    "restart applies it.",
    ("Debug", "User_Modules_In_Process"): "Keeps the Python of your own modules in the shell's "
    "process instead of a process each (the default, false): a module that hangs or crashes then "
    "freezes or ends the shell, and Event.stop() works. A restart applies it.",
    ("Settings", "Shortcuts"): 'The shell\'s global keys, one Name: "keys" entry for each action; '
    "a hot reload applies it.",
    ("Settings", "Global_Shortcuts"): "Whether the shell registers its keys with the desktop's "
    "shortcut service; false makes no call to it at all. A hot reload applies it.",
    ("Shortcuts", "Enter_Shortcut_Mode"): "The key that puts the shell in shortcut mode: the "
    "one global key of the mode, registered with the desktop.",
    ("Shortcuts", "Exit_Shortcut_Mode"): "The key that leaves shortcut mode. It acts inside the "
    "mode only (a key event on the surface that has the keyboard); it is not registered with the "
    "desktop.",
    ("Shortcuts", "Set_Shortcut_Mode"): "The key that turns shortcut mode on or off for the "
    "focused surface. It acts inside the mode only; it is not registered with the desktop.",
    (
        "Shortcuts",
        "Next_Focus",
    ): "The key that moves focus to the next surface in shortcut mode. It acts inside the mode "
    "only; it is not registered with the desktop.",
    ("Shortcuts", "Previous_Focus"): "The key that moves focus to the previous surface in "
    "shortcut mode. It acts inside the mode only; it is not registered with the desktop.",
}

# the forms of an entry of ``Shortcuts { }`` that are not a fixed key (the ``shortcuts`` section of
# the export): Toggle_<Name>, Show_<Name>, Hide_<Name> and a block that holds a handler
SHORTCUT_FORMS: dict[str, str] = {
    "Toggle": 'Toggle_<Name>: "keys" toggles the Panel, Bar or Frame called <Name>.',
    "Show": 'Show_<Name>: "keys" shows the Panel, Bar or Frame called <Name>.',
    "Hide": 'Hide_<Name>: "keys" hides the Panel, Bar or Frame called <Name>.',
    "Handler": '<Any_Name> { Keys: "keys", Action: ... } runs a handler of Events and Actions '
    "(Show, Hide, Toggle or Call, with its arguments) when the key is pressed; its name is what "
    "the desktop's shortcut settings show.",
}

# -- what each spec is, and an example that loads ---------------------------------------------

SPEC_NOTES: dict[str, str] = {
    "Shell": "The root block of a shell file: monitors.",
    "Monitor": "One monitor, chosen by Connector, Description or Index, and the surfaces on it.",
    "Imported_Shell": "The root block of a shell file made to be imported: surface blocks and "
    "Import lines, no Monitor. A Monitor's Children write Import: Top_Shell.tdl (one file or a "
    "list, a path relative to the file that writes it, inside the configuration folders), and "
    "the surfaces of the file come in at that position, on that Monitor. A file is imported once "
    "into a shell, because a Name is unique across it; imports nest, and a circle is an error.",
    "Bar": "A strip along a screen edge that reserves its space.",
    "Panel": "A surface placed by anchors or against a target; a launcher, an OSD, a dock. Width "
    "and Height size it, or Depth and Length with Meld: true.",
    "Popup": "A surface that opens from a block: a menu or a tooltip.",
    "Tooltip": "An inline Popup that is a tooltip, written inside a block or a module call.",
    "Frame": "A ring around the output, with strips along its sides that hold blocks.",
    "Edges": "The sides of a Frame that have a thickness of their own or are strips.",
    "Edge": "One side of a Frame: its thickness, padding and, with Children, a strip.",
    "Border": "A line around the Frame's opening or outside: a width and a color.",
    "Animation": "How a Panel comes and goes.",
    "Peek": "Makes a melded Panel rest as a tab that comes out when asked.",
    "Edge_Peek": "Makes a strip rest as a sliver that comes out when asked.",
    "Sides": "Named sides: Left, Top, Right and Bottom; a side left out is 0.",
    "Shadows": "A list of shadows, the first on top.",
    "Shadow": "One shadow: a color, an offset, a blur and a spread.",
    "Stylesheet": "The root block of a stylesheet file: rules.",
    "Rule": "One rule: a Selector and the style keys to apply to what it selects.",
    "Style": "The root block of a style file, or a module's inline Style: classes and per-type "
    "defaults.",
    "Classes": "The named classes of a style.",
    "Class": "One class: Kind names the block type it is for, and the style keys of that block "
    "follow.",
    "Module": "The root block of a module file: params and one layout.",
    "Params": "The params a module accepts.",
    "Manifest": "What the module says it needs and does, for the reader and for `check`: "
    "declared names, not enforced (the shell does not limit a module to them; a module is your "
    "own trusted code).",
    "Needs": "What the module needs from the system: Commands (programs, looked up on the path), "
    "Services (D-Bus names, `session:` or `system:` prefix, default session) and Compositor. "
    "`check` warns for each that is missing.",
    "Capabilities": "What the module says it does: Network, Process and the Files outside its own "
    "folder it reads or writes. `status` lists the names. A label, not a guarantee.",
    "Values": "The values the module sends (ctx.send), which the slots of its layout read by "
    "name: one block per value with a Type and a Description; a list or map may describe its keys "
    "in Fields.",
    "Events": "The events the module raises itself (ctx.emit): one block per event with a "
    "Description; a call binds one as On_ and its name.",
    "Receives": "Which block of the module's layout takes each event written on a call: "
    "Receives { On_Changed: Field }. An event it does not name goes to the root block.",
    "Param": "One param: its type and, optionally, its default.",
    "Box": "A plain container; its children are placed by their own keys.",
    "FlexBox": "A container that lays its children out in a row or a column.",
    "Text": "Text in one style.",
    "Rectangle": "A filled rectangle with an optional border and rounded corners.",
    "ScrollBox": "A clipped viewport that scrolls its one content child.",
    "Spacer": "Takes the free space between its siblings in a flex container.",
    "Terminal": "A terminal emulator running a shell in a grid of Cols by Rows cells.",
    "SVG": "An SVG image from a file or an icon set; it takes the Foreground color.",
    "Bitmap": "A raster image from a file.",
    "Circle": "A filled circle sized by its Diameter.",
    "Ring": "A circle drawn as a border only; Border_Width is its thickness.",
    "Path": "A vector path in SVG path syntax.",
    "Marquee": "A line of text that scrolls when it is wider than its box.",
    "TextField": "An editable text field, single line or multi-line.",
}

EXAMPLES: dict[str, str] = {
    "Shell": "Shell {\n    Monitor { Name: Main, Index: default, Children { } }\n}",
    "Monitor": "Monitor {\n    Name: Main\n    Index: default\n    Children {\n"
    "        Bar { Name: Top_Bar, Edge: TOP, Width: EXPAND, Height: 32 }\n    }\n}",
    "Imported_Shell": "Shell {\n"
    "    Bar { Name: Bottom_Bar, Edge: BOTTOM, Width: EXPAND, Height: 24 }\n"
    "    Import: More_Shell.tdl\n}",
    "Bar": "Bar {\n    Name: Top_Bar\n    Edge: TOP\n    Width: EXPAND\n    Height: 32\n"
    '    Style { Background: $color.surface }\n    Children { Text { Text: "Hello" } }\n}',
    "Panel": "Panel {\n    Name: Launcher\n    Anchor: [TOP, LEFT]\n    Inset: [8, 40, 0, 0]\n"
    "    Width: 320\n    Height: 400\n    Visible: false\n"
    '    Children { Text { Text: "Apps" } }\n}',
    "Popup": "Popup {\n    Name: Tray_Menu\n    Attach: BOTTOM\n    Alignment: START\n"
    '    Children { Text { Text: "Menu" } }\n}',
    "Frame": "Frame {\n    Name: Screen_Frame\n    Thickness: 8\n    Corner_Radius: 12\n"
    "    Style { Background: $color.surface }\n}",
    "Peek": "Peek { Size: 24, Enter_Delay: 150, Exit_Delay: 300, Trigger: HOVER }",
    "Animation": "Animation { Type: SLIDE, Duration: 200 }",
    "Border": 'Inner_Border { Width: 2, Color: "#ffffff22" }',
    "Box": "Box {\n    Width: 100\n    Height: 24\n"
    "    Style { Background: $color.surface_raised }\n}",
    "FlexBox": "FlexBox {\n    Flex: HORIZONTAL\n    Spacing: 8\n    Align_Items: CENTER\n"
    '    Children { Text { Text: "One" }, Text { Text: "Two" } }\n}',
    "Text": 'Text { Text: "Battery", Font_Size: 14 }',
    "Rectangle": "Rectangle { Width: 40, Height: 4, Fill: $color.primary, Corner_Radius: 2 }",
    "Spacer": "Spacer { }",
    "Terminal": "Terminal { Cols: 100, Rows: 24 }",
    "SVG": 'SVG { Icon: "mdi:account", Width: 16, Height: 16 }',
    "Circle": "Circle { Diameter: 12, Fill: $color.error }",
    "Ring": "Ring { Diameter: 12, Border_Width: 2, Border_Color: $color.primary }",
    "Marquee": 'Marquee { Text: "A long title", Width: 120, Speed: 30 }',
    "Rule": 'Rule { Selector: "Text", Foreground: $color.on_surface }',
    "Stylesheet": 'Stylesheet {\n    Rule { Selector: "Text", Foreground: $color.on_surface }\n}',
}

# -- defaults tre and the tables do not give -----------------------------------------------------
# key -> (default as TDL text, why it is authored). Only keys that set no tre property (the
# shell's own keys), whose default is the behavior of the binder when the key is absent; each is
# pinned by ``tests/test_schema_export.py`` against that behavior.

AUTHORED_DEFAULTS: dict[str, tuple[str, str]] = {
    "Easing": (
        "STANDARD",
        "no tre property; binder.motion.motion_of uses the STANDARD curve when none is written",
    ),
    "Toggles": (
        "false",
        "no tre property; binder.controls.kind_of makes a block a toggle only when it is true",
    ),
    "Selection_Mode": (
        "NONE",
        "no tre property; binder.controls.kind_of makes a block a list when it is SINGLE or "
        "MULTIPLE",
    ),
    "Slides": (
        "NONE",
        "no tre property; binder.controls.kind_of makes a block a slider only with HORIZONTAL "
        "or VERTICAL",
    ),
    "Reveals": (
        "NONE",
        "no tre property; binder.controls.kind_of makes a block an expander only with OPEN "
        "or CLOSED",
    ),
    "Menu_Item": (
        "false",
        "no tre property; binder.controls.kind_of makes a block a menu item only when it is true",
    ),
}

# -- theme tokens a form should offer first -------------------------------------------------------
# key -> token patterns: a group (``color``) or a group with ``*`` in its path
# (``type.*.font_size``); every pattern names a group and a token of the shipped Default theme and
# the key can read every token it matches (tested). A key of the ``color`` kind with no entry here
# is offered the ``color`` group.

PREFERRED_TOKENS: dict[str, tuple[str, ...]] = {
    "Corner_Radius": ("shape",),
    "Inner_Radius": ("shape",),
    "Spacing": ("space",),
    "Padding": ("space",),
    "Margin": ("space",),
    "Gap": ("space",),
    "Inset": ("space",),
    "Thickness": ("space",),
    "Duration": ("motion.duration.*",),
    "Font_Size": ("type.*.font_size",),
    "Font_Weight": ("type.*.font_weight",),
    "Line_Height": ("type.*.line_height",),
    "Shadows": ("elevation.max",),
}

# -- the shipped modules ----------------------------------------------------------------------

MODULE_NOTES: dict[str, str] = {
    "Calendar": "The month of the Clock's calendar: the content of the Popup the Clock opens.",
    "Applications": "The launcher: a text field over a list of the installed applications that "
    "narrows as you type; Down and Up move the selection, Enter or a click starts it, Escape "
    "clears the field and then hides the Panel. The shipped Panel Launcher holds it.",
    "Audio": "The default sound output: an icon for its kind and level, mute on a click, the "
    "volume on the wheel, an optional percent and slider, and a menu of outputs.",
    "Audio_Outputs": "The content of the Audio module's outputs Popup: one row per output.",
    "Badge": "A pill with a count, or a dot, in the error color.",
    "Battery": "The battery's charge as an icon and a number, with a tooltip; hides without one.",
    "Button": "A pressable control with an optional icon and text.",
    "Checkbox": "A box that is checked or not, with an optional text beside it.",
    "CPU": "The processor load as a meter: a label, a level cue and the busy share of all cores "
    "(37 %), sampled on a thread of its own; optionally with a thin bar.",
    "Memory": "The memory in use as a meter (what the kernel says is not available), sampled on a "
    "thread of its own; optionally with a thin bar.",
    "Disk": "The used share of the file system of a folder as a meter, sampled on a thread of its "
    "own; optionally with a thin bar.",
    "GPU": "How busy the graphics card is as a meter (AMD: gpu_busy_percent), sampled on a thread "
    "of its own; no value on a card without that file.",
    "Temperature": "One temperature as a meter: a sensor of the hardware monitor (hwmon, found by "
    "its name), in Celsius or Fahrenheit, with a level.",
    "Network_Speed": "The network speed as a meter: bytes a second received and sent, in the unit "
    "that fits (1.2 MB/s), from /proc/net/dev on a thread of its own; no level unless you set one.",
    "Meter_Face": "The look of the resource meters; it takes the values they send and "
    "is not used on its own.",
    "Clock": "The time, with a tooltip that shows the date and, with Calendar: true, a month "
    "calendar that a press opens.",
    "Expander": "A block that shows or hides its content with an animation.",
    "Icon": "An icon from an icon set or a file, sized by one number.",
    "Image": "A picture from a file, with a placeholder while it loads.",
    "Label": "A line of text in the theme's body type.",
    "List": "A list of entries of which one, or a set, can be chosen.",
    "Marquee_Text": "A line of text that scrolls when it is wider than its box.",
    "Media": "What a media player plays, with previous, play or pause and next buttons.",
    "Menu": "The content of a Popup: a column of menu items.",
    "MenuItem": "A row of a menu: text, an icon, a key hint, a rule or a submenu.",
    "Monitor": "One field of a JSON source: a label and a value read from a URL or a file by a "
    "JSON pointer, quiet when the source goes stale or offline; fields with one source share "
    "one request.",
    "Network": "How the machine is connected, as NetworkManager reports it.",
    "ProgressBar": "A bar that shows a value between a minimum and a maximum.",
    "Slider": "A control that sets a value between a minimum and a maximum by dragging.",
    "Task_Item": "One button of the Tasks row: an application's icon and a window's title.",
    "Workspace_Item": "One button of the Workspaces row: a desktop's number or name.",
    "Notes": "A quick note: a Bar button that opens a Popup with one editor, saved by itself to a "
    "plain-text file.",
    "Notes_Editor": "The content of the Notes Popup: an editor over a status line.",
    "Notification_Mirror": "A button with the unread count that opens a list of the desktop's "
    "notifications, read only (no Do Not Disturb: the shell does not own the notification "
    "service).",
    "Notification_Mirror_List": "The content of the Notification_Mirror Popup: the entries and "
    "their dismiss buttons.",
    "Power_Menu": "A button that opens a menu of session and power actions (lock, log out, "
    "suspend, hibernate, restart, shut down) that the machine can do, asking first for the ones "
    "that end the session or the machine.",
    "Power_Menu_List": "The content of the Power_Menu Popup: the actions, or the question of one.",
    "Tasks_Menu": "The content of the Tasks Popup: the menu of a button, or the question before "
    "all the windows of an application close.",
    "Screenshot": "A button that takes a screenshot through the desktop's screenshot portal, with "
    "an optional countdown, and saves it to a folder; a press while it counts or waits cancels.",
    "Quick_Settings": "One button for the state of the system (network, sound, battery) that "
    "opens a panel of switches (Wi-Fi, Bluetooth, Airplane mode, Night Light), a power profile "
    "choice and volume and brightness sliders.",
    "Quick_Settings_List": "The content of the Quick_Settings Popup: the switches, the profile "
    "choice and the sliders.",
    "Bluetooth": "A button for Bluetooth (BlueZ): its glyph shows off, blocked, on or connected "
    "(with a battery level); the popup switches the adapter and connects or disconnects paired "
    "devices. Absent, with no room, when there is no adapter.",
    "Bluetooth_List": "The content of the Bluetooth Popup: the switch, the paired devices and the "
    "settings button.",
    "Wifi_List": "A button for Wi-Fi (NetworkManager): the switch, the networks in range and a "
    "join of the saved ones. It never asks for or stores a password. Absent, with no room, when "
    "there is no Wi-Fi device.",
    "Wifi_List_Panel": "The content of the Wifi_List Popup: the switch, the networks and the "
    "settings button.",
    "Clipboard_History": "The recent plain text you copied, in a popup to copy back, pin, delete "
    "or clear. Text only; a flagged secret is never read or stored; memory only unless Persist.",
    "Clipboard_History_List": "The content of the Clipboard_History Popup: the Record switch, "
    "Clear and the entries.",
    "Keep_Awake": "A button that keeps the screen from blanking or locking and the machine from "
    "sleeping while it is on, optionally for a set time. Off at every start.",
    "Keyboard_Layout": "A button that shows the active keyboard layout as a short code and "
    "switches to the next one, or opens a list to choose one (KWin's keyboard layouts).",
    "Keyboard_Layout_List": "The content of the Keyboard_Layout Popup: the layouts to choose from.",
    "Peripherals": "The battery of wireless devices UPower knows (mouse, keyboard, headset, "
    "gamepad): the lowest one on the Bar, every one in a list when pressed.",
    "Peripherals_List": "The content of the Peripherals Popup: one row for each device.",
    "Processes": "A button that opens a popup of the busiest processes by CPU or memory, read "
    "from /proc, with an End button that asks first and then sends one SIGTERM to that PID.",
    "Processes_List": "The content of the Processes Popup: the rows, or the question before one "
    "is ended.",
    "Brightness": "A button for the screen brightness (PowerDevil): a sun icon in three steps, a "
    "wheel to step it and a popup with a slider. Never sets a level below Minimum.",
    "Brightness_Panel": "The content of the Brightness Popup: the slider and the percent.",
    "Audio_Mixer": "A button that opens a mixer: a volume row for each application playing sound "
    "(mute, move to another output), the input devices and the default output. Never logs a "
    "stream's title.",
    "Audio_Mixer_Panel": "The content of the Audio_Mixer Popup: the output, the streams and the "
    "inputs.",
    "Weather": "The weather of one place from Open-Meteo: a condition glyph and the temperature, "
    "and a popup with the details, the next 8 hours and the next 5 days. One HTTPS request to a "
    "fixed host, on a worker thread.",
    "Weather_List": "The content of the Weather Popup: the current values, the next hours and "
    "days, and the attribution.",
    "Run_Button": "A button that runs a command written in the file (one string, run with no "
    "shell) and shows how it went: running, done or failed; optionally it asks first.",
    "Stopwatch": "A stopwatch: the elapsed time as text; a press starts, pauses and resumes it.",
    "Timer": "A countdown timer: the time left as text; a press starts, pauses and resumes it; at "
    "zero it announces and can send a desktop notification.",
    "Tasks": "The open windows as a row of buttons, from the shell's KWin script; a click "
    "activates, minimizes or closes a window.",
    "TextBox": "Several lines of text that can wrap, be cut and be selected.",
    "TextEditor": "A multi-line text field.",
    "TextInput": "A single-line text field.",
    "Toggle": "A switch that is on or off.",
    "Tray": "The system tray: one icon per StatusNotifier application, with its tooltip, clicks "
    "and menu; the shell is a second tray host beside Plasma's.",
    "Tray_Item": "One icon of the Tray, with a tooltip.",
    "Tray_Menu": "The content of the Popups that draw a tray item's menu, one level of it.",
    "Brightness_OSD": "The screen brightness on-screen display: an icon, a bar and the percent "
    "for a "
    "moment when KDE's power management reports a new brightness; it goes in a click-through "
    "Panel.",
    "Mic_OSD": "The microphone on-screen display: a microphone icon and Microphone muted or "
    "Microphone on for a moment when the default input's mute changes; it goes in a "
    "click-through Panel.",
    "Layout_OSD": "The keyboard layout on-screen display: the short and the long name of the "
    "layout for a moment when the active layout changes; it goes in a click-through Panel.",
    "Lock_Keys_OSD": "The Caps Lock and Num Lock on-screen display: Caps Lock on or off, Num "
    "Lock on or off for a moment when a lock key changes (read from the keyboards' LED files by "
    "polling); it goes in a click-through Panel.",
    "Media_OSD": "The media player on-screen display: the state (Playing, Paused, Stopped) with "
    "the title, the artist and the player's name for a moment when the player the Media module "
    "would show starts, pauses, stops or changes track (MPRIS events, no polling); it goes in a "
    "click-through Panel.",
    "Volume_OSD": "The volume on-screen display: the output, a bar and the percent (or Muted) for "
    "a moment when the default output's volume or mute changes; it goes in a click-through "
    "Panel.",
    "Workspaces": "The virtual desktops as buttons: the current one is marked, a click switches.",
}

# (module, param) -> one line
PARAM_DOCS: dict[tuple[str, str], str] = {
    ("CPU", "Label"): "The name shown before the value; empty shows the value alone.",
    ("CPU", "Display"): "TEXT shows a level cue, the label and the value; BAR adds a thin bar.",
    ("CPU", "Warn_At"): "The level WARNING starts at this value (in percent) and goes up.",
    ("CPU", "Critical_At"): "The level CRITICAL starts at this value (in percent) and goes up.",
    ("CPU", "Interval"): "Seconds between two readings (at least 0.5, default 2).",
    ("Memory", "Label"): "The name shown before the value; empty shows the value alone.",
    ("Memory", "Display"): "TEXT shows a level cue, the label and the value; BAR adds a thin bar.",
    ("Memory", "Warn_At"): "The level WARNING starts at this value (in percent) and goes up.",
    ("Memory", "Critical_At"): "The level CRITICAL starts at this value (in percent) and goes up.",
    ("Memory", "Interval"): "Seconds between two readings (at least 0.5, default 2).",
    ("Disk", "Label"): "The name shown before the value; empty shows the value alone.",
    ("Disk", "Display"): "TEXT shows a level cue, the label and the value; BAR adds a thin bar.",
    ("Disk", "Warn_At"): "The level WARNING starts at this value (in percent) and goes up.",
    ("Disk", "Critical_At"): "The level CRITICAL starts at this value (in percent) and goes up.",
    ("Disk", "Interval"): "Seconds between two readings (at least 0.5, default 2).",
    ("Disk", "Mount"): "The folder whose file system is measured (default /).",
    ("GPU", "Label"): "The name shown before the value; empty shows the value alone.",
    ("GPU", "Display"): "TEXT shows a level cue, the label and the value; BAR adds a thin bar.",
    ("GPU", "Card"): "The card's name (card1); empty is the first card with a gpu_busy_percent "
    "file.",
    ("GPU", "Metric"): "BUSY, the only metric.",
    ("GPU", "Warn_At"): "The level WARNING starts at this value (in percent) and goes up.",
    ("GPU", "Critical_At"): "The level CRITICAL starts at this value (in percent) and goes up.",
    ("GPU", "Interval"): "Seconds between two readings (at least 0.5, default 2).",
    ("Temperature", "Label"): "The name shown before the value; empty shows the value alone.",
    ("Temperature", "Display"): "TEXT shows a level cue, the label and the value; BAR adds a thin "
    "bar.",
    ("Temperature", "Sensor"): "The name of the hwmon chip (k10temp, coretemp, nvme...); empty "
    "takes k10temp, then coretemp, then the first chip with the channel.",
    ("Temperature", "Channel"): "The N of the tempN_input file (default 1).",
    ("Temperature", "Unit"): "C or F; the levels and the bar are in this unit.",
    ("Temperature", "Warn_At"): "The level WARNING starts at this temperature (default 75 "
    "Celsius, 167 Fahrenheit).",
    ("Temperature", "Critical_At"): "The level CRITICAL starts at this temperature (default 90 "
    "Celsius, 194 Fahrenheit).",
    ("Temperature", "Min"): "The low end of the bar (default 0 Celsius, 32 Fahrenheit).",
    ("Temperature", "Max"): "The high end of the bar (default 110 Celsius, 230 Fahrenheit).",
    ("Temperature", "Interval"): "Seconds between two readings (at least 0.5, default 2).",
    ("Network_Speed", "Label"): "The name shown before the value; empty shows the value alone.",
    ("Network_Speed", "Display"): "TEXT shows a level cue, the label and the value; BAR adds a "
    "thin bar.",
    ("Network_Speed", "Interface"): "The interface to count; empty is every physical one (not lo, "
    "bridges or tunnels).",
    ("Network_Speed", "Direction"): "DOWN (received), UP (sent) or BOTH; the larger fills the bar.",
    ("Network_Speed", "Max"): "The speed, in bytes a second, at which a bar is full (default "
    "100 MB/s).",
    (
        "Network_Speed",
        "Warn_At",
    ): "The level WARNING starts at this speed (bytes a second); 0 and 0 mean no level.",
    ("Network_Speed", "Critical_At"): "The level CRITICAL starts at this speed (bytes a second); "
    "0 and 0 mean no level.",
    ("Network_Speed", "Interval"): "Seconds between two readings (at least 0.5, default 2).",
    ("Meter_Face", "Caption"): "The label text.",
    ("Meter_Face", "Display"): "TEXT or BAR.",
    ("Meter_Face", "Value_Text"): "The value as shown (37 %, or an en dash).",
    ("Meter_Face", "Fill"): "How full the bar is, 0 to 1.",
    ("Meter_Face", "Level"): "OK, WARNING, CRITICAL or UNKNOWN.",
    ("Meter_Face", "Warn_Mark"): "Where the warning tick sits on the bar, 0 to 1, or -1 for none.",
    (
        "Meter_Face",
        "Critical_Mark",
    ): "Where the critical tick sits on the bar, 0 to 1, or -1 for none.",
    ("Meter_Face", "Spoken"): "The accessible name of the meter.",
    ("Meter_Face", "Hover"): "The tooltip text, also the accessible description.",
    ("Monitor", "Source"): "A URL (http or https, GET only, no redirect) or the path of a JSON "
    "file; written in your file only (tesserae-shell check lists it).",
    ("Monitor", "Source_Path"): "A JSON pointer into the document, for example /cpu/percent.",
    ("Monitor", "Label"): "The name shown before the value; empty shows the value alone.",
    ("Monitor", "Unit"): "Shown after the value, for example % or MB.",
    ("Monitor", "Format"): "AUTO writes a number, a true or false and a string as they are; AGE "
    "shows a Unix time as its age (12 min ago); DURATION shows seconds as 3 d 4 h.",
    ("Monitor", "Divisor"): "A number is divided by this before it is written.",
    ("Monitor", "Decimals"): "Places after the point; -1 is none for a whole number, else one.",
    ("Monitor", "True_Text"): "What a JSON true is shown as.",
    ("Monitor", "False_Text"): "What a JSON false is shown as.",
    ("Monitor", "Interval"): "Seconds between two requests of the source (at least 1).",
    ("Monitor", "Stale_After_Ms"): "Milliseconds after which the last read value is stale; 0 is "
    "never.",
    ("Clock", "Calendar"): "A press on the clock opens a calendar of the month (the Popup "
    "Clock_Calendar).",
    ("Clock", "Week_Start"): "The first day of the calendar's week: AUTO (by the locale), "
    "MONDAY, SUNDAY or SATURDAY.",
    ("Clock", "Show_Week_Numbers"): "A column with the number of each week in the calendar.",
    ("Notes", "Title"): "The accessible name of the button and of the Popup.",
    ("Notes", "Icon"): "The icon of the button.",
    ("Notes", "Placeholder"): "The text shown while the editor is empty.",
    ("Notes", "Autosave_Ms"): "Milliseconds of quiet after the last change before the file is "
    "written.",
    ("Notes", "Max_Length"): "The most characters the editor takes; 0 is no limit.",
    ("Notification_Mirror", "Max_Entries"): "The most entries kept, 1 to 500; older ones drop.",
    ("Notification_Mirror", "Show_Body"): "False keeps only the app and the summary: the body is "
    "not stored or shown.",
    ("Notification_Mirror", "Ignore_Apps"): "App names as the sender writes them, comma "
    "separated, matched exactly; their notifications are not listed or counted.",
    ("Notification_Mirror", "Icon"): "The icon of the button.",
    ("Power_Menu", "Actions"): "The actions and their order, comma separated: Lock, Log_Out, "
    "Suspend, Hibernate, Restart, Shut_Down, and Reboot_To_Firmware (not in the default: add it "
    "by name; it always asks first). One the machine cannot do (logind says so) is left out.",
    ("Power_Menu", "Confirm"): "The actions that ask first, comma separated.",
    ("Power_Menu", "Confirm_Timeout"): "Seconds before a question goes back to the list, 0 to "
    "120; 0 is never.",
    ("Power_Menu", "Icon"): "The icon of the button.",
    ("Screenshot", "Mode"): "FULL, WINDOW or REGION: what the tooltip says the button captures "
    "(the portal's own dialog picks the target for now).",
    ("Screenshot", "Delay"): "Seconds to count down before the portal is called, 0 to 60.",
    ("Screenshot", "Copy_To_Clipboard"): "Put the image on the clipboard as image/png (needs the "
    "engine's clipboard; the file is saved either way unless Save is off).",
    ("Screenshot", "Save"): "Write a file; with both this and Copy_To_Clipboard false the file "
    "is written anyway.",
    ("Screenshot", "Folder"): "The folder for the files; empty is Screenshots in the Pictures "
    "folder.",
    ("Screenshot", "Icon"): "The icon of the button.",
    ("Quick_Settings", "Tiles"): "The switches of the panel, in order, comma separated: Wifi, "
    "Bluetooth, Power_Profile, Airplane, Night_Light. One whose service is absent is not shown.",
    ("Quick_Settings", "Sliders"): "The sliders of the panel, in order, comma separated: Volume, "
    "Brightness.",
    ("Quick_Settings", "Icon"): "An icon for the button; empty shows the status cluster.",
    ("Bluetooth", "Show_Battery"): "Show the battery level of connected devices; false does not "
    "read the battery at all.",
    ("Bluetooth", "Show_Unnamed"): "List paired devices that have no name.",
    ("Bluetooth", "Icon"): "The glyph of the On state; the other states keep their own.",
    ("Bluetooth", "Settings_App"): "The desktop entry the settings button starts; empty is no "
    "button.",
    ("Wifi_List", "Icon"): "The glyph of the button; empty follows the connection.",
    (
        "Wifi_List",
        "Max_Networks",
    ): "How many networks the list shows, 1 to 100, the strongest first.",
    ("Wifi_List", "Show_Unknown"): "List networks that are not saved (shown, not joinable); false "
    "hides them.",
    ("Wifi_List", "Settings_App"): "The desktop entry the settings button starts; empty is no "
    "button.",
    ("Clipboard_History", "Max_Entries"): "How many entries are kept, 1 to 100.",
    ("Clipboard_History", "Max_Size"): "The longest text kept, in characters, 1 to 100000; "
    "a longer one is cut.",
    ("Clipboard_History", "Persist"): "Keep the history in a file with mode 600 across restarts; "
    "off is memory only.",
    ("Clipboard_History", "Ignore_Apps"): "Reserved: the clipboard names no source application.",
    ("Clipboard_History", "Icon"): "The glyph of the button.",
    ("Keep_Awake", "Mode"): "What to keep awake: Screen, Sleep or Both.",
    ("Keep_Awake", "Duration"): "Minutes until it turns itself off, 1 to 1440; 0 is until "
    "turned off.",
    ("Keep_Awake", "Icon_Off"): "The glyph while off.",
    ("Keep_Awake", "Icon_On"): "The glyph while on.",
    ("Keep_Awake", "Show_Remaining"): "Show the time left next to the glyph while timed.",
    ("Keep_Awake", "Announce"): "Say a change aloud, politely; a failure is always said.",
    ("Peripherals", "Only_Low"): "Show a device only while its charge is at or below Threshold "
    "(or UPower warns).",
    ("Peripherals", "Threshold"): "The percent at or below which a device is low, 1 to 99.",
    ("Peripherals", "Hide_Charging"): "Hide a device that is charging or full (UPower has no "
    "wired property).",
    ("Peripherals", "Show_Percent"): "The number next to the icon.",
    ("Peripherals", "Announce"): "Say a device becoming low aloud, politely.",
    ("Processes", "Count"): "How many processes are listed, 1 to 20.",
    ("Processes", "Sort"): "CPU or Memory: what the list is ordered by.",
    ("Processes", "Show_Cpu"): "The CPU share column.",
    ("Processes", "Show_Header"): "The header line, with a mark on the column the list is "
    "ordered by.",
    ("Processes", "Scope"): "User lists your own processes; All lists every user's (End is "
    "offered on yours only).",
    ("Processes", "Icon"): "The glyph of the button.",
    ("Processes", "Confirm_Timeout"): "Seconds before the question goes back to the list; 0 is "
    "never.",
    ("Keyboard_Layout", "Case"): "Upper, Lower or Keep: the case of the short code.",
    ("Keyboard_Layout", "Show_Variant"): "Add the variant to the code.",
    ("Keyboard_Layout", "Menu"): "A press opens a list of the layouts instead of switching to "
    "the next.",
    ("Keyboard_Layout", "Scroll"): "The wheel over the button switches the layout.",
    ("Keyboard_Layout", "Hide_When_Single"): "Hide the module when there is only one layout.",
    ("Keyboard_Layout", "Announce"): "Say a layout change aloud, politely; a failure is always "
    "said.",
    ("Brightness", "Show_Percent"): "The number next to the icon.",
    ("Brightness", "Slider"): "A press opens a popup with a slider.",
    ("Brightness", "Step"): "Percent per wheel step, 1 to 25.",
    ("Brightness", "Minimum"): "The lowest level the module sets, 0 to 50 percent; 0 turns the "
    "not-fully-dark guard off.",
    ("Brightness", "Silent"): "Use setBrightnessSilent so Plasma's own OSD stays quiet.",
    ("Brightness", "Fallback"): "Reserved: use logind when PowerDevil is absent (not built yet).",
    ("Brightness", "Icon"): "A glyph instead of the three suns; empty keeps them.",
    ("Brightness", "Announce"): "Say the level aloud, politely, at most once a second.",
    ("Audio_Mixer", "Icon"): "The glyph of the button.",
    ("Audio_Mixer", "Show_Media"): "Show each stream's own name (a track or page title) under the "
    "application's name.",
    ("Audio_Mixer", "Show_Inputs"): "The inputs section of the popup.",
    ("Audio_Mixer", "Show_Count"): "A number of playing streams next to the button (follows the "
    "streams while on).",
    ("Audio_Mixer", "Step"): "Percent per key or wheel step on a slider, 1 to 25.",
    ("Audio_Mixer", "Announce"): "Say a stream starting or stopping aloud, politely, at most once "
    "a second.",
    ("Weather", "Latitude"): "Degrees, -90 to 90; the place is never looked up.",
    ("Weather", "Longitude"): "Degrees, -180 to 180.",
    ("Weather", "Place"): "The name shown; it is never sent.",
    ("Weather", "Units"): "METRIC (°C, km/h) or IMPERIAL (°F, mph).",
    ("Weather", "Provider"): "OPEN_METEO, the only provider.",
    ("Weather", "Refresh_Minutes"): "Minutes between requests, at least 10.",
    ("Weather", "Show_Text"): "Show the temperature next to the glyph.",
    ("Weather", "Icon"): "The glyph while loading and with no location.",
    ("Run_Button", "Label"): "The text of the button.",
    ("Run_Button", "Command"): "The program and its arguments as one string, split by quoting "
    '("backup-home --quiet") and run with no shell: no variable, no ~, no pipe.',
    ("Run_Button", "Confirm"): "Asks first: the press shows Confirm_Text with Run and Cancel.",
    ("Run_Button", "Confirm_Text"): "The question that Confirm asks.",
    ("Stopwatch", "Label"): "A name for the tooltip and the screen reader.",
    ("Stopwatch", "Auto_Start"): "Starts counting when the shell starts.",
    ("Timer", "Label"): "A name for the tooltip, the screen reader and the notification.",
    ("Timer", "Duration"): "The countdown in seconds, 1 to 359999; a change applies on the next "
    "reset, never to a running Timer.",
    ("Timer", "Notify"): "Sends a desktop notification when the Timer reaches zero.",
    ("Timer", "Auto_Start"): "Starts counting down when the shell starts.",
    ("Audio", "show_percent"): "Shows the volume as a number next to the icon.",
    ("Audio", "announce"): "Says aloud, politely, mute and unmute and a new volume once it has "
    "settled (off by default).",
    ("Audio", "show_slider"): "Shows a volume slider.",
    ("Audio", "show_mic"): "Shows a microphone mark while the default input is muted.",
    ("Audio", "step"): "The percent one wheel step changes the volume by.",
    ("Brightness_OSD", "duration"): "Milliseconds the Panel stays after the last change of the "
    "brightness (more than 0, at most 60000).",
    ("Mic_OSD", "duration"): "Milliseconds the Panel stays after the last change of the "
    "microphone's mute (more than 0, at most 60000).",
    ("Layout_OSD", "duration"): "Milliseconds the Panel stays after the last change of the "
    "layout (more than 0, at most 60000).",
    ("Layout_OSD", "show_variant"): "Writes the layout's variant after its short name (US-intl).",
    ("Lock_Keys_OSD", "duration"): "Milliseconds the Panel stays after the last change of a "
    "lock key (more than 0, at most 60000).",
    ("Lock_Keys_OSD", "interval"): "Milliseconds between two reads of the keyboards' LED files "
    "while the module is used (100 to 2000); the smallest of the uses counts.",
    ("Lock_Keys_OSD", "keys"): "The keys that show a card, comma separated: Caps, Num.",
    ("Media_OSD", "duration"): "Milliseconds the Panel stays after the last change of the "
    "player's state or track (more than 0, at most 60000).",
    ("Media_OSD", "show_track"): "Shows the title and the artist; off shows only the state and the "
    "player's name (the setting for a shared screen).",
    (
        "Media_OSD",
        "show_art",
    ): "Shows the cover (a file:// address whose file exists; a web address is never fetched).",
    ("Volume_OSD", "duration"): "Milliseconds the Panel stays after the last change of the volume "
    "or mute (more than 0, at most 60000).",
    ("Volume_OSD", "show_name"): "Shows the output's name above the bar.",
    ("Badge", "Count"): "The number shown; 0 shows nothing unless Show_Zero is true.",
    ("Badge", "Show_Zero"): "Shows the badge for a count of 0.",
    ("Badge", "Max"): "The largest number shown; above it the badge reads that number and a plus.",
    ("Badge", "Dot"): "Shows a dot with no number.",
    ("Battery", "show_percent"): "Shows the charge as a number next to the icon.",
    ("Button", "Text"): "The words on the button.",
    ("Button", "Icon"): "An icon name such as mdi:home, or a file path, shown beside the text.",
    ("Button", "Icon_Position"): "Where the icon sits: START (before the text) or END (after it).",
    ("Button", "Label"): "The name assistive technology reads aloud; the text when it is empty.",
    ("Button", "Expandable"): "True when the button controls an Expander: it then carries the "
    "accessibility state expanded, with the value of Expanded.",
    ("Button", "Expanded"): "Whether the Expander the button controls is open; read only when "
    "Expandable is true.",
    ("Checkbox", "Checked"): "Whether the box is checked; set from outside.",
    ("Checkbox", "Text"): "A label beside the box; a click on it flips the checkbox too.",
    ("Checkbox", "Label"): "The name assistive technology reads aloud; the text when it is empty.",
    ("Clock", "format"): "A strftime pattern; empty is chosen by hour_cycle.",
    ("Clock", "locale"): "A locale name such as de_DE for month and day names; empty is the "
    "process's own. The system must have it; a missing one is warned about and ignored.",
    ("Clock", "hour_cycle"): "desktop, 12 or 24. desktop is 12 hours when the time format of the "
    "locale (the locale param, else LC_ALL, LC_TIME or LANG) counts to 12, as en_US does, and "
    "24 otherwise or when no locale is set.",
    ("Clock", "timezone"): "An IANA zone such as Europe/Berlin; empty is the local zone.",
    ("Clock", "tooltip_format"): "A strftime pattern for the text of the tooltip the pointer "
    "opens on the clock.",
    ("Expander", "Expanded"): "Whether the content is shown; set from outside.",
    ("Expander", "Direction"): "The edge the content grows from: DOWN, UP, LEFT or RIGHT.",
    ("Expander", "Duration"): "The animation time in milliseconds; -1 takes the theme's.",
    ("Expander", "Content_Fade"): "Whether the content's opacity follows the animation.",
    ("Icon", "Icon"): "An icon name such as mdi:account, or a file path relative to the file.",
    ("Icon", "Size"): "The width and the height, in pixels.",
    ("Image", "Source"): "The file to show, relative to the file that names it.",
    ("Image", "Fit"): "How the picture fits its box: CONTAIN, COVER, FILL or NONE.",
    ("Image", "Placeholder"): "A color or an icon shown while the picture loads or fails.",
    ("Label", "Text"): "The words.",
    ("List", "Selected"): "The Key of the chosen entry, set from outside; empty is none. With "
    "MULTIPLE, the Keys of the chosen entries joined by a comma (a Key has no comma).",
    ("List", "Selection"): "SINGLE lets one entry be chosen; MULTIPLE lets a set be chosen; NONE "
    "does not.",
    ("List", "Label"): "The name assistive technology reads aloud for the list.",
    ("List", "Empty"): "The text the list shows when it has no entries and Count is 0.",
    ("List", "Count"): "How many entries the caller puts in the list; -1, the default, is "
    "unknown, so no empty text shows.",
    ("Marquee_Text", "Text"): "The words; they scroll when wider than the box.",
    ("Marquee_Text", "Speed"): "How fast the text scrolls, in pixels a second.",
    ("Marquee_Text", "Pause"): "How long the text waits at each end, in milliseconds.",
    ("Marquee_Text", "Direction"): "The way the text moves: LEFT or RIGHT.",
    ("Marquee_Text", "Loop"): "RESTART jumps back to the start; BOUNCE scrolls back.",
    (
        "Marquee_Text",
        "tooltip",
    ): "False turns off the tooltip with the whole cut text: write it when "
    "the Marquee is inside a control that has its own tooltip.",
    ("Media", "show_art"): "Shows the artwork, 24 px (a file:// URL of the player's; a "
    "placeholder icon otherwise).",
    ("Media", "show_title"): "Shows the title, scrolling when it is wider than max_width.",
    ("Media", "show_controls"): "Shows the previous, play or pause and next buttons.",
    ("Media", "show_position"): "Shows the seek slider; it turns on the one-second tick while "
    "the player plays.",
    ("Media", "max_width"): "The title's width in pixels.",
    ("Media", "announce"): "Says aloud, politely, a new track after one that was shown (off by "
    "default).",
    ("Menu", "Label"): "The name assistive technology reads aloud for the menu.",
    ("MenuItem", "Text"): "The words of the row.",
    ("MenuItem", "Icon"): "An icon name or a file path shown before the text.",
    ("MenuItem", "Shortcut_Text"): "A key hint shown at the end of the row; display only.",
    ("MenuItem", "Separator"): "Makes the row a rule between groups; it takes no events.",
    ("MenuItem", "Submenu"): "The Name of the Popup that opens beside the row as its submenu; "
    "empty has none.",
    ("MenuItem", "Label"): "The name assistive technology reads aloud; the text when it is empty.",
    ("MenuItem", "Id"): "A text the row carries for the code that built the menu; shown nowhere. "
    "A submenu reads it as caller.use.params.Id.",
    ("Network", "show_name"): "Shows the connection's name (or the Wi-Fi network's) next to the "
    "icon.",
    ("Network", "show_vpn"): "Shows a second icon while a VPN is up.",
    ("ProgressBar", "Value"): "The progress, between Min and Max.",
    ("ProgressBar", "Min"): "The value at which the bar is empty.",
    ("ProgressBar", "Max"): "The value at which the bar is full.",
    ("Slider", "Value"): "The value, set from outside.",
    ("Slider", "Min"): "The least value.",
    ("Slider", "Max"): "The greatest value.",
    ("Slider", "Step"): "The increment; a drag snaps to it.",
    ("Slider", "Orientation"): "The direction: HORIZONTAL or VERTICAL.",
    ("Slider", "Label"): "The name assistive technology reads aloud for the slider.",
    ("Slider", "Value_Text"): "The value in words for assistive technology ('45 percent'); without "
    "one it reads the number.",
    ("TextBox", "Text"): "The words.",
    ("TextBox", "Wrap"): "WORD wraps at word ends; NONE keeps the lines as written.",
    ("TextBox", "Max_Lines"): "Cuts the text after this many lines; 0 is no limit.",
    ("TextBox", "Selectable"): "Lets the user select the text.",
    ("TextEditor", "Text"): "The value, set from outside; edits come out through On_Changed.",
    ("TextEditor", "Placeholder"): "The text shown while the editor is empty.",
    ("TextEditor", "Label"): "The name assistive technology reads aloud for the editor; without "
    "one it is the Placeholder.",
    ("TextEditor", "Read_Only"): "The text can be selected and copied but not changed.",
    ("TextEditor", "Max_Length"): "The most characters the editor takes; 0 is no limit.",
    ("TextEditor", "Wrap"): "WORD wraps at the width by word; NONE does not wrap and scrolls "
    "sideways.",
    ("TextEditor", "Lines"): "The height in lines, when the height is AUTO.",
    ("TextEditor", "Enabled"): "False disables the editor.",
    ("TextEditor", "Width"): "The width in pixels.",
    ("TextInput", "Text"): "The value, set from outside; edits come out through On_Changed.",
    ("TextInput", "Placeholder"): "The text shown while the field is empty.",
    ("TextInput", "Label"): "The name assistive technology reads aloud for the field; without one "
    "it is the Placeholder.",
    ("TextInput", "Read_Only"): "The text can be selected and copied but not changed.",
    ("TextInput", "Max_Length"): "The most characters the field takes; 0 is no limit.",
    ("TextInput", "Password"): "Shows dots instead of the text and blocks copy and cut.",
    ("TextInput", "Helper"): "A line of help under the field; the error replaces it.",
    ("TextInput", "Error"): "A refusal message under the field, with an alert icon, in the error "
    "color. It marks the field invalid and is its accessible description. Empty: none.",
    ("TextInput", "Active_Descendant"): "The Name of a List called in the same layout: a screen "
    "reader reads that List's chosen entry as the current item of the field while the keyboard "
    "stays in it. Empty: none.",
    ("TextInput", "Enabled"): "False disables the field.",
    ("TextInput", "Width"): "The width in pixels.",
    ("Task_Item", "icon"): "The icon: an SVG document or pixels the shell holds (Tasks sends it).",
    ("Task_Item", "title"): "The window's title, scrolled when it is longer than the button.",
    ("Task_Item", "label"): "The name assistive technology reads aloud: the title and the "
    "application, with the state in words.",
    ("Task_Item", "show_title"): "Shows the title beside the icon.",
    ("Task_Item", "max_width"): "The button's width when it shows a title, in pixels.",
    ("Task_Item", "icon_size"): "The icon's size in pixels; 0 is the density level's.",
    ("Task_Item", "active"): "The window is the active one: the block takes the :selected look.",
    ("Task_Item", "minimized"): "The window is minimized: the button is drawn dimmed.",
    ("Workspace_Item", "face"): "The text of the button: the desktop's number or its name.",
    ("Workspace_Item", "label"): "The name assistive technology reads aloud and the tooltip text.",
    (
        "Workspace_Item",
        "current",
    ): "The desktop is the current one: the block takes the :selected look.",
    ("Task_Item", "attention"): "The window wants attention: a small mark in the warning color.",
    ("Applications", "max_results"): "The most rows shown; Page Down and Page Up move by them.",
    ("Applications", "show_comment"): "Shows the generic name, else the comment, under each name.",
    ("Applications", "icon_size"): "The size of each application icon in pixels.",
    ("Applications", "placeholder"): "The hint the empty text field shows.",
    ("Applications", "providers"): "The result providers that are on, comma separated: "
    "Applications, Pinned, Actions, Calculator, Command, Web, Emoji, Files and Categories.",
    ("Applications", "pinned"): "Desktop entry ids shown first on an empty query, in this order "
    "(needs the Pinned provider).",
    ("Applications", "web_engines"): "Web search engines for the Web provider, comma separated "
    "keyword=https URL with {q}; empty is no engine, so no row.",
    ("Applications", "calc_digits"): "The significant digits of a calculator result, 6 to 15.",
    ("Applications", "recents_count"): "How many recently started applications an empty query "
    "lists after the pinned ones, 0 to 20; 0 turns recents off (nothing is shown or kept).",
    ("Applications", "recents_emoji"): "Remembers the emoji you choose and lists them for a lone "
    "colon (the Emoji provider must be on). Off by default.",
    ("Applications", "files_dirs"): "The folders the Files provider reads (a query that starts "
    "with a slash), comma separated, absolute or from ~/; empty is none, so no row. Only names "
    "are read, never contents.",
    ("Applications", "files_depth"): "Folder levels the Files walk goes below each listed folder, "
    "1 to 6.",
    ("Applications", "files_hidden"): "Includes names that start with a dot in the Files list.",
    ("Applications", "files_scan_max"): "The most names one Files walk reads, 1000 to 200000; the "
    "walk also stops after 1.5 seconds.",
    ("Applications", "layout"): "How the application rows are drawn: LIST or GRID.",
    ("Applications", "grid_columns"): "Cells to a row with layout GRID, 2 to 8.",
    ("Tasks", "show_title"): "Shows each window's title beside its icon.",
    ("Tasks", "max_width"): "The widest a button gets, in pixels.",
    ("Tasks", "icon_size"): "The size of each icon in pixels; 0 is the density level's.",
    ("Tasks", "monitor"): "THIS shows the windows on the module's own monitor, ALL those on "
    "every monitor.",
    ("Tasks", "desktop"): "CURRENT shows the windows on the current virtual desktop (and those "
    "on all desktops), ALL those on every desktop.",
    ("Tasks", "show_empty"): "Keeps the module's space when there is no window.",
    ("Tasks", "Group"): "NONE shows one button for each window; APP one button for all the windows "
    "of an application, with a count and a press that shows them one after the other.",
    ("Tasks", "Show_Count"): "Show the number of windows on a grouped button.",
    ("Task_Item", "movable"): "A pinned launcher the user may drag to another place: the block "
    "is a row of the Tasks row's Reorderable list (Reorder_Row).",
    ("Tasks", "allow_reorder"): "Lets the user move the pinned launchers: a drag and Alt with an "
    "arrow (on an engine that has Reorderable, tesserae-engine 0.6.18) and the menu entries "
    "Move left and Move right (every engine). The order is saved in tasks.json. False turns "
    "all of it off.",
    ("Task_Item", "count"): "How many windows the button stands for; two or more show a number.",
    ("Tasks", "Pinned"): "Desktop entry ids of applications kept in the row as launchers while "
    "they have no window, comma separated; a press starts the application.",
    ("Tasks", "announce"): "Says aloud, politely, a window of the row that opens, closes or wants "
    "attention, once for a change (off by default).",
    (
        "Tasks",
        "scroll",
    ): "CYCLE: the wheel over a button of two or more windows (Group: APP) activates the "
    "next or the previous window of that button, in the order the row lists them, at most one step "
    "in 150 ms; with Group: NONE it goes round all the windows of the row; NONE: the wheel does "
    "nothing in the module.",
    (
        "Tasks",
        "scroll_wrap",
    ): "The wheel and Up and Down on a grouped button go round (past the last "
    "window comes the first); false stops at the ends.",
    ("Tasks", "scroll_reverse"): "Flips the wheel's direction (for natural scrolling that the "
    "desktop does not already flip).",
    ("Toggle", "Checked"): "Whether the switch is on; set from outside.",
    ("Toggle", "Label"): "The name assistive technology reads aloud for the switch.",
    ("Tray", "icon_size"): "The size of each icon in pixels; 0 is the density level's.",
    ("Tray", "show_passive"): "Shows the items whose status is Passive.",
    ("Tray", "spacing"): "The space between two items in pixels.",
    (
        "Tray_Item",
        "icon",
    ): "The icon: an SVG document or pixels the shell holds (the Tray sends it).",
    ("Tray_Item", "size"): "The icon's size in pixels; 0 is the density level's.",
    ("Tray_Item", "tooltip_title"): "The first line of the tooltip.",
    ("Tray_Item", "tooltip_text"): "The second line of the tooltip; empty shows none.",
    ("Tray_Item", "label"): "The name assistive technology reads aloud.",
    ("Tray_Item", "description"): "The description assistive technology reads after the name.",
    ("Tray_Item", "attention"): "The item needs attention: the block takes the :selected look.",
    ("Tray_Menu", "Level"): "1 is the menu itself; 2 and 3 are the submenus of the row that "
    "opened the Popup.",
    ("Workspaces", "label"): "name shows each desktop's name (its number when it has none); "
    "number shows 1, 2, 3.",
}
