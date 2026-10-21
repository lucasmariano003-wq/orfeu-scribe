#!/usr/bin/python3
"""Per-user installer and uninstaller for VoiceDraft.

    install.py install   [--home DIR] [--dry-run] [--enable-extension]
    install.py uninstall [--home DIR] [--dry-run] [--purge] [--disable-extension]

Installs only under HOME (default: the real one; --home points everything at
another directory, which is how the tests run it). It never starts the service
and never enables the extension unless --enable-extension is given. Every
installed path is recorded in a manifest, and uninstall removes only those
paths plus directories carrying VoiceDraft's marker. Settings, history,
vocabulary and keyring entries are kept unless --purge is given (keyring
entries are never removed automatically; the command is printed instead).
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from voicedraft.ids import APP_ID, EXTENSION_UUID, SCHEMA_ID, SECRET_SCHEMA, SLUG  # noqa: E402

MARKER = ".voicedraft-install.json"
EXTENSION_FILES = ("extension.js", "prefs.js", "metadata.json", "stylesheet.css", "voicedraft-symbolic.svg")
GST_ELEMENTS = ("autoaudiosrc", "audioconvert", "audioresample", "appsink", "level", "uridecodebin", "appsrc",
                "autoaudiosink")


def paths(home: Path) -> dict:
    data = home / ".local/share"
    return {"app": home / ".local/lib" / SLUG, "launcher": home / ".local/bin" / SLUG,
            "desktop": data / "applications" / f"{APP_ID}.desktop",
            "icon": data / "icons/hicolor/scalable/apps" / f"{APP_ID}.svg",
            "symbolic": data / "icons/hicolor/symbolic/apps" / f"{APP_ID}-symbolic.svg",
            "extension": data / "gnome-shell/extensions" / EXTENSION_UUID,
            "autostart": home / ".config/autostart" / f"{APP_ID}.desktop",
            "config": home / ".config" / SLUG, "data": data / SLUG}


def check_dependencies():
    problems = []
    try:
        import gi
        for namespace, version in (("Gtk", "4.0"), ("Adw", "1"), ("Gst", "1.0")):
            gi.require_version(namespace, version)
        from gi.repository import Adw, Gst  # noqa: F401
        Gst.init(None)
        missing = [name for name in GST_ELEMENTS if not Gst.ElementFactory.find(name)]
        if missing:
            problems.append("missing GStreamer elements: " + ", ".join(missing))
        if (Adw.get_major_version(), Adw.get_minor_version()) < (1, 6):
            problems.append("libadwaita 1.6 or newer is required")
    except (ImportError, ValueError) as exc:
        problems.append(f"PyGObject with GTK 4, libadwaita and GStreamer is required ({exc})")
    try:
        import gi
        gi.require_version("Secret", "1")
    except (ImportError, ValueError):
        print("note: libsecret is not available; API keys must come from environment variables")
    if not shutil.which("glib-compile-schemas"):
        problems.append("glib-compile-schemas is required")
    return problems


def owned(directory: Path) -> bool:
    return (directory / MARKER).is_file()


def copy_tree(source: Path, target: Path, ignore=None):
    shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "gschemas.compiled",
                                                                  "locale", *(ignore or ())))


def stage_app(staging: Path):
    copy_tree(ROOT / "voicedraft", staging / "voicedraft")
    copy_tree(ROOT / "data", staging / "data")
    (staging / "extension").mkdir()
    copy_tree(ROOT / "extension" / EXTENSION_UUID, staging / "extension" / EXTENSION_UUID)
    sys.path.insert(0, str(ROOT / "scripts"))
    from compile_translations import parse_po, write_mo
    for po in sorted((ROOT / "po").glob("*.po")):
        messages = parse_po(po)
        write_mo(messages, staging / "locale" / po.stem / "LC_MESSAGES" / "voicedraft.mo")
        write_mo(messages, staging / "extension" / EXTENSION_UUID / "locale" / po.stem / "LC_MESSAGES" / "voicedraft.mo")
    subprocess.run(["glib-compile-schemas", "--strict", str(staging / "extension" / EXTENSION_UUID / "schemas")], check=True)


def launcher_script(app_dir: Path) -> str:
    # The path is written as a Python literal: no shell interpolation in the launcher.
    return ("#!/usr/bin/python3\nimport sys\nsys.path.insert(0, " + repr(str(app_dir)) + ")\n"
            "from voicedraft.__main__ import main\nraise SystemExit(main())\n")


def write(path: Path, text: str, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    path.chmod(mode)


def install(home: Path, dry_run=False, enable_extension=False):
    target = paths(home)
    plan = [("copy app", target["app"]), ("launcher", target["launcher"]), ("desktop entry", target["desktop"]),
            ("icon", target["icon"]), ("symbolic icon", target["symbolic"]), ("extension", target["extension"])]
    for name in ("app", "extension"):
        if target[name].exists() and not owned(target[name]):
            raise SystemExit(f"Refusing to replace {target[name]}: it was not installed by this installer.")
    if dry_run:
        print("Dry run; nothing will be written. Planned:")
        for label, path in plan:
            print(f"  {label}: {path}")
        print("  extension: not enabled (pass --enable-extension); service: not started")
        return []
    problems = check_dependencies()
    if problems:
        raise SystemExit("Cannot install:\n  " + "\n  ".join(problems))
    with tempfile.TemporaryDirectory(prefix="voicedraft-stage-") as stage_name:
        staging = Path(stage_name) / "app"
        stage_app(staging)
        extension_stage = Path(stage_name) / "extension"
        extension_stage.mkdir()
        for name in EXTENSION_FILES:
            shutil.copy2(staging / "extension" / EXTENSION_UUID / name, extension_stage / name)
        shutil.copytree(staging / "extension" / EXTENSION_UUID / "schemas", extension_stage / "schemas")
        if (staging / "extension" / EXTENSION_UUID / "locale").exists():
            shutil.copytree(staging / "extension" / EXTENSION_UUID / "locale", extension_stage / "locale")
        for name, source in (("app", staging), ("extension", extension_stage)):
            if target[name].exists():
                shutil.rmtree(target[name])
            target[name].parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(source, target[name])
            write(target[name] / MARKER, json.dumps({"installed_by": "voicedraft scripts/install.py"}) + "\n")
    write(target["launcher"], launcher_script(target["app"]), 0o755)
    from voicedraft.desktop import desktop_entry
    write(target["desktop"], desktop_entry(launcher=target["launcher"]))
    icons = ROOT / "data/icons/hicolor"
    target["icon"].parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(icons / "scalable/apps" / f"{APP_ID}.svg", target["icon"])
    target["symbolic"].parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(icons / "symbolic/apps" / f"{APP_ID}-symbolic.svg", target["symbolic"])
    files = [str(target[key]) for key in ("launcher", "desktop", "icon", "symbolic")]
    write(target["app"] / "manifest.json", json.dumps({"files": files, "directories": [
        str(target["app"]), str(target["extension"])]}, indent=2) + "\n")
    print(f"VoiceDraft installed under {home}.")
    if enable_extension:
        result = subprocess.run(["gnome-extensions", "enable", EXTENSION_UUID], capture_output=True, text=True)
        print("Extension enabled." if result.returncode == 0 else
              "GNOME has not discovered the extension yet: log out and back in, then run "
              f"gnome-extensions enable {EXTENSION_UUID}")
    else:
        print(f"Next: log out and back in, then enable the extension with: gnome-extensions enable {EXTENSION_UUID}")
    print(f"Open VoiceDraft from the app grid or run {target['launcher']}, then set up a service in Settings.")
    return files


def uninstall(home: Path, dry_run=False, purge=False, disable_extension=False):
    target = paths(home)
    manifest = target["app"] / "manifest.json"
    files = json.loads(manifest.read_text())["files"] if owned(target["app"]) and manifest.exists() else []
    autostart = target["autostart"]
    if autostart.exists() and f"Icon={APP_ID}" in autostart.read_text(errors="replace"):
        files.append(str(autostart))
    directories = [target[name] for name in ("extension", "app") if owned(target[name])]
    if purge:
        directories += [target["config"], target["data"]]
    if dry_run:
        print("Dry run; nothing will be removed. Planned:")
        for path in files + [str(d) for d in directories]:
            print(f"  remove {path}")
        return
    if disable_extension:
        subprocess.run(["gnome-extensions", "disable", EXTENSION_UUID], capture_output=True)
    for name in files:
        path = Path(name)
        if home in path.parents:
            path.unlink(missing_ok=True)
    for directory in directories:
        if directory.exists() and home in directory.parents:
            shutil.rmtree(directory)
    print("VoiceDraft removed." + ("" if purge else " Settings, history and vocabulary were kept "
                                   f"({target['config']}, {target['data']})."))
    print("API keys stay in the keyring. To remove them: "
          f"secret-tool clear xdg:schema {SECRET_SCHEMA}")
    print(f"GSettings values ({SCHEMA_ID}) stay until you reset them with dconf or gsettings.")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Install or remove VoiceDraft for one user.")
    parser.add_argument("action", choices=("install", "uninstall"))
    parser.add_argument("--home", type=Path, help="install under this directory instead of the real HOME")
    parser.add_argument("--dry-run", action="store_true", help="print the plan and change nothing")
    parser.add_argument("--enable-extension", action="store_true", help="run gnome-extensions enable after install")
    parser.add_argument("--disable-extension", action="store_true", help="run gnome-extensions disable on uninstall")
    parser.add_argument("--purge", action="store_true", help="also delete settings, history and vocabulary")
    args = parser.parse_args(argv)
    home = (args.home or Path.home()).expanduser().resolve()
    if args.action == "install":
        install(home, args.dry_run, args.enable_extension)
    else:
        uninstall(home, args.dry_run, args.purge, args.disable_extension)
    return 0


if __name__ == "__main__":
    sys.exit(main())
