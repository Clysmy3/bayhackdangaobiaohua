#!/usr/bin/env bash
# 一键进入 B601-RS 插件环境并启动拖动采集 GUI。
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=/dev/null
source "$HOME/miniforge3/etc/profile.d/conda.sh"
conda activate rebot-b601-rs-sim
exec python "$ROOT/b601_rs_drag_gui.py" "$@"
