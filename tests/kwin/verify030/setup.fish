#!/usr/bin/env fish
# Installs tesserae-shell 0.3.0 FROM PYPI into a venv inside this folder (nothing system-wide).
# Run once: fish setup.fish
# Section H needs the fix for shortcut mode that is on main but not in 0.3.0 on PyPI:
#   fish setup.fish main     installs that build into ./venv-main (git; nothing system-wide)
set kit (path resolve (dirname (status filename)))
if not command -q uv
    printf "%s\n" "uv is not installed: https://docs.astral.sh/uv/"
    exit 1
end
if test "$argv[1]" = main
    command -q git; or begin
        printf "%s\n" "git is not installed"
        exit 1
    end
    uv venv --python 3.14 $kit/venv-main; or exit 1
    uv pip install --python $kit/venv-main/bin/python "tesserae-shell @ git+https://github.com/mindderivative/tess-shell@main"; or exit 1
    printf "%s\n" "installed (the tip of main; its version string is still 0.3.0):"
    $kit/venv-main/bin/tesserae-shell version
    exit 0
end
uv venv --python 3.14 $kit/venv; or exit 1
uv pip install --python $kit/venv/bin/python "tesserae-shell==0.3.0"; or exit 1
printf "%s\n" "installed:"
$kit/venv/bin/tesserae-shell version
