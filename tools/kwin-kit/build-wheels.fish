#!/usr/bin/env fish
# Builds the three wheels of this kit (the shell, the toolkit tesserae-ui and the configuration app) from the tip of `main` of each repository (a clean export, never a
# working tree) and records where they came from in wheel/BUILT_FROM.txt:  fish tools/build-wheels.fish
# (the author of a kit runs this; the person who tests it does not). Copy it with versions.py into
# the kit's tools/ folder; wheels go to the kit's wheel/ folder.
set kit (path resolve (dirname (status filename))/..)
set shell_repo /home/phil/Projects/pyDev/projects/tess-shell-tm
set ui_repo /home/phil/Projects/pyDev/projects/tesserae
set tmp (mktemp -d -p $HOME/.cache)
rm -f $kit/wheel/*.whl $kit/wheel/BUILT_FROM.txt
git -C $shell_repo fetch -q origin; or exit 1
git -C $ui_repo fetch -q origin; or exit 1
set shell_commit (git -C $shell_repo rev-parse --short origin/main)
set ui_commit (git -C $ui_repo rev-parse --short origin/main)
mkdir -p $tmp/shell $tmp/ui
git -C $shell_repo archive origin/main | tar -x -C $tmp/shell; or exit 1
git -C $ui_repo archive origin/main | tar -x -C $tmp/ui; or exit 1
uv build --wheel -o $kit/wheel $tmp/shell; or exit 1
uv build --wheel -o $kit/wheel $tmp/ui; or exit 1
uv build --wheel -o $kit/wheel $tmp/ui/apps/shell_config; or exit 1
rm -rf $tmp
begin
    echo "shell $shell_commit"
    echo "config-app $ui_commit"
    for w in $kit/wheel/*.whl
        echo "sha256 "(sha256sum $w | string split ' ')[1]" "(basename $w)
    end
end > $kit/wheel/BUILT_FROM.txt
cat $kit/wheel/BUILT_FROM.txt
