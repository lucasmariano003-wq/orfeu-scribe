# Screenshots

**None yet.** Screenshots must come from a private display so the running
desktop, keyring, settings and microphone are never involved:

```sh
scripts/prove_ui.sh               # writes docs/screenshots/*.png
```

The script starts `xvfb-run` and `dbus-run-session`, builds the real window
with synthetic history (no real dictations), and renders 20 images:
`{en,pt_BR}-{dictation,history,vocabulary,settings}-{light,dark}.png`, plus
`*-dictation-light-listening.png` and `*-history-dark-expanded.png`.

In the session that built this version, starting Xvfb and a private D-Bus
session required an approval that could not be given, so the script was not
run. The window was only built off screen in both languages by
`scripts/smoke_window.py`, which proves construction, not appearance.
