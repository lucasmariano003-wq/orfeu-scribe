# Project identity

The owner selected **Orfeu Scribe** on 2026-10-22, with the spelling Orfeu
retained in both English and Portuguese. It replaces the working name
VoiceDraft. The project remains in private evaluation; adopting the name does
not authorize a public release.

| Component | Identifier |
| --- | --- |
| Display name | Orfeu Scribe |
| Python package and command | `orfeuscribe` |
| Config/data directory name | `orfeuscribe` |
| Environment prefix | `ORFEUSCRIBE_` |
| Application ID | `io.github.lucasmariano003_wq.OrfeuScribe` |
| Extension UUID | `orfeuscribe@lucasmariano003-wq.github.io` |
| GSettings schema | `org.gnome.shell.extensions.orfeuscribe` |
| License | GPL-3.0-or-later |

The namespace uses the owner's existing GitHub account, normalizing the hyphen
to an underscore where D-Bus requires it. It does not claim ownership of a new
domain or organization. The checkout folder may still have its original local
working name; that is not an installed application identifier.

No installed Calamus configuration, history, keyring entry, extension, service
or shortcut is migrated or overwritten. The earlier working-name build was
not installed in the live desktop, so no runtime data migration is needed.
That was re-checked on 2026-11-07: no `voicedraft` configuration, data, cache
or state directory, extension, GSettings schema, launcher or keyring entry
under the old `io.github.voicedraft.VoiceDraft.ApiKey` schema exists, and this
repository never had a remote. Orfeu Scribe therefore reads only its own
`orfeuscribe` locations and carries no compatibility code for the old name.
If a VoiceDraft build is ever found installed, remove it with that build's own
`uninstall.sh` and re-enter its settings; do not add a silent migration.
`scripts/audit.py` flags the old name as "old working name" everywhere except
this file and the dated project records (SUMMARY.md, REVIEW.md).

## Repositories

This private checkout (local folder still named after the working name) is
the pre-release workspace; its Git history starts at 8e5949b. The separate
public repository `orfeu-scribe` was created from this tree on 2026-10-22
with its own first commit (301a059) and no shared history. Fixes made after
that date live in the public repository, not here. Treat this checkout as the
archived origin: port changes in one direction only, from the public
repository, if this tree is ever reused.

An exact-name web search found no matching software product. This is a limited
discovery check, not trademark clearance or a domain registration. The separate
Orpheus TTS project is not affiliated with Orfeu Scribe.
