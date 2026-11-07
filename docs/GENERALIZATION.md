# From Calamus to Orfeu Scribe: what changed

Calamus was a dictation app built for one person: Portuguese only, one
subscription account reached through that person's Hermes agent, a parchment
interface, and defaults tuned to their routine. This document lists, precisely,
what was removed, what became optional, what changed behaviour, and what is
still missing before the code can be opened. Source: Calamus `master` at
`60549e5` (read-only).

> This document names personal elements of the source app on purpose, so the
> review can check them. Trim those details to what the owner wants public
> before publication.

## Removed

| Calamus | Why | Orfeu Scribe instead |
| --- | --- | --- |
| Hermes OAuth resolver (`resolve_credentials`, `HERMES_HOME`, `xai-oauth`) and `GrokProvider` | Used the owner's personal subscription through their own agent | `providers/openai_compat.py` with the user's own server, model and key |
| Grok model auto-selection (`select_model`, `select_intent_model`, preference for specific Grok versions) | Tied to one provider's catalog | The model is an explicit setting; *List models* asks the server |
| Grok streaming STT over WebSocket (`providers/ws.py`, `open_stream`) | Provider-specific protocol | Live text uses periodic transcription; `live.py` keeps a hook for future streaming adapters |
| Read-back "Ouvir" (`speech.py`, `synthesize`, voice `orion`, `pt-BR`) | Only Grok provided it; OpenAI's `/v1/audio/speech` models are scheduled to shut down on 2027-01-06 | Not available (see docs/PROVIDERS.md) |
| Web search in Ask (Grok `/responses` with `web_search`) | Provider-specific | Answers from the model only; never claim a search |
| Seed vocabulary of personal names, works and places | Personal | Vocabulary starts empty; no file is created until saved |
| Obsidian vault hard-coded to the owner's home, inbox name, São Paulo time zone | Personal paths | Optional notes folder chosen in Settings (off), local time, wiki links optional |
| Mode rules for the owner's tools (agent names, vault, sermon and script keywords) | Personal | General rules for chat, mail and AI apps, editable |
| Prompts addressed to "the Padre" ("secretário de intenção do Padre", `exemplos_de_como_o_Padre_escreve`), Portuguese-only instructions, the "ecclesiastical Latin" rule | Personal and single-language | English instructions for every input language, explicit "write in the input language, do not translate", neutral data field names |
| Parchment and candle themes, Cinzel/EB Garamond fonts, illuminated initials, folio numerals, ornaments, wax-seal pill, page names Mesa/Livro/Modos/Ofício | Personal visual identity | libadwaita widgets, system font, light/dark, system accent; pages Dictation, History, Vocabulary, Settings; neutral OSD-style pill |
| `extension/…/gestures.js` and `tests/test_gestures.js` | Not imported by the extension; the live automaton is `gestures.py` | — |
| Design captures, proof recordings and databases, round scripts, golden prompt set, internal reports (`RELATORIO.md`, `PLANTA.md`, `REVISAO-FABLE.md`), agent prompts | Personal data, personal vocabulary or internal process | Not copied. A neutral evaluation set is still missing (below) |
| `History.destination_status` | Unused outside a test | — |
| Installer side effects: enabling the extension, editing `org.gnome.shell enabled-extensions`, starting the service, turning on autostart | Should be the user's explicit choice | `install.sh` writes files only; `--enable-extension` is opt-in; `--dry-run` and `--home` |
| Portuguese CLI flags (`--testar-audio`, `--transcrever`, `--exportar`, …) and file names (`historico.db`, `vocabulario.txt`, `preferencias.json`, `resgate/`) | Language | `--test-audio`, `--transcribe`, `--export`, …; `history.db`, `vocabulary.txt`, `settings.json`, `rescue/` |
| Export markers `calamus-page-v1` / `calamus_version` | Name | `orfeuscribe-entry-v1` / `orfeuscribe_version`; Calamus exports are not imported |

The Android port was not touched.

## Made optional or off by default

