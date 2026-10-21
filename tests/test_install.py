"""Installer and uninstaller in a temporary HOME, next to a fake Calamus install that must stay intact."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from voicedraft.ids import APP_ID, EXTENSION_UUID

ROOT = Path(__file__).resolve().parent.parent
INSTALLER = ROOT / "scripts/install.py"
# Paths of the app VoiceDraft was derived from; their content here is synthetic.
CALAMUS = (".local/share/gnome-shell/extensions/calamus@padrelucas/extension.js", ".config/calamus/preferencias.json",
           ".local/share/calamus/historico.db", ".local/bin/calamus",
           ".local/share/applications/org.calamus.Calamus.desktop")


def snapshot(root: Path):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "dir"
            for p in sorted(root.rglob("*"))}


class InstallTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.home = self.base / "home"
        for name in CALAMUS:
            path = self.home / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("synthetic placeholder for " + name)
        self.calamus = {name: (self.home / name).read_bytes() for name in CALAMUS}

    def run_installer(self, *args, check=True):
        env = dict(os.environ, HOME=str(self.home))
        result = subprocess.run([sys.executable, str(INSTALLER), *args, "--home", str(self.home)], env=env,
                                capture_output=True, text=True, timeout=120)
        if check:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def assert_calamus_intact(self):
        for name, content in self.calamus.items():
            self.assertEqual((self.home / name).read_bytes(), content, name)

    def test_dry_run_writes_nothing(self):
        before = snapshot(self.base)
        output = self.run_installer("install", "--dry-run").stdout
        self.assertIn("Dry run", output)
        self.assertIn("not enabled", output)
        self.assertEqual(snapshot(self.base), before)

    def test_install_layout_permissions_and_coexistence(self):
        before = set(snapshot(self.base))
        output = self.run_installer("install").stdout
        self.assertIn("gnome-extensions enable " + EXTENSION_UUID, output)
        created = set(snapshot(self.base)) - before
        self.assertTrue(all(name.startswith("home/") for name in created), "nothing outside the given HOME")
        app = self.home / ".local/lib/voicedraft"
        extension = self.home / ".local/share/gnome-shell/extensions" / EXTENSION_UUID
        launcher = self.home / ".local/bin/voicedraft"
        for path in (app / "voicedraft/service.py", app / "data/style.css", app / "locale/pt_BR/LC_MESSAGES/voicedraft.mo",
                     extension / "extension.js", extension / "metadata.json", extension / "schemas/gschemas.compiled",
                     extension / "locale/pt_BR/LC_MESSAGES/voicedraft.mo", launcher,
                     self.home / f".local/share/applications/{APP_ID}.desktop",
                     self.home / f".local/share/icons/hicolor/scalable/apps/{APP_ID}.svg"):
            self.assertTrue(path.is_file(), path)
        self.assertFalse(list(app.rglob("__pycache__")))
        self.assertFalse((app / "tests").exists() or (app / ".work").exists() or (app / ".git").exists())
        self.assertEqual(launcher.stat().st_mode & 0o777, 0o755)
        self.assertIn(repr(str(app)), launcher.read_text())
        desktop = (self.home / f".local/share/applications/{APP_ID}.desktop").read_text()
        self.assertIn(f'Exec="{launcher}"', desktop)
        self.assertNotIn("Autostart", desktop)
        self.assertFalse((self.home / ".config/autostart").exists(), "autostart is not turned on by the installer")
        metadata = json.loads((extension / "metadata.json").read_text())
        self.assertEqual(metadata["uuid"], EXTENSION_UUID)
        version = subprocess.run([sys.executable, str(launcher), "--version"], capture_output=True, text=True,
                                 env=dict(os.environ, HOME=str(self.home)), cwd=self.base)
        self.assertEqual(version.stdout.strip(), "VoiceDraft 0.1.0", version.stderr)
        self.assert_calamus_intact()

    def test_reinstall_uninstall_and_purge(self):
        self.run_installer("install")
        self.run_installer("install")
        config = self.home / ".config/voicedraft/settings.json"
        config.parent.mkdir(parents=True)
        config.write_text("{}")
        history = self.home / ".local/share/voicedraft/history.db"
        history.parent.mkdir(parents=True)
        history.write_text("synthetic")
        plan = self.run_installer("uninstall", "--dry-run").stdout
        self.assertIn(".local/bin/voicedraft", plan)
        self.assertTrue((self.home / ".local/bin/voicedraft").exists())
        self.run_installer("uninstall")
        for gone in (".local/bin/voicedraft", ".local/lib/voicedraft", f".local/share/applications/{APP_ID}.desktop",
                     f".local/share/gnome-shell/extensions/{EXTENSION_UUID}"):
            self.assertFalse((self.home / gone).exists(), gone)
        self.assertTrue(config.exists() and history.exists(), "user data is kept without --purge")
        self.assert_calamus_intact()
        self.run_installer("install")
        self.run_installer("uninstall", "--purge")
        self.assertFalse(config.exists() or history.exists())
        self.assert_calamus_intact()

    def test_refuses_to_replace_a_directory_it_did_not_install(self):
        foreign = self.home / ".local/lib/voicedraft"
        foreign.mkdir(parents=True)
        (foreign / "something.txt").write_text("not ours")
        result = self.run_installer("install", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Refusing to replace", result.stderr + result.stdout)
        self.assertEqual((foreign / "something.txt").read_text(), "not ours")
        self.run_installer("uninstall")
        self.assertTrue((foreign / "something.txt").exists(), "uninstall leaves unowned directories alone")


if __name__ == "__main__":
    unittest.main()
