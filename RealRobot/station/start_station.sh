#!/bin/bash
# Workstation side: connects to the bridge on the robot and serves the Real Robot view on http://127.0.0.1:8720/ (loopback).
HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
ROBOT="$(cat ~/.config/tatweerxr/robot_address)"
exec python3 "$HERE/realrobot_station.py" --bridge "ws://$ROBOT:8790" --token-file ~/.config/tatweerxr/bridge_token --port 8720 --save "$HERE/../../Captures/robot-validation/events" "$@"
