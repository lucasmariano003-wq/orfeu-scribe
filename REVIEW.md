# Independent verification — 2026-10-21

This is a private prototype, not a public release.

- Original Calamus: all 733 tracked file hashes, HEAD and Git status match the pre-delegation snapshot. No original runtime history or credentials were imported.
- Re-ran 151 Python tests and one GJS test: passed. The test runner verified that no VoiceDraft installation was left in the real HOME.
- Generated and visually reviewed the real GTK/libadwaita UI in a private Xvfb display: 20 English/pt-BR, light/dark screenshots. Fixed the screenshot runner's non-terminating main loop and isolated HOME/XDG before creating the test bus. Restored the scripts' intended executable modes.
- Loaded the installed extension in a private headless GNOME Shell 51.1 session. Synthetic GStreamer source → local fake HTTP transcription → revision → extension → real GTK text field passed. One transcription and one revision request; no external API, real microphone or credentials. See `docs/verification/shell-proof.json`.
- The Shell test uses a private session bus and user directories. GNOME itself reads the host system bus during startup; this is not a claim of a fully containerized operating system.
- `scripts/audit.py`: no findings outside its allowlist. This is a scoped pattern scan, not a guarantee that arbitrary secrets can never exist.
- No existing app was installed, restarted or replaced; no public publication or Codex for OSS application occurred.

## Still to do before a public release

Choose a final English product name, repository identity and license. VoiceDraft has existing uses; Reedpen is a proposal, not a trademark clearance. Test real microphone behaviour, provider credentials and recognition quality with explicit authorization, then exercise physical shortcuts, recovery and accessibility in broader environments. The UI screenshots contain synthetic data.
