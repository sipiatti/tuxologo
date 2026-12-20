#!/bin/sh
# TuxoLogo indító – a projekt mappájából vagy bárhonnan: ./tuxologo.sh [--mute]
cd "$(dirname "$0")" && exec python3 -m tuxologo "$@"
