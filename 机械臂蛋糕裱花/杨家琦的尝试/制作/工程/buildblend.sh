set -eu
export CAKE_TEMP="$W/arm" MODE=product CAST=blend FRAMES=0 CAKE_W=2048 ASP=.64 CAKE_SAMPLES=56
"$V" buildstage.py
"$V" - <<'PY'
from pathlib import Path
import product,cv2 as cv
cv.imwrite("kitchen.png",product.decor(1))
s=Path('stage.py').read_text()
Path('bake_stage.py').write_text(s[:s.index('def draw(i):')]+'\n'+Path('bake.py').read_text())
PY
"$B" --background --factory-startup --threads 10 --python-exit-code 1 -P "$W/bake_stage.py" > "$W/packing.log" 2>&1 || { grep -A10 'Traceback' packing.log;exit 1; }
grep -E 'Shell|Baked|BLEND SAVED|Error' packing.log
