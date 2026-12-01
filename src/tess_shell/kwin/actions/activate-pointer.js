/*
    Tesserae Shell: a one-shot KWin script (Applications Module > Opening). The shell loads it
    through /Scripting, starts it and unloads it again when a click away took the click (the
    shell's click catcher is under the pointer, so the application window the user clicked never
    saw it): it makes the topmost application window under the pointer the active window, so it
    has the keyboard at once. The shell's own surfaces, docks and the desktop are not application
    windows. No text of a window goes into the script, and there is nothing to substitute.
*/
(function () {
    const at = workspace.cursorPos;
    const windows = workspace.stackingOrder;
    for (let i = windows.length - 1; i >= 0; i--) {
        const window = windows[i];
        if (window.skipTaskbar || window.specialWindow || window.minimized) {
            continue;
        }
        if (!(window.normalWindow || window.dialog)) {
            continue;
        }
        const g = window.frameGeometry;
        if (at.x >= g.x && at.x < g.x + g.width && at.y >= g.y && at.y < g.y + g.height) {
            workspace.activeWindow = window;
            return;
        }
    }
})();
