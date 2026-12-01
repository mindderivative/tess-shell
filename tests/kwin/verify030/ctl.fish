#!/usr/bin/env fish
# Talks to the verification shell started by run.fish (same variant). Never touches your live shell:
# it uses this kit's own config folder and state.
#   fish ctl.fish [main|frame|shortcuts] status|check|launcher|hide-launcher|scheme X|density X
#   fish ctl.fish note B3 pass            writes your answer to answers.md at once (never lost with an editor)
#   fish ctl.fish note B3 fail: text      ... with what you saw
#   fish ctl.fish notes                   shows answers.md
#   fish ctl.fish denied | granted        H6: make the mode's keyboard request one KWin does not grant (and back)
#   fish ctl.fish leave                   leaves shortcut mode whichever window has the keyboard
#   fish ctl.fish keyclient               a window that shows the keys it hears (where do my keys go?)
set kit (path resolve (dirname (status filename)))
set variant main
if test "$argv[1]" = note
    set -e argv[1]
    if test (count $argv) -lt 1
        printf "%s\n" "usage: fish ctl.fish note B3 pass   or   note B3 fail: what I saw"
        exit 2
    end
    printf "%s  %s\n" (date "+%Y-%m-%d %H:%M:%S") "$argv" >> $kit/answers.md
    command sync $kit/answers.md 2>/dev/null
    printf "%s\n" "saved to $kit/answers.md: $argv"
    exit 0
end
if test "$argv[1]" = notes
    test -f $kit/answers.md; and cat $kit/answers.md; or printf "%s\n" "no answers yet"
    exit 0
end
if test "$argv[1]" = keyclient
    mkdir -p $kit/work
    set -x TESS_KIT_WORK $kit/work
    exec timeout --signal=TERM --kill-after=10 60m $kit/venv/bin/python $kit/bin/keyclient.py
end
if contains -- $argv[1] main frame shortcuts
    set variant $argv[1]
    set -e argv[1]
end
set cfg $kit/work/config-$variant
set -x XDG_STATE_HOME $kit/work/state
set bin $kit/venv/bin/tesserae-shell
test "$variant" = shortcuts; and set bin $kit/venv-main/bin/tesserae-shell
switch $argv[1]
    case status
        $bin --config-dir $cfg status
    case check
        $bin check --config-dir $cfg
    case launcher
        $bin --config-dir $cfg toggle Launcher
    case hide-launcher
        $bin --config-dir $cfg hide Launcher
    case scheme
        # LIGHT, DARK or DEFAULT: edited in the throwaway settings, applied by the shell's hot reload
        sed -i -E "s/Scheme: [A-Z]+/Scheme: $argv[2]/" $cfg/settings.tdl
        printf "%s\n" "Appearance.Scheme is now $argv[2] (the shell reloads by itself)"
    case density
        sed -i -E "s/Density: [A-Z]+ }/Density: $argv[2] }/" $cfg/settings.tdl
        printf "%s\n" "Appearance.Density is now $argv[2] (the shell reloads by itself)"
    case denied
        set file $kit/work/config-shortcuts/settings.tdl
        test -f $file; or begin
            printf "%s\n" "run  fish run.fish shortcuts 20  once first (it makes the config)"
            exit 1
        end
        grep -q "Mode_Keyboard: ON_DEMAND" $file; or sed -i 's/^    Logging {/    Debug { Mode_Keyboard: ON_DEMAND }\n    Logging {/' $file
        printf "%s\n" "shortcut mode now asks for ON_DEMAND, which KWin never grants over another window: restart  fish run.fish shortcuts 20"
    case granted
        sed -i '/Mode_Keyboard: ON_DEMAND/d' $kit/work/config-shortcuts/settings.tdl
        printf "%s\n" "shortcut mode asks for EXCLUSIVE again: restart  fish run.fish shortcuts 20"
    case leave
        $bin --config-dir $cfg leave-shortcut-mode
    case stop
        $bin --config-dir $cfg quit
    case '*'
        printf "%s\n" "status | check | launcher | hide-launcher | scheme X | density X | leave | stop | note ID text | notes | keyclient"
        exit 2
end
