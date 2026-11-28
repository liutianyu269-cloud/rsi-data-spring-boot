#!/bin/sh
set -eu
lab_folder=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
workspace=${1:-$(CDPATH= cd -- "$lab_folder/../.." && pwd)}
exec "$HOME/.local/share/rsiskill-skillgenbench/bin/python" -B "$lab_folder/runner.py" --workspace "$workspace"
