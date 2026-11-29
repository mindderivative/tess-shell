#!/usr/bin/env fish
# Installs tesserae-shell 0.3.0 FROM PYPI into a venv inside this folder (nothing system-wide).
# Run once: fish setup.fish
set kit (path resolve (dirname (status filename)))
if not command -q uv
    printf "%s\n" "uv is not installed: https://docs.astral.sh/uv/"
    exit 1
end
uv venv --python 3.14 $kit/venv; or exit 1
uv pip install --python $kit/venv/bin/python "tesserae-shell==0.3.0"; or exit 1
printf "%s\n" "installed:"
$kit/venv/bin/tesserae-shell version
