#!/bin/sh
# Launcher installed as /usr/games/tuxologo (and /usr/bin/tuxologo) by the Debian package.
PYTHONPATH="/usr/share/tuxologo${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONPATH
exec python3 -m tuxologo "$@"
