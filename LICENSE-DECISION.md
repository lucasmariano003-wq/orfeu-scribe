# License decision (open)

**VoiceDraft has no license yet.** Until one is chosen, all rights are reserved
by the copyright holder(s), and the code must not be published as open source.
This file records what is known and what has to be decided; it does not grant
any rights.

## Facts

- VoiceDraft is derived from Calamus, a private app with **no top-level license
  file**. Calamus belongs to its owner (Lucas), who authorized this derivative
  for private evaluation. See [ATTRIBUTION.md](ATTRIBUTION.md).
- Most Calamus code was written by AI coding agents at the owner's direction.
  How copyright applies to AI-assisted code depends on jurisdiction and on the
  human contribution; this has not been assessed here.
- No third-party code, fonts or images are bundled. Runtime dependencies are
  system libraries under their own licenses (GTK 4, libadwaita, GStreamer and
  libsecret are LGPL; PyGObject is LGPL; GNOME Shell is GPL-2.0-or-later).
- GNOME Shell extensions run inside GNOME Shell. extensions.gnome.org requires
  extensions to be distributed under terms compatible with GNOME Shell's
  GPL-2.0-or-later.

## To decide before publication

1. **Owner's written decision** to release the derived code, and under which name.
2. **License.** Options worth comparing (no recommendation is made here):
   - GPL-3.0-or-later for the whole project (simple; compatible with the
     extension requirement above);
   - GPL-2.0-or-later for the extension and a permissive license (MIT or
     Apache-2.0) for the Python app;
   - another license chosen by the owner after legal advice.
3. **Copyright line** (owner's name or an organization) and contributor terms
   (DCO or CLA).
4. **Organization and app ID.** The provisional ID `io.github.voicedraft.VoiceDraft`
   assumes a GitHub organization named `voicedraft`, which has not been checked
   or created. Changing it touches `voicedraft/ids.py`, the extension directory
   name and `metadata.json`, the GSettings schema file and the data/icon file names.
5. **Product name.** "VoiceDraft" is a working name. A quick web search
   (2026-10-21) found other products using it (an iPad app "Voice/Draft" and a
   web tool "VoiceDraft"). No trademark search was made; nothing here claims the
   name is available.
6. **Git author identity.** Commits so far use the neutral local identity
   `VoiceDraft maintainers <maintainers@voicedraft.invalid>`; replace it if a
   real identity should appear in the published history.
