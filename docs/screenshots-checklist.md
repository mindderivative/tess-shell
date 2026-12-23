# Screenshots wanted

A worklist for the owner. Nothing here is taken yet and no page links to these files yet; when a
file exists in `docs/img/`, add the image to the page named in the last column with
`![alt text](../img/<file>)` (the guide pages live in `docs/guide/`) and tick the box.

How to take them:

* Run the set as it is: `cp -r docs/guide/examples/<set> /tmp/try`, then
  `tesserae-shell run --config-dir /tmp/try` on a real Plasma session or a private compositor.
  Every config below is an existing set and passes `tesserae-shell check`; change `Pinned` in the Tasks set to applications you have.
* PNG, cropped to the surface (the bar, the card or the popup) with a few pixels of the desktop
  around it, the default theme, light and dark are not both needed. No personal data in the shot
  (window titles, file names, user names): use made-up applications and a clean session.
* Name files `<set>-<what>.png` in `docs/img/` (the existing ones are `bar-clock.png`,
  `launcher.png`, `styled.png`).
* An OSD card hides after `duration`: raise `duration` in your copy to `8000` while you shoot, or
  keep a key held; the card is the only thing that needs to be in the frame.

| Done | Module | Config (set) | Expected look | File | Page |
|---|---|---|---|---|---|
| [ ] | Processes | `05-modules/processes` | The button in the bar, and the popup open: eight rows (name, CPU share, memory), one row with the End question showing ("End ...?" with Cancel before Yes) | `processes-popup.png`, `processes-end.png` | `guide/modules.md#processes` |
| [ ] | Mic_OSD | `05-modules/mic-osd` | Card at the bottom center: crossed microphone and "Microphone muted"; a second shot with the plain microphone and "Microphone on" (toggle the microphone mute) | `mic-osd-muted.png`, `mic-osd-on.png` | `guide/modules.md#mic_osd` |
| [ ] | Layout_OSD | `05-modules/layout-osd` | Card with the short layout name large ("DE") and the long name under it; needs two layouts in the system settings, switch with Meta+Space or the layout key | `layout-osd.png` | `guide/modules.md#layout_osd` |
| [ ] | Lock_Keys_OSD | `05-modules/lock-keys-osd` | Card with "Caps Lock on" and its icon; a second shot with both lines ("Caps Lock on", "Num Lock off") by pressing both keys within one `interval` (300 ms in this set) | `lock-keys-osd-caps.png`, `lock-keys-osd-both.png` | `guide/modules.md#lock_keys_osd` |
| [ ] | Media_OSD | `05-modules/media-osd` | Card at the bottom center with the pause icon, "Paused, <title>", the artist and the player's name; a second shot after a track change with the play icon (play something in a player, press pause, then next); use a title that is fine to publish | `media-osd-paused.png`, `media-osd-track.png` | `guide/modules.md#media_osd` |
| [ ] | Brightness_OSD | `05-modules/brightness-osd` | Card with the sun icon in its three steps, a bar and the percent; shoot at about 70 % | `brightness-osd.png` | `guide/modules.md#brightness_osd` |
| [ ] | Launcher recents | `08-keyboard/launcher-extras` | The launcher with an empty query after you started three or four applications: the pinned ones first, then the recents under them; and a second shot of a lone `:` listing the recently chosen emoji (`recents_emoji: true` in this set) | `launcher-recents.png`, `launcher-recent-emoji.png` | `guide/keyboard.md#the-launcher`, `guide/modules.md#applications` |
| [ ] | Launcher grid, files and categories | `08-keyboard/launcher-files-grid` | The grid with an empty query (4 columns, the selected cell outlined); a second shot after typing `/report` (file names with their folders) and a third after `#` (the categories with their counts); use folders and file names that are fine to publish | `launcher-grid.png`, `launcher-files.png`, `launcher-categories.png` | `guide/keyboard.md#the-launcher`, `guide/modules.md#applications` |
| [ ] | Tasks, grouped | `05-modules/tasks` | The row with two windows of one application on one button with the count badge ("2"), a pinned launcher of an installed application beside it and the active window in the `:selected` look | `tasks-grouped.png` | `guide/modules.md#tasks` |
| [ ] | Tasks, close all | `05-modules/tasks` | Secondary click on the grouped button: the Tasks_Menu_Popup below it, then the question "Close 3 windows of ...?" with Cancel before the button that closes (open three windows of one application first) | `tasks-menu.png`, `tasks-close-all.png` | `guide/modules.md#tasks` |
| [ ] | Reorderable, Tasks launchers | `05-modules/tasks` (`allow_reorder` is on by default; keep both pinned applications without a window) | A pinned launcher mid-drag, with the drop mark between two others. Needs an engine with Reorderable (tesserae-engine 0.6.18, development channel); a still of the drag is enough | `tasks-reorder.png` | `guide/modules.md#tasks` |
| [ ] | Reorderable, a module | `12-modules/shortlist` | The row of names with one name picked up (or just moved) by the drag; same engine need as above | `shortlist-reorder.png` | `guide/writing-a-module.md` |
