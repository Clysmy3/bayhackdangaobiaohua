#!/bin/bash
set -eu
export SKIP=1
export ANGLE=-76,8,.212,.075,0,0,44,100
for job in wristmatch flowmatch; do
  bash cast.sh "$job" "$job" "${1:-54:120}" 1440 .925 48
done
