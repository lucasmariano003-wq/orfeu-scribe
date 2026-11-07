# Orfeu Scribe — private evaluation

## Approved decisions

- Name: **Orfeu Scribe**, selected on 2026-10-22; the earlier working name was VoiceDraft.
- License: **GPL-3.0-or-later**, for this independent derivative and its GNOME Shell extension.
- English and Brazilian Portuguese UI, with per-user service configuration.
- The private Calamus source and runtime remain separate. No personal history,
  credentials, scripts or settings are migrated into this application.
- No public repository, release, deployment or Codex for Open Source application
  has been created by this work.

See [docs/IDENTITY.md](docs/IDENTITY.md), [LICENSE](LICENSE),
[NOTICE](NOTICE) and [ATTRIBUTION.md](ATTRIBUTION.md).

## Verification

After the rename, 151 isolated Python tests and the GJS checks passed.
Twenty real GTK screenshots were regenerated in English and Portuguese,
light and dark. The renamed extension completed a nested GNOME Shell 51.1
synthetic recording → local fake provider → editor delivery proof. Its
processes and temporary environment were cleaned up. A late animation callback
and actor lifetime were guarded against disposed-object access, and portal mount cleanup was
made explicit. The original Calamus HEAD, status and all 733 tracked-file
hashes matched the pre-rename snapshot. See docs/verification/shell-proof.json.

## Still required before a public release

- Review concrete provider and installer findings in docs/RELEASE-READINESS.md.
- Exercise a real microphone, physical shortcuts and speech recognition quality.
- Validate a real provider with explicitly authorized credentials and costs.
- Complete accessibility, packaging, attribution and public repository review.
- Obtain explicit approval to publish; do not imply the OSS benefit is automatic.

On 2026-11-07 the rename was committed as found, and the suite was re-run
on that tree (157 Python tests, GJS checks, audit clean). The public
repository `orfeu-scribe` continues from this tree; see
[docs/IDENTITY.md](docs/IDENTITY.md#repositories).

The initial implementation report is preserved in Git history at 8e5949b;
its provisional names and older test limitations are historical.
