# Attribution

Orfeu Scribe is derived from **Calamus**, a private, unpublished GNOME dictation
app for Linux. Calamus was commissioned and directed by its owner, Lucas, and
written between 2026-10-13 and 2026-10-17 by AI coding agents working for them
(commit authors recorded as Codex, Claude, Claude Opus, Chesterton and
Oficina). Orfeu Scribe started from the Calamus `master` branch at commit
`60549e5` on 2026-10-21. Calamus itself has no top-level license file; see
[LICENSE-DECISION.md](LICENSE-DECISION.md).

No Git history was copied. The new repository starts with its own first commit.
On 2026-10-22, Lucas approved GPL-3.0-or-later for this independent derivative,
including the application and GNOME Shell extension. See [LICENSE](LICENSE)
and [NOTICE](NOTICE). The private Calamus repository remains separate and
its licensing has not been changed by this decision.

## What came from Calamus

Adapted, with renamed identifiers, English comments and generalized behaviour:

| Orfeu Scribe | Calamus origin |
| --- | --- |
| `orfeuscribe/service.py` | `calamus/service.py` (D-Bus service, rescue, segments, revert offer) |
| `orfeuscribe/pipeline.py`, `guard.py`, `learning.py` | same names (pipeline, foreign-text guard, style references) |
| `orfeuscribe/text.py` | `calamus/text.py` (prompts translated to English and generalized) |
| `orfeuscribe/commands.py` | spoken commands from `calamus/text.py`, now per language |
| `orfeuscribe/history.py`, `rescue.py`, `exchange.py` | `history.py`, `rescue.py`, `bookio.py` |
| `orfeuscribe/audio.py`, `sounds.py`, `media.py`, `live.py` | same names |
| `orfeuscribe/context.py`, `selection.py` | same names (AT-SPI readers) |
| `orfeuscribe/keywatch.py`, `gestures.py`, `watcher.py` | same names (optional key watcher) |
| `orfeuscribe/notes.py`, `routing.py` | `destinations.py`, `routing.py` (notes folder made configurable) |
| `extension/orfeuscribe@lucasmariano003-wq.github.io/extension.js` | `extension/calamus@padrelucas/extension.js` |
| tests in `tests/` | rewritten from the Calamus suites with neutral synthetic data |

Written new for Orfeu Scribe: `providers/` (OpenAI-compatible adapters and the
separate transcription/revision contract), `credentials.py`, `config.py`
(new settings), `i18n.py`, `languages.py` (rewritten), `modes.py`, `window.py`
(new libadwaita interface), the icons, the installer, the translation tooling,
the audit script and all documentation.

## What did not come from Calamus

Calamus fonts (Cinzel, EB Garamond), ornaments, parchment textures, icons,
design captures, proof recordings and databases, internal reports, agent
prompts, the Android port, the Hermes OAuth resolver and the Grok adapter were
not copied. See [docs/GENERALIZATION.md](docs/GENERALIZATION.md) for the full list.

## Third-party material

None is bundled. Orfeu Scribe uses system libraries at run time (GTK 4,
libadwaita, GStreamer, PyGObject, libsecret, AT-SPI, GNOME Shell) and does not
copy their code or assets. The app icon and symbolic icon were drawn for
Orfeu Scribe as plain SVG.
