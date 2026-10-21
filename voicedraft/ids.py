"""Every name that identifies VoiceDraft on the desktop, in one place.

The product name and the reverse-DNS prefix are provisional (see
LICENSE-DECISION.md and docs/GENERALIZATION.md). Renaming the project means
changing this module, the extension directory, the GSettings schema file and
the data files listed in docs/ARCHITECTURE.md. None of these names may collide
with the Calamus app this project was derived from.
"""

APP_NAME = "VoiceDraft"
SLUG = "voicedraft"
APP_ID = "io.github.voicedraft.VoiceDraft"
BUS_NAME = APP_ID + ".Service"
BUS_PATH = "/io/github/voicedraft/VoiceDraft/Service"
EXTENSION_UUID = "voicedraft@voicedraft.github.io"
SCHEMA_ID = "org.gnome.shell.extensions.voicedraft"
GETTEXT_DOMAIN = "voicedraft"
SECRET_SCHEMA = APP_ID + ".ApiKey"
