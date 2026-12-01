#!/usr/bin/env fish
# Starts the 0.3.0 verification shell on the REAL KWin session, on a THROWAWAY config.
#
#   fish run.fish [main|frame|shortcuts] [minutes] [reset]
#
# Safety, in this order:
#   * HDMI-A-1 ONLY. The configs pin Connector: HDMI-A-1; DP-1 is never named (this script refuses it).
#   * Your live config, state and registry are never read or written: config, state, data and the
#     fake applications live under ./work. Your live tesserae-shell must not be running (it holds the
#     instance lock: a second shell exits with code 4 and touches nothing).
#   * The shell ends by itself after the minutes (default 90): `timeout` signals ITS OWN child, the
#     shell, which stops its modules and closes its surfaces. Ctrl+C does the same. Nothing is
#     ever killed by name.
#   * No real application is started: the Launcher lists 30 fake "Kit App NN" entries that only
#     write a line to ./work/launched.txt.
#   * `main` and `frame` register NO global shortcut. `shortcuts` does (two made-up chords): when the
#     shell stops the keys go inactive, and the component "tesserae-shell" stays listed in System
#     Settings > Shortcuts until you remove it there (select it, then the Remove button).
set kit (path resolve (dirname (status filename)))
set variant main
set minutes 90
set reset 0
for a in $argv
    switch $a
        case main frame shortcuts
            set variant $a
        case reset
            set reset 1
        case '*'
            if string match -qr '^[0-9]+$' -- $a
                set minutes $a
            else
                printf "%s\n" "unknown argument: $a"
                exit 2
            end
    end
end
set output HDMI-A-1
if set -q TESS_OUTPUT
    set output $TESS_OUTPUT
end
if test "$output" = DP-1
    printf "%s\n" "refused: DP-1 is never used by this kit"
    exit 2
end
set venv $kit/venv
set setup "fish $kit/setup.fish"
if test "$variant" = shortcuts
    set venv $kit/venv-main  # shortcut mode's keyboard fix is on main, not in 0.3.0 on PyPI
    set setup "fish $kit/setup.fish main"
end
if not test -x $venv/bin/tesserae-shell
    printf "%s\n" "no venv yet: run  $setup  first"
    exit 1
end
set work $kit/work
if test $reset = 1
    rm -rf $work
end
mkdir -p $work/state $work/data/applications $work/share
# the config: a fresh copy of the variant, with the output named
set cfg $work/config-$variant
if not test -d $cfg
    cp -r $kit/config-$variant $cfg
    sed -i "s/HDMI-A-1/$output/" $cfg/Shells/Main_Shell.tdl
    printf "%s\n" "fresh throwaway config: $cfg  (output $output)"
end
# 30 fake applications for the Launcher
if not test -f $work/data/applications/kit-app-01.desktop
    for n in (seq -f %02g 1 30)
        printf "[Desktop Entry]\nType=Application\nName=Kit App %s\nComment=Fake application %s\nExec=%s/bin/marker %s\n" $n $n $kit $n > $work/data/applications/kit-app-$n.desktop
    end
end
# the graphics stack finds its drivers through XDG_DATA_DIRS: link everything but the real applications
set real_dirs (string split : -- "$XDG_DATA_DIRS")
test (count $real_dirs) -eq 0; and set real_dirs /usr/local/share /usr/share
for d in $real_dirs
    test -d $d; or continue
    for e in $d/*
        set name (basename $e)
        test $name = applications; and continue
        test -e $work/share/$name; or ln -s $e $work/share/$name
    end
end
set -x XDG_STATE_HOME $work/state
set -x XDG_DATA_HOME $work/data
set -x XDG_DATA_DIRS $work/share
set -x TESS_KIT_WORK $work
printf "%s\n" "variant: $variant   ends by itself in $minutes minutes (Ctrl+C ends it now)"
printf "%s\n" "control it from a second terminal:  fish $kit/ctl.fish $variant status|launcher|hide-launcher|scheme DARK|LIGHT|DEFAULT|density COMPACT|DENSE|DEFAULT|check|stop"
$venv/bin/tesserae-shell check --config-dir $cfg; or exit 1
exec timeout --signal=TERM --kill-after=15 {$minutes}m $venv/bin/tesserae-shell run --config-dir $cfg
