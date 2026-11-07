# Release readiness

Orfeu Scribe remains a **private evaluation build**, not a public release.
The project name and GPL-3.0-or-later license are approved; 151 Python tests,
GJS checks, 20 screenshots and a nested GNOME synthetic delivery proof passed
after the rename. Publication is a
separate decision. Current identifiers are documented in IDENTITY.md.

## Checks to close

The independent review found these concrete code concerns; they are not
claimed to be fixed by the rename:

- Local HTTP providers should bypass environment proxies so loopback audio
  and credentials cannot accidentally be forwarded to a configured proxy.
- The installer should check ownership of individual launchers, desktop entries
  and icons before replacing them, not only ownership of directories.
- Clarify custom XDG directory handling during install and purge; do not claim
  user data was removed if a custom path was not examined.
- Test fixture sockets and SQLite connections need explicit cleanup to remove
  the observed ResourceWarnings.

## Functional validation

Automated checks use synthetic audio, local fake services and temporary
HOME/XDG directories. They do not measure recognition quality. A manual round
still needs real speech, physical shortcuts, recovery, accessibility and a
real provider. Paid services and live desktop installation need separate
authorization. The private original must remain intact throughout.

## Distribution

Prepare package metadata and CI only after the installation contract is
reviewed. Do not upload a release or enable a remote service automatically.
The license and provenance must accompany both app and extension distributions.
No personal runtime data, keys or private histories belong in the public tree.

## Codex for Open Source

The official program offers six months of ChatGPT Pro with Codex to selected
maintainers, along with other conditional benefits. Publishing this new project
alone does not guarantee acceptance. The application should accurately report
its release status, users and maintenance; no public adoption metrics have been
established here. No form has been submitted.

Sources checked on 2026-10-22:
- https://developers.openai.com/community/codex-for-oss
- https://openai.com/pt-BR/form/codex-for-oss/