| Feature | Calamus default | Orfeu Scribe default |
| --- | --- | --- |
| Learn from history (earlier texts sent as style examples) | on | **off** |
| Live text (extra transcription calls while speaking) | on | **off** |
| Physical key gestures (reads `/dev/input`) | on | **off** |
| GNOME shortcuts (Dictate, Ask, Edit, Reply, Revert) | preset combinations | **none**; chosen in Settings with a conflict check against GNOME and the app's own shortcuts. Translate and Paste last gained shortcuts too |
| Start at login | on | **off** (the extension still starts the service in the background when enabled) |
| Reply with conversation context | off | off |
| Notes folder ("note: …" voice destination) | on, fixed vault | **off** until a folder is chosen |
| Talk outline / Video script modes (ex-Homilia / Roteiro) | always offered | **off**, enabled per mode in Settings |
| Text revision | always (Grok) | optional; without it, local cleanup only |

## Kept

Focus guard before pasting, clipboard restore, 24-hour audio rescue and
Recover, cancel by voice and by button, the revision guard (examples,
vocabulary flood, inflated short speech), revert to raw transcript, Edit /
Write / Ask / Translate / Reply, live text (periodic), file transcription in
parts, export/import, spelling suggestions from edits, AT-SPI cursor fitting,
microphone warnings, suspend inhibition, delivery in parts, stop on silence,
the key watcher, the D-Bus contract between app and extension.

## Changed behaviour

- **Spoken commands** come from a per-language table (English, Portuguese,
  Spanish). English uses "full stop" (not "period", a common word) and
  "cancel dictation" (not "delete everything").
- **Vocabulary corrections** apply in every language (Calamus applied them
  only to Portuguese input).
- **Style examples** come from entries in the same input language (Calamus:
  Portuguese only).
- **Mid-sentence lowercasing** uses common-word lists for English, Portuguese
  and Spanish; other languages keep capitals.
- **Starting without a configured service** is refused before the microphone
  opens.
- **Hold-to-talk** through GNOME shortcuts needs GNOME 51's release trigger; on
  older Shells the extension falls back to press-to-toggle.
- **Errors** are English source strings translated with gettext.

## Missing before the code can be opened

1. **Publication decision**, final copyright attribution and contributor
   process. The owner approved **GPL-3.0-or-later** for this derivative on
   2026-10-22; choosing the license does not itself publish the project
   ([LICENSE-DECISION.md](../LICENSE-DECISION.md)).
2. **Public repository**: the owner selected Orfeu Scribe on 2026-10-22.
   Identifiers use the existing owner's GitHub namespace; no organization or
   domain was created. The public repository still needs to be created after
   release approval. See [IDENTITY.md](IDENTITY.md).
3. **Visual proof**: private Xvfb screenshots have been generated and reviewed
   in English and pt-BR, light and dark. A real-screen usability session and
   an accessibility pass with a screen reader remain to be done.
4. **Extension coverage**: loading and a complete synthetic recording → local
   service → revision → paste cycle passed in a private GNOME Shell 51.1.
   Physical shortcut handling, every card/revert path, other Shell versions
   and the real desktop still need validation before release.
5. **Real services**: one run against OpenAI (needs a key and accepts the
   cost) and one against a local OpenAI-compatible server; record latency and
   any field incompatibilities.
6. **Prompt quality**: a neutral, multilingual evaluation set (the Calamus
   golden set contains personal vocabulary and was not copied) and a
   comparison with Calamus results.
7. **Microphone**: an end-to-end test on real hardware.
8. **Packaging**: AppStream metainfo, desktop-file validation, distribution
   packages or a documented manual install, extensions.gnome.org review rules.
9. **Translations**: native review of pt-BR; more languages for the interface
   and the spoken commands.
10. **CI** running `scripts/run_tests.py`, `scripts/audit.py` and the GJS checks.
11. **Security review** of AT-SPI reading, clipboard handling, the key watcher
    and keyring use.
12. **Repository hygiene**: final Git author identity; the local `AGENTS.md`
    stays out of the repository; trim personal details from this document and
    ATTRIBUTION.md as the owner prefers.
