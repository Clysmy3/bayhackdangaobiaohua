set -eu
export CAKE_TEMP="$W/arm" MODE="$1" CAST="$2" FRAMES="$3" CAKE_W="$4" ASP="$5" CAKE_SAMPLES="$6"
"$V" -c 'exec(open("buildstage.py").read().replace("stage.py\x27).write_text","product_stage.py\x27).write_text"))'
"$B" --background --factory-startup --threads 9 --python-exit-code 1 -P "$W/product_stage.py" > "$W/$2.log" 2>&1 || { tail -24 "$2.log";exit 1; }
grep -E 'DONE|WARNING|Wrote|Error' "$2.log" | tail -2
