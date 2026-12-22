/*
    Tesserae Shell: a one-shot KWin script (Tasks Parity > Close the whole group). The shell loads
    it through /Scripting, starts it and unloads it again. It asks every window whose internalId is
    in the list below to close, once each, when it can be closed. It never forces: a window that
    asks "Save changes?" or refuses stays open, and nothing is tried a second time. The shell
    writes the list into this template after checking that every entry is a UUID: no text of a
    window ever goes into a script, and nothing here reads or writes a title.
*/
(function () {
    const wanted = __WINDOW_IDS__;
    const windows = workspace.windowList();
    for (let i = 0; i < windows.length; i++) {
        const window = windows[i];
        if (wanted.indexOf(String(window.internalId).replace(/[{}]/g, "")) < 0) {
            continue;
        }
        if (window.closeable) {
            window.closeWindow();
        }
    }
})();
