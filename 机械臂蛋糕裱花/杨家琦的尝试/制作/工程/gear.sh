#!/bin/bash
set -eu
export SKIP=1
# Same apparatus and clock as both macro passes.
ANGLE=-83,17,1.114,.142,-.267,.018,54,60 bash branch_stage.sh product product '-38:337' 2048 .64 56
