#!/usr/bin/env fish
# Talks to the verification shell started by run.fish (same variant). Never touches your live shell:
# it uses this kit's own config folder and state.
#   fish ctl.fish [main|frame|shortcuts] status|check|launcher|hide-launcher|scheme X|density X
set kit (path resolve (dirname (status filename)))
set variant main
if contains -- $argv[1] main frame shortcuts
    set variant $argv[1]
    set -e argv[1]
end
set cfg $kit/work/config-$variant
set -x XDG_STATE_HOME $kit/work/state
set bin $kit/venv/bin/tesserae-shell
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
    case stop
        $bin --config-dir $cfg quit
    case '*'
        printf "%s\n" "status | check | launcher | hide-launcher | scheme LIGHT|DARK|DEFAULT | density COMPACT|DENSE|DEFAULT | stop"
        exit 2
end
