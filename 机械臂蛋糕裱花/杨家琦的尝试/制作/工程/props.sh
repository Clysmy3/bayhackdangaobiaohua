#!/bin/bash
set -eu
export SKIP=1
ANGLE=-69,10,.86,.160,-.204,.045,45,65 bash cast.sh robot parked '0' 1184 .75 38
ANGLE=-125,11,.93,.125,-.196,.072,40,58 bash cast.sh robot table '0 48' 1104 .83 24
TILT=-28 bash cast.sh fore wrist '743' 1576 .84 68
