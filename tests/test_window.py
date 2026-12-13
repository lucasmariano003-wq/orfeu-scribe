"""Real window handlers with synthetic data, never shown and never on the real desktop.

GTK 4 needs a display. Under scripts/run_tests.py there is none, so the GTK
tests below skip and ``PrivateDisplayTests`` runs them again in a child process
inside a private Xvfb (``xvfb-run -a``), in the same restricted environment
scripts/run_tests.py builds: its own temporary HOME, in-memory settings and
keyring, no session bus and nothing else from the caller's environment, also
when this module is run on its own. Without xvfb-run they are skipped.
No HTTP leaves the process: model lists are answered by a local fake server.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
CHILD = "ORFEUSCRIBE_WINDOW_CHILD"
SENTINEL = "ORFEUSCRIBE_TEST_SENTINEL"
# What GTK needs inside the private Xvfb, on top of scripts/run_tests.py's restricted environment.
PRIVATE_DISPLAY = {CHILD: "1", "GDK_BACKEND": "x11", "GSK_RENDERER": "cairo", "GTK_IM_MODULE": "simple",
                   "GIO_USE_VFS": "local", "GTK_USE_PORTAL": "0", "LANGUAGE": "en", "PYTHONPATH": str(ROOT)}
# xvfb-run is a shell script: it sets the display and its cookie, and the shell exports these.
ADDED_BY_XVFB_RUN = {"DISPLAY", "XAUTHORITY", "PWD", "OLDPWD", "SHLVL", "_"}


def has_display():
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


@unittest.skipUnless(has_display() and os.environ.get(CHILD) == "1", "runs inside a private Xvfb")
class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ROOT / "scripts"))
        from ui_fixture import build
        cls.build = staticmethod(build)

    def setUp(self):
        from gi.repository import GLib
        self.GLib = GLib
        # A HOME per test: each window starts from the fixture's own history and settings, whatever ran before.
        home = tempfile.mkdtemp(prefix="test-", dir=os.environ["HOME"])
        self.addCleanup(shutil.rmtree, home, ignore_errors=True)
        environment = patch.dict(os.environ, HOME=home)
        environment.start()
        self.addCleanup(environment.stop)
        self.app, self.window, _ids = self.build("en")
        if self.window is None:
            self.skipTest("no display connection")
        self.toasts = []
        self.window.toast = self.toasts.append
        self.addCleanup(self.window.destroy)

    def pump(self, until, timeout=3.0):
        end = time.monotonic() + timeout
        while not until() and time.monotonic() < end:
            self.GLib.MainContext.default().iteration(False)
            time.sleep(.01)
        return until()

    def test_about_names_the_author(self):
        from gi.repository import Adw
        made = []
        # Replace only present(), and on the class: the dialog is the real one, never shown.
        with patch.object(Adw.AboutDialog, "present", lambda dialog, _parent: made.append(dialog)):
            self.window._about()
        self.assertEqual(made[0].get_developer_name(), "Lucas Mariano")
        self.assertEqual(made[0].get_copyright(), "© 2026 Lucas Mariano")

    def test_shell_changes_reach_open_mode_and_language_choices(self):
        settings = self.app.settings
        settings.set_string("fixed-mode", "auto")
        settings.set_strv("translation-languages", ["English", "Spanish"])
        settings.set_string("translation-language", "English")
        self.window.refresh()
        # The panel writes settings without activating either combo row.
        settings.set_string("fixed-mode", "literal")
        settings.set_string("translation-language", "Spanish")
        self.window.refresh()
        self.assertEqual(self.window.fixed_choice.get_selected_item().get_string(), "Literal dictation")
        self.assertEqual(self.window.language_choice.get_selected_item().get_string(), "Spanish")
        self.window.fixed_choice.set_selected(0)
        self.window.language_choice.set_selected(0)
        self.assertEqual(settings.get_string("fixed-mode"), "auto")
        self.assertEqual(settings.get_string("translation-language"), "English")

    def test_finish_remains_available_if_setup_changes_while_listening(self):
        window = self.window
        with patch.object(self.app, "provider", None), patch.object(self.app, "state", "listening"):
            window.refresh()
            self.assertTrue(window.record_button.get_visible())
            self.assertTrue(window.record_button.get_sensitive())
            self.assertFalse(window.setup_status.get_visible())
            window.set_level(0.6)
            self.assertAlmostEqual(window.level.get_value(), 0.6)
            self.app.state = "idle"
            window.refresh()
            window.set_level(0.9)
            self.assertEqual(window.level.get_value(), 0)
            self.assertTrue(window.setup_status.get_visible())
            self.assertFalse(window.record_button.get_sensitive())

    # --- 3. A key belongs to the server it was saved for -----------------------------
    def test_new_server_asks_before_reusing_the_saved_key(self):
        config, store = self.app.config, self.app.credentials
        config.update(stt_base_url="https://speech.example.org/v1", stt_credential_server="https://speech.example.org/v1")
        store.store("stt", "SYNTHETIC-KEY")
        self.window.last_dialog = None
        self.window.stt_url.set_text("https://other.example.net/v1")
        self.window._save_endpoint("stt_base_url", self.window.stt_url)
        self.assertEqual(config["stt_base_url"], "https://other.example.net/v1")
        self.assertEqual(config["stt_credential_server"], "https://speech.example.org/v1", "not sent before asking")
        self.assertTrue(self.pump(lambda: self.window.last_dialog is not None), "the user is asked")
        self.window.last_dialog.emit("response", "keep")
        self.assertEqual(config["stt_credential_server"], "https://speech.example.org/v1")
        self.window.last_dialog = None
        self.window._save_endpoint("stt_base_url", self.window.stt_url)
        self.assertTrue(self.pump(lambda: self.window.last_dialog is not None))
        self.window.last_dialog.emit("response", "reuse")
        self.assertEqual(config["stt_credential_server"], "https://other.example.net/v1")

    def test_without_a_saved_key_the_slot_follows_the_server(self):
        config = self.app.config
        config.update(stt_credential_server="https://speech.example.org/v1")
        self.window.last_dialog = None
        self.window.stt_url.set_text("https://other.example.net/v1")
        self.window._save_endpoint("stt_base_url", self.window.stt_url)
        self.assertTrue(self.pump(lambda: config["stt_credential_server"] == "https://other.example.net/v1"))
        self.assertIsNone(self.window.last_dialog)

    def test_saving_a_key_links_it_to_the_server_shown(self):
        config = self.app.config
        config.update(stt_base_url="https://other.example.net/v1", stt_credential_server="https://speech.example.org/v1")
        self.window.stt_url.set_text(config["stt_base_url"])
        self.window.stt_key.set_text("SYNTHETIC-NEW-KEY")
        self.window._save_key("stt", self.window.stt_key)
        self.assertEqual(config["stt_credential_server"], "", "unlinked while the keyring is written")
        self.assertTrue(self.pump(lambda: config["stt_credential_server"] == "https://other.example.net/v1"))
        self.assertEqual(self.app.credentials.lookup("stt"), "SYNTHETIC-NEW-KEY")
        self.assertNotIn("SYNTHETIC-NEW-KEY", config.path.read_text())

    def test_key_waits_for_the_displayed_address_to_be_applied(self):
        self.window.stt_url.set_text("https://pending.example/v1")
        self.window.stt_key.set_text("synthetic-key")
        self.window._save_key("stt", self.window.stt_key)
        self.assertIn("Save the server URL first.", self.toasts)
        self.assertIsNone(self.app.credentials.lookup("stt"))
        self.assertEqual(self.window.stt_key.get_text(), "synthetic-key")

    def test_changing_the_url_while_saving_keeps_the_key_unlinked_until_completion(self):
        original = self.app.config["stt_base_url"]
        self.window.stt_key.set_text("synthetic-key")
        self.window._save_key("stt", self.window.stt_key)
        self.assertFalse(self.window.stt_key.get_sensitive())
        self.window.stt_url.set_text("https://pending.example/v1")
        self.window._save_endpoint("stt_base_url", self.window.stt_url)
        self.assertEqual(self.app.config["stt_credential_server"], "")
        self.assertTrue(self.pump(self.window.stt_key.get_sensitive))
        self.assertEqual(self.app.config["stt_credential_server"], original)

    # --- 4. Deleting an entry deletes the audio kept for it ----------------------------
    def test_delete_dialog_removes_the_linked_rescue(self):
        from tests.support import wav
        row = self.app.history.search()[0]
        rescue = self.app.rescue.save(wav(2), reason="error", history_id=row["id"])
        self.window._delete_dialog(row)
        self.window.last_dialog.emit("response", "delete")
        self.assertIsNone(self.app.history.get(row["id"]))
        self.assertIsNone(self.app.rescue.get(rescue))
        self.assertIn("Entry deleted.", self.toasts)

    def test_edit_does_not_follow_a_reused_history_id(self):
        history = self.app.history
        old = history.search()[0]
        self.window._start_amendment(old)
        # Retention can delete the entry while its editor is still open.
        history.delete(old["id"])
        ident = history.add(app="editor", title="", mode="dictation", raw="new", final="New.",
                            provider="fake", model="test", recording=1, stt=1, polishing=1, total=3)
        replacement = history.get(ident)
        self.assertEqual(old["id"], ident)
        self.window._save_amendment(old)
        self.assertEqual(history.get(ident), replacement)
        self.assertIn("This entry is no longer in the history.", self.toasts)
        self.window.refresh_history()
        self.assertFalse(self.window._history_row(replacement).get_expanded())
        self.assertFalse(self.window.edit_drafts)

    def test_filtering_history_preserves_an_open_edit(self):
        row = next(row for row in self.app.history.search() if row["edited"] is None)
        self.window._start_amendment(row)
        self.window.search.set_text("No matching synthetic entry")
        self.window.refresh_history()
        self.window.search.set_text("")
        self.window.refresh_history()
        self.assertTrue(self.window._history_row(row).get_expanded())
        self.window._save_amendment(row)
        self.assertIn("Edit saved.", self.toasts)
        self.assertEqual(self.app.history.get(row["id"])["edited"], row["final"])
        self.assertFalse(self.window.edit_drafts)

    def test_history_updates_keep_the_expanded_entry_and_draft(self):
        window = self.window
        window.stack.set_visible_child_name("history")
        original = self.app.history.search()[0]
        entry = window.history_box.get_row_at_index(0)
        entry.set_expanded(True)
        window.refresh()
        self.assertTrue(window.history_box.get_row_at_index(0).get_expanded())

        window._start_amendment(original)
        editor = window.history_box.get_row_at_index(0).editor
        editor.get_buffer().set_text("Unfinished synthetic edit")
        self.app.history.add(app="editor", title="", mode="dictation", raw="other", final="Another take.",
                             provider="fake", model="test", recording=1, stt=1, polishing=1, total=3)
        window.refresh()
        self.assertEqual(window.history_box.get_row_at_index(0).get_title(), "Another take.")
        self.assertIs(window.history_box.get_row_at_index(1).editor, editor)
        window._save_amendment(original)
        self.assertEqual(self.app.history.get(original["id"])["edited"], "Unfinished synthetic edit")

    def test_reset_empty_history_search_restores_both_filters(self):
        window = self.window
        window.lookup_action("search-history").activate(None)
        self.assertEqual(window.stack.get_visible_child_name(), "history")
        window.search.set_text("No synthetic entry matches this")
        window.history_filter.set_selected(2)
        self.assertTrue(window.history_empty.get_visible())
        window.clear_filters.emit("clicked")
        self.assertEqual(window.search.get_text(), "")
        self.assertEqual(window.history_filter.get_selected(), 0)
        self.assertFalse(window.history_empty.get_visible())
        self.assertTrue(window.history_box.get_visible())
        self.assertIsNotNone(window.history_box.get_row_at_index(0))

    def test_collapsed_history_rows_defer_body_construction_until_expanded(self):
        window = self.window
        for i in range(12):
            self.app.history.add(app="editor", title="", mode="dictation", raw=f"raw {i}",
                                 final=f"Synthetic lazy entry {i}.", provider="fake", model="test",
                                 recording=1, stt=1, polishing=1, total=3)
        with patch.object(window, "_populate_history_body", wraps=window._populate_history_body) as populate:
            window.stack.set_visible_child_name("history")
            self.assertIsNotNone(window.history_box.get_row_at_index(11))
            self.assertEqual(populate.call_count, 0, "collapsed rows must not construct their expanded bodies")
            first = window.history_box.get_row_at_index(0)
            first.set_expanded(True)
            self.assertEqual(populate.call_count, 1)
            first.set_expanded(False)
            first.set_expanded(True)
            self.assertEqual(populate.call_count, 1, "expanding again reuses the populated body")
            window.search.set_text("No synthetic entry matches this")
            window.refresh_history()
            window.search.set_text("Synthetic lazy entry")
            window.refresh_history()
            self.assertIsNotNone(window.history_box.get_row_at_index(11))
            self.assertEqual(populate.call_count, 1, "rebuilt collapsed search rows stay lazy")

    # --- 10. Listing models needs only the server URL -----------------------------------
    def test_list_models_works_before_any_model_is_chosen(self):
        from orfeuscribe.providers.openai_compat import HttpClient
        self.app.config.update(stt_base_url="http://127.0.0.1:9/v1", stt_model="", revision_model="",
                               stt_credential_server="http://127.0.0.1:9/v1")
        self.app.reload_provider()
        ready = []
        self.window._models_ready = lambda which, models, error: ready.append((which, models, error))
        with patch.object(HttpClient, "list_models", return_value=["synthetic-model"]) as listing:
            for which in ("stt", "revision"):
                self.window._fetch_models(which)
            self.assertTrue(self.pump(lambda: len(ready) == 2))
        self.assertEqual(listing.call_count, 2)
        self.assertEqual(sorted(ready), [("revision", ["synthetic-model"], ""), ("stt", ["synthetic-model"], "")])
        self.assertNotIn("Save the server URL and a model first.", self.toasts)

    # --- 12. The revision switch updates the rows that depend on it -------------------
    def test_revision_switch_updates_related_rows(self):
        self.app.config.update(revision_enabled=True, revision_same_server=False)
        self.window._sync_revision()
        self.window.revision_switch.set_active(False)
        self.assertFalse(self.app.config["revision_enabled"])
        self.assertFalse(self.window.revision_model.get_sensitive())
        self.assertFalse(self.window.same_switch.get_sensitive())
        self.assertFalse(self.window.revision_url.get_visible())
        self.window.revision_switch.set_active(True)
        self.assertTrue(self.window.revision_model.get_sensitive())
        self.assertTrue(self.window.same_switch.get_sensitive())
        self.assertTrue(self.window.revision_url.get_visible(), "a separate server shows its own address")


def runner():
    if str(ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(ROOT / "scripts"))
    import run_tests
    return run_tests


@unittest.skipUnless(os.environ.get(CHILD) == "1", "runs inside a private Xvfb")
class ChildEnvironmentTests(unittest.TestCase):
    """Looks at the environment the Xvfb child really received, not at the code that built it."""

    def test_only_the_restricted_environment_reaches_the_child(self):
        # Names only: a failure report must never print the values of a variable that leaked.
        received = set(os.environ)
        self.assertNotIn(SENTINEL, received, "a variable outside the allowlist reached the child")
        with tempfile.TemporaryDirectory() as name:
            allowed = set(runner().KEEP) | set(runner().isolated_environment(Path(name)))
        allowed |= set(PRIVATE_DISPLAY) | ADDED_BY_XVFB_RUN
        self.assertEqual(sorted(received - allowed), [])


class PrivateDisplayTests(unittest.TestCase):
    """Runs WindowTests in a private Xvfb so the default suite exercises the real widgets."""

    @unittest.skipIf(os.environ.get(CHILD) == "1", "already inside the private display")
    @unittest.skipUnless(shutil.which("xvfb-run"), "xvfb-run is not installed")
    def test_window_handlers_in_a_private_display(self):
        # The runner's own restricted environment, also when this test is run on its own: the fixture
        # writes its synthetic history and settings under HOME, on a live session bus every application
        # after the first one fails to export its object path, and nothing else from the caller's
        # environment belongs in the child. The synthetic sentinel proves it; the child checks for it.
        with tempfile.TemporaryDirectory(prefix="orfeuscribe-window-") as name, \
                patch.dict(os.environ, {SENTINEL: "synthetic-sentinel-not-a-secret"}):
            env = runner().prepared_environment(Path(name))
            env.update(PRIVATE_DISPLAY)
            run = subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 1280x1024x24 -nolisten tcp", sys.executable,
                                  "-m", "unittest", "-v", "tests.test_window"], cwd=ROOT, env=env,
                                 capture_output=True, text=True, timeout=180)
        report = run.stdout + run.stderr
        self.assertEqual(run.returncode, 0, report[-6000:])
        self.assertNotIn("skipped 'runs inside", report)
        self.assertRegex(report, r"Ran \d+ tests")
        # Only this test skips itself inside the child; a window that could not be built is a failure.
        self.assertIn("OK (skipped=1)", report)


if __name__ == "__main__":
    unittest.main()
