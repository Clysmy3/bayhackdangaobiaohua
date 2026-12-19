#!/bin/bash
set -eu
export SKIP=1
"$V" rigfilm.py
bash cast.sh top beauty '5' 3840 .5625 124
FOV=-76,8,.19,0,0,0,100,114 bash cast.sh piece curl '1 2 3 4 5' 1728 .5625 84
FOV=-90,7.4,.182,0,0,0,95,138 bash cast.sh piece iced '1 2 3 4 5' 1552 .5625 80
SPAN=.164 bash cast.sh cream uishell '1 2 3 4 5' 1550 1.0 80
"$V" sketch.py && "$V" interface.py
bash cast.sh macR right '-19:240' 1280 1.125 68
bash cast.sh macL left '-19:240' 1280 1.125 68
bash cast.sh finish overhead '0:144' 2304 .5625 74
