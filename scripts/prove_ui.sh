#!/bin/bash
# Screenshots of the real window, with synthetic data, in a private Xvfb display and D-Bus session.
# Nothing touches the running desktop, the real keyring, settings or microphone.
# Requires: xvfb-run (xorg-server-xvfb), dbus-run-session (dbus).
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
unset WAYLAND_DISPLAY
export VOICEDRAFT_UI_PROOF=1
exec xvfb-run -a -s "-screen 0 1400x1000x24 -nolisten tcp" \
    dbus-run-session -- /usr/bin/python3 "$root/scripts/capture_screenshots.py" "$@"
