#!/bin/bash
set -e
export CAKE_TEMP="$W/arm" MODE="$1" CAST="$2" FRAMES="$3" CAKE_W="$4" ASP="$5" CAKE_SAMPLES="$6"
"$V" buildstage.py
"$B" --background --factory-startup --threads 10 --python-exit-code 1 -P "$W/stage.py" > "$W/$2.log" 2>&1 || { tail -22 "$W/$2.log";exit 1; }
grep -E 'DONE|WARNING|Wrote|Error' "$W/$2.log" |tail -4
