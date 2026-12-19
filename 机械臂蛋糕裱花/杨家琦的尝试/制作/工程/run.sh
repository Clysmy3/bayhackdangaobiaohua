#!/bin/bash
# Use a work copy. This script writes beneath TYB_TARGET.
set -euo pipefail
here="$(cd -- "$(dirname -- "$0")" && pwd -P)"
export T="${TYB_TARGET:-$(cd "$here"/../.. && pwd -P)}"
export S="${TYB_STANDARD:-$T/../标准版}"
export W="${TYB_WORK:-$HOME/.cache/bayhack/tongyibi-remake}"
export B="${BLENDER:-blender}"
export V="${PYTHON:-python3}"
export PYTHONDONTWRITEBYTECODE=1
if [[ "$V" = */* ]];then export V="$(realpath -m -s "$V")";fi
if [[ "$B" = */* ]];then export B="$(realpath -m -s "$B")";fi
if [[ -n "${TYB_SHOW_FILE:-}" ]];then export TYB_SHOW_FILE="$(realpath -m "$TYB_SHOW_FILE")";fi
export T="$(realpath -m "$T")" S="$(realpath -m "$S")" W="$(realpath -m "$W")"
export CAKE_TEMP="$W/arm"
if [[ "$W" = / || "$W" = "$T" || "$W" = "$T"/* || "$W" = "$here" || "$W" = "$here"/* || "$T" = "$W"/* || "$here" = "$W"/* ]];then
 echo '请将 TYB_WORK 设在交付目录和工程目录之外。';exit 2
fi
mkdir -p "$W"
# Refresh code while retaining any new measurements and voice takes in this cache.
cd "$W"
"$V" - "$here" <<'STAGE'
import shutil,sys
from pathlib import Path
root=Path(sys.argv[1])
for f in root.iterdir():
 if f.suffix in ('.py','.sh','.txt') and f.is_file():
  shutil.copy2(f, f.name)
 elif f.suffix=='.png' and not Path(f.name).exists():
  shutil.copy2(f, f.name)
for directory in ('tracks','sound','img'):
 for src in (root/directory).rglob('*'):
  dest=src.relative_to(root)
  if src.is_file() and not dest.exists():
   dest.parent.mkdir(parents=True,exist_ok=True)
   shutil.copy2(src,dest)
STAGE
"$V" restore.py
case "${1:-help}" in
 geometry)
  [[ -r "$S/运动学.py" ]] || { echo "找不到标准版，请设置 TYB_STANDARD";exit 1; }
  "$V" "$S/运动学.py"
  "$V" rigfilm.py
  "$V" validate_arm.py
  "$V" volume.py
  ;;
 stills)
  export SKIP=1
  bash props.sh
  bash cast.sh top beauty '5' 3840 .5625 124
  FOV=-76,8,.19,0,0,0,100,114 bash cast.sh piece curl '1 2 3 4 5' 1728 .5625 84
  FOV=-90,7.4,.182,0,0,0,95,138 bash cast.sh piece iced '1 2 3 4 5' 1552 .5625 80
  SPAN=.164 bash cast.sh cream uishell '1 2 3 4 5' 1550 1.0 80
  "$V" sketch.py
  "$V" interface.py
  "$V" retouch.py
  "$V" deliver.py
  "$V" plates.py
  "$V" qc.py stills
  ;;
 sound) "$V" mix.py ;;
 detail) bash cinema.sh && "$V" mux.py ;;
 product) bash gear.sh && "$V" product.py --export ;;
 scene)
  bash buildblend.sh
  SKIPRENDER=1 "$B" -b "$W/product.blend" --threads 6 --python-exit-code 1 -P "$W/test_bake.py"
  mkdir -p "$T/制作/机械臂动作"
  cp "$W/product.blend" "$T/制作/机械臂动作/B601-RS-五枚贝壳.blend"
  ;;
 matched) bash matched.sh && "$V" pair.py && "$V" exhibit.py ;;
 show)
  out="${TYB_SHOW_FILE:-$T/同一笔-现场字幕版.mp4}"
  "$V" "$T/制作/现场重剪.py" --out "$out"
  "$V" checkshow.py "$out"
  ;;
 acting) "$V" wanengine.py ;;
 plates) "$V" footage.py ;;
 tracking) "$V" track.py && "$V" calib.py && "$V" -c "import gestures as g;g.measure('03pen');g.measure('04touch')" ;;
 conform) "$V" conform.py srt film phone ;;
 verify) "$V" qc.py stills feature phone cuts workcell mid ;;
 verify-show)
  "$V" qc.py paired
  "$V" checkshow.py "${TYB_SHOW_FILE:-$T/同一笔-现场字幕版.mp4}"
  ;;
 timeline)
  TYB_EXHIBIT=0 "$B" -b --factory-startup --threads 6 --python-exit-code 1 -P "$W/editfilm.py"
  if [[ -e "$T/制作/人物近景/住宅-机械腕.mp4" ]]; then
   TYB_EXHIBIT=1 "$B" -b --factory-startup --threads 6 --python-exit-code 1 -P "$W/editfilm.py"
  fi
  ;;
 *) echo '选择一个阶段 geometry / stills / sound / detail / product / scene / plates / acting / tracking / conform / matched / show / verify / verify-show / timeline' ;;
esac
