"""History, migration, suggestions, export/import, notes and rescue — synthetic data in temporary folders."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import os
from pathlib import Path
import sqlite3
import stat
import tempfile
import time
import unittest
from unittest.mock import patch

from orfeuscribe.config import Config
from orfeuscribe.exchange import CopyError, export_history, import_history
from orfeuscribe.history import History
from orfeuscribe.learning import extract_swaps
from orfeuscribe.notes import append_folder_note, link_vocabulary
from orfeuscribe.rescue import RescueStore, TTL
from orfeuscribe.vocabulary import load_vocabulary, parse_vocabulary
from tests.support import wav

# An older table layout, used to prove that migrations keep every field.
OLD_SCHEMA = '''CREATE TABLE dictations (
 id INTEGER PRIMARY KEY, created_at TEXT NOT NULL, app TEXT NOT NULL,
 title TEXT NOT NULL, mode TEXT NOT NULL, raw TEXT NOT NULL, final TEXT NOT NULL,
 provider TEXT NOT NULL, model TEXT NOT NULL, recording REAL NOT NULL,
 stt REAL NOT NULL, polishing REAL NOT NULL, total REAL NOT NULL, audio_path TEXT)'''


class Base(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.history = History(self.root / "history.db")
        self.vocab_path = self.root / "vocabulary.txt"
        self.vocab_path.write_text("# My words\nZephyrine\n")

    def add(self, final="A text.", mode="dictation", history=None, **kwargs):
        return (history or self.history).add(app="editor", title="note", mode=mode, raw=kwargs.pop("raw", final),
                                             final=final, provider="test", model="test", recording=1, stt=2,
                                             polishing=3, total=6, **kwargs)

    def suggest(self, wrong="Zefirin", right="Zephyrine"):
        for n in range(2):
            ident = self.add(f"I read {wrong} today, volume {n}.")
            self.history.amend(ident, f"I read {right} today, volume {n}.")
        return self.history.pending_suggestions()[0]["id"]


class HistoryTests(Base):
    def test_search_audio_and_permissions(self):
        first, second = self.add("100% Zephyrine"), self.add("Another one")
        self.assertEqual(self.history.search("Zephyrine")[0]["id"], first)
        self.assertEqual(len(self.history.search("%")), 1)
        self.assertEqual(self.history.path.stat().st_mode & 0o777, 0o600)
        self.history.retain_audio(first, b"first", 1)
        self.history.retain_audio(second, b"second", 1)
        self.assertIsNone(self.history.get(first)["audio_path"])
        self.assertEqual(Path(self.history.get(second)["audio_path"]).read_bytes(), b"second")
        self.history.prune_audio(0)
        self.assertEqual(list((self.root / "audio").iterdir()), [])

    def test_migration_keeps_fields_backs_up_once_and_is_idempotent(self):
        path = self.root / "old.db"
        row = (37, "2026-01-01", "editor", "Title", "dictation", "Uh, raw.", "Final.", "svc", "m", 1.5, 2.5, 3.5, 7.5,
               "/audio/kept.wav")
        with closing(sqlite3.connect(path)) as db:
            db.execute(OLD_SCHEMA)
            db.execute("INSERT INTO dictations VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", row)
            db.commit()
        with ThreadPoolExecutor(max_workers=4) as pool:
            histories = list(pool.map(lambda _n: History(path), range(4)))
        backups = list(self.root.glob("old-before-*.db"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].stat().st_mode & 0o777, 0o600)
        record = histories[0].get(37)
        self.assertEqual(tuple(record.values())[:14], row)
        self.assertIsNone(record["edited"])
        with histories[0].connect() as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        self.assertIsNone(History(path).last_backup)

    def test_format_update_copies_expire_with_the_history(self):
        from datetime import timedelta
        path = self.root / "old.db"
        with closing(sqlite3.connect(path)) as db:
            db.execute(OLD_SCHEMA)
            db.execute("INSERT INTO dictations VALUES (1,'2020-01-01T00:00:00+00:00','e','t','dictation',"
                       "'DELETED-SYNTHETIC-MARKER','DELETED-SYNTHETIC-MARKER','s','m',1,1,1,3,NULL)")
            db.commit()
        history = History(path)
        made = datetime.now(timezone.utc)
        self.assertEqual([p for _stamp, p in history.backups()], [history.last_backup])
        export = self.root / "old-before-my-own-export.db"
        export.write_text("a file the user named like a copy")
        self.assertEqual(history.prune_days(1), 1)
        self.assertNotIn(b"DELETED-SYNTHETIC-MARKER", history.last_backup.read_bytes(),
                         "an entry removed by the retention is erased from the copy at once")
        self.assertEqual(history.prune_backups(1, now=made + timedelta(hours=12)), 0, "kept while it is recent")
        self.assertEqual(history.prune_backups(1, now=made + timedelta(days=2)), 1)
        self.assertEqual(history.backups(), [])
        self.assertFalse(any("DELETED-SYNTHETIC-MARKER".encode() in p.read_bytes()
                             for p in self.root.iterdir() if p.is_file() and p.suffix == ".db"))
        self.assertTrue(export.exists(), "only copies made by a format update are deleted")
        # History kept forever: the copy still goes after 30 days.
        stale = self.root / "old-before-20200101T000000000000Z-synthetic.db"
        stale.write_bytes(b"synthetic")
        recent = self.root / f"old-before-{made.strftime('%Y%m%dT%H%M%S%fZ')}-synthetic.db"
        recent.write_bytes(b"synthetic")
        self.assertEqual(history.prune_backups(0, now=made + timedelta(days=29)), 1)
        self.assertEqual((stale.exists(), recent.exists()), (False, True))
        self.assertEqual(history.prune_backups(0, now=made + timedelta(days=31)), 1)

    def test_deleting_an_entry_erases_its_copies_and_rescued_audio(self):
        path = self.root / "old.db"
        with closing(sqlite3.connect(path)) as db:
            db.execute(OLD_SCHEMA)
            for ident, text in ((1, "KEEP-SYNTHETIC"), (2, "ERASE-SYNTHETIC")):
                db.execute("INSERT INTO dictations VALUES (?,'2026-01-01T00:00:00+00:00','e','t','dictation',"
                           "?,?,'s','m',1,1,1,3,NULL)", (ident, text, text))
            db.commit()
        history = History(path)
        rescue = RescueStore(self.root / "rescue")
        linked = rescue.save(wav(2), reason="error", history_id=2)
        other = rescue.save(wav(2), reason="error", history_id=1)
        self.assertTrue(history.delete(2))
        backup = history.last_backup.read_bytes()
        self.assertNotIn(b"ERASE-SYNTHETIC", backup)
        self.assertIn(b"KEEP-SYNTHETIC", backup, "the copy keeps protecting the other entries")
        self.assertIsNone(rescue.get(linked))
        self.assertIsNotNone(rescue.get(other))

    def test_deleting_entries_erases_their_pending_corrections_from_migration_copies(self):
        for text in ("First draft", "Second draft"):
            ident = self.add(text + " Zefirin.")
            self.history.amend(ident, text + " Zephyrine.")
        with self.history.connect() as db:
            db.execute("ALTER TABLE dictations DROP COLUMN note_folder")
        history = History(self.history.path)
        first, second = [row["id"] for row in history.search()]
        history.delete(first)
        with closing(sqlite3.connect(history.last_backup)) as db:
            self.assertEqual(db.execute("SELECT count FROM suggestions").fetchall(), [(1,)])
            self.assertEqual(db.execute("SELECT dictation_id FROM suggestion_evidence").fetchall(), [(second,)])
        history.delete(second)
        self.assertNotIn(b"Zephyrine", history.last_backup.read_bytes())

    def test_failed_migration_rolls_back(self):
        path = self.root / "old.db"
        with closing(sqlite3.connect(path)) as db:
            db.execute(OLD_SCHEMA)
        original = History.connect

        @contextmanager
        def deny(instance):
            with original(instance) as db:
                db.set_authorizer(lambda action, a, *_rest: sqlite3.SQLITE_DENY
                                  if action == sqlite3.SQLITE_CREATE_TABLE and a == "suggestions" else sqlite3.SQLITE_OK)
                yield db
        with patch.object(History, "connect", deny):
            with self.assertRaises(sqlite3.DatabaseError):
                History(path)
        with closing(sqlite3.connect(path)) as db:
            self.assertEqual(len(db.execute("PRAGMA table_info(dictations)").fetchall()), 14)

    def test_amend_revert_and_style_examples(self):
        ident = self.add("I read Zephyrine.", raw="uh, I read zefirin.")
        self.history.amend(ident, "I read Zephyrine calmly.")
        self.assertEqual(History.final_text(self.history.get(ident)), "I read Zephyrine calmly.")
        with self.assertRaises(ValueError):
            self.history.amend(ident, " \n ")
        other = self.add("Revised page.")
        self.history.revert_to_raw(other, "revised page")
        row = self.history.get(other)
        self.assertEqual((row["edited"], row["action"]), ("revised page", "raw"))
        self.assertNotIn("revised page", self.history.style_examples("dictation"))
        self.history.amend(other, "Written by hand.")
        self.assertIn("Written by hand.", self.history.style_examples("dictation"))
        with self.assertRaises(ValueError):
            self.history.revert_to_raw(999, "x")

    def test_style_examples_priority_language_and_exclusions(self):
        approved = self.add("Old other mode", "email")
        self.history.amend(approved, "Edited other mode")
        self.add("Recent message", "message")
        self.add("First dictation")
        self.add("Second dictation")
        self.add("Primeiro ditado", input_language="pt")
        self.assertEqual(self.history.style_examples("dictation", language="en"),
                         ("Edited other mode", "Second dictation", "First dictation"))
        self.assertEqual(self.history.style_examples("dictation", language="pt"), ("Primeiro ditado",))
        literal = self.add("Literal", "literal")
        self.history.amend(literal, "Literal approved")
        failed = self.add("Failed text", error="Did not finish")
        self.history.amend(failed, "Failed but edited")
        self.assertNotIn("Literal approved", self.history.style_examples("dictation"))
        self.assertNotIn("Failed but edited", self.history.style_examples("dictation"))
        self.assertEqual(self.history.style_examples("literal"), ())
        for n in range(9):
            self.add(f"{n}" + "á" * 499)
        examples = self.history.style_examples("dictation", language="en")
        self.assertEqual(len(examples), 5)
        self.assertLessEqual(sum(map(len, examples)), 2500)

    def test_suggestions_need_two_entries_and_explicit_acceptance(self):
        first = self.add("I read Zefirin.")
        self.history.amend(first, "I read Zephyrine.")
        self.history.amend(first, "I read Zephyrine.")
        self.assertEqual(self.history.pending_suggestions(), [])
        second = self.add("I like Zefirin.")
        self.history.amend(second, "I like Zephyrine.")
        pending = self.history.pending_suggestions()
        self.assertEqual([(p["wrong"], p["right"], p["count"]) for p in pending], [("Zefirin", "Zephyrine", 2)])
        self.assertEqual(self.vocab_path.read_text(), "# My words\nZephyrine\n")
        self.assertTrue(self.history.accept_suggestion(pending[0]["id"], self.vocab_path))
        self.assertFalse(self.history.accept_suggestion(pending[0]["id"], self.vocab_path))
        self.assertEqual(self.vocab_path.read_text().count("Zefirin => Zephyrine"), 1)
        self.assertEqual(self.vocab_path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(parse_vocabulary(self.vocab_path.read_text()).correct("I read Zefirin."), "I read Zephyrine.")

    def test_accept_into_missing_vocabulary_and_failed_write(self):
        ident = self.suggest()
        missing = self.root / "new" / "vocabulary.txt"
        with patch("orfeuscribe.config.write_private", side_effect=OSError("test")):
            with self.assertRaises(OSError):
                self.history.accept_suggestion(ident, missing)
        self.assertEqual(self.history.pending_suggestions()[0]["id"], ident)
        self.assertTrue(self.history.accept_suggestion(ident, missing))
        self.assertEqual(missing.read_text(), "Zefirin => Zephyrine\n")

    def test_rejection_persists(self):
        ident = self.suggest()
        self.history.reject_suggestion(ident)
        third = self.add("I meditate with Zefirin.")
        History(self.history.path).amend(third, "I meditate with Zephyrine.")
        self.assertEqual(self.history.pending_suggestions(), [])

    def test_delete_audio_evidence_and_never_arbitrary_paths(self):
        ids = [self.add(f"I read Zefirin, volume {i}.") for i in range(2)]
        for i, ident in enumerate(ids):
            self.history.amend(ident, f"I read Zephyrine, volume {i}.")
        self.history.retain_audio(ids[0], b"private audio", 10)
        audio = Path(self.history.get(ids[0])["audio_path"])
        self.history.delete(ids[0])
        self.assertFalse(audio.exists())
        self.assertFalse(self.history.pending_suggestions())
        unrelated = self.root / "keep.wav"
        unrelated.write_bytes(b"ok")
        self.history.delete(self.add(audio_path=str(unrelated)))
        self.assertTrue(unrelated.exists())
        stamp = self.history.get(ids[1])["created_at"]
        self.history.delete(ids[1])
        reused = self.add("New")
        self.assertFalse(self.history.delete(reused, stamp), "a stale confirmation cannot delete a reused id")

    def test_retention_forever_by_default_and_boundary(self):
        old, recent = self.add(), self.add()
        with self.history.connect() as db:
            db.execute("UPDATE dictations SET created_at='2026-10-01T00:00:00+00:00' WHERE id=?", (old,))
            db.execute("UPDATE dictations SET created_at='2026-10-12T00:00:00+00:00' WHERE id=?", (recent,))
        self.assertEqual(Config(self.root)["history_days"], 0)
        self.assertEqual(self.history.prune_days(0), 0)
        self.assertEqual(self.history.prune_days(1, datetime(2026, 10, 13, tzinfo=timezone.utc)), 1)
        self.assertTrue(self.history.get(recent))

    def test_invalid_silence_setting_keeps_the_saved_history_retention(self):
        config = Config(self.root)
        config.path.write_text('{"history_days": 7, "silence_seconds": null}')
        loaded = Config(self.root)
        self.assertEqual((loaded["history_days"], loaded["silence_seconds"]), (7, 3.0))

    def test_swaps(self):
        self.assertEqual(extract_swaps("I read Zefirin today.", "I read Zephyrine today."), (("Zefirin", "Zephyrine"),))
        self.assertEqual(extract_swaps("Go to abc.", "Go to ABC."), (("abc", "ABC"),))
        for before, after in (("hello world", "Hello, world!"), ("I read it.", "I read it calmly."),
                              ("a b c d e", "f g h i j"), ("Read Zef. Sleep.", "Read Zephyrine. Pray.")):
            self.assertEqual(extract_swaps(before, after), ())

    def test_extract_swaps_skips_sentence_check_for_unchanged_words(self):
        from orfeuscribe import learning
        filler = " ".join(f"word{i}" for i in range(400))
        original = f"First sentence. {filler} Zefirin and abc."
        edited = f"First sentence. {filler} Zephyrine and ABC."
        with patch.object(learning, "_is_sentence_initial", wraps=learning._is_sentence_initial) as spy:
            swaps = extract_swaps(original, edited)
        self.assertEqual(swaps, (("Zefirin", "Zephyrine"), ("abc", "ABC")))
        # Only the single case-changed equal token ("abc" -> "ABC") inspects sentence boundaries.
        self.assertLessEqual(spy.call_count, 2)

    def test_suggestion_updates_are_indexed_and_targeted(self):
        for i in range(30):
            ident = self.add(f"Draft with mispel{i}.")
            self.history.amend(ident, f"Draft with Proper{i}.")
        unedited = self.add("Plain dictation without edits.")
        target = self.add("Another note with mispel0.")

        with self.history.connect() as db:
            plan = " ".join(row[3] for row in db.execute(
                "EXPLAIN QUERY PLAN SELECT count(*) FROM suggestion_evidence WHERE suggestion_id=?", (1,)
            ).fetchall())
        self.assertIn("idx_suggestion_evidence_suggestion", plan)

        traced = []
        original_connect = History.connect

        @contextmanager
        def traced_connect(instance):
            with original_connect(instance) as db:
                db.set_trace_callback(traced.append)
                try:
                    yield db
                finally:
                    db.set_trace_callback(None)

        with patch.object(History, "connect", traced_connect):
            self.history.delete(unedited)
            delete_updates = [sql for sql in traced if sql.lstrip().startswith("UPDATE suggestions")]
            traced.clear()
            self.history.amend(target, "Another note with Proper0.")
            amend_updates = [sql for sql in traced if sql.lstrip().startswith("UPDATE suggestions")]
        self.assertEqual(delete_updates, [], "deleting an unedited entry never updates suggestions")
        self.assertEqual(len(amend_updates), 1)
        self.assertIn("WHERE id=", amend_updates[0])
        self.assertEqual([(s["wrong"], s["right"], s["count"]) for s in self.history.pending_suggestions()],
                         [("mispel0", "Proper0", 2)])

    def test_prune_days_batches_database_rescue_and_backup_work(self):
        path = self.root / "batch.db"
        with closing(sqlite3.connect(path)) as db:
            db.execute(OLD_SCHEMA)
            for idx in range(1, 21):
                db.execute("INSERT INTO dictations VALUES (?,'2020-01-01T00:00:00+00:00','e','t','dictation',"
                           "?,?,'s','m',1,1,1,3,NULL)", (idx, f"EXPIRED-{idx}", f"EXPIRED-{idx}"))
            db.execute("INSERT INTO dictations VALUES (21,'2026-10-12T00:00:00+00:00','e','t','dictation',"
                       "'KEEP-RECENT','KEEP-RECENT','s','m',1,1,1,3,NULL)")
            db.commit()
        history = History(path)
        rescue = RescueStore(self.root / "rescue")
        expired_rescue = rescue.save(wav(2), reason="error", history_id=1)
        recent_rescue = rescue.save(wav(2), reason="error", history_id=21)

        rescue_calls = []
        original_remove = RescueStore.remove_linked_many

        def tracked_remove(store, history_ids):
            rescue_calls.append(tuple(history_ids))
            return original_remove(store, history_ids)

        with patch.object(history, "connect", wraps=history.connect) as connect_spy, \
             patch.object(RescueStore, "remove_linked_many", tracked_remove):
            removed = history.prune_days(1, datetime(2026, 10, 13, tzinfo=timezone.utc))
        self.assertEqual(removed, 20)
        self.assertEqual(connect_spy.call_count, 1)
        self.assertEqual(len(rescue_calls), 1)
        self.assertEqual([row["id"] for row in history.search()], [21])
        self.assertIsNone(rescue.get(expired_rescue))
        self.assertIsNotNone(rescue.get(recent_rescue))
        backup_bytes = history.last_backup.read_bytes()
        self.assertNotIn(b"EXPIRED-1", backup_bytes)
        self.assertNotIn(b"EXPIRED-20", backup_bytes)
        self.assertIn(b"KEEP-RECENT", backup_bytes)


class VocabularyTests(Base):
    def test_starts_empty_and_parses(self):
        self.assertEqual(load_vocabulary(self.root / "missing.txt").terms, ())
        self.assertFalse((self.root / "missing.txt").exists(), "loading never creates a file")
        vocab = parse_vocabulary("# comment\n \nZefirin => Zephyrine\nZephyrine\nZEPHYRINE\n => none\nbad =>\nABC")
        self.assertEqual(vocab.terms, ("Zephyrine", "ABC"))
        self.assertEqual(vocab.correct("ZEFIRIN and Zefirinas"), "Zephyrine and Zefirinas")
        self.assertEqual(parse_vocabulary("a => b\nb => c").correct("a b"), "b c")

    def test_correction_pattern_compiles_once_per_vocabulary_instance(self):
        import re
        from orfeuscribe import vocabulary
        lines = [f"w{i} => Term{i}" for i in range(200)] + ["Term0", "TERM0"]
        vocab = parse_vocabulary("\n".join(lines))
        other = parse_vocabulary("\n".join(lines))
        self.assertEqual(len(vocab.terms), 200)
        with patch.object(vocabulary.re, "compile", wraps=re.compile) as compile_spy:
            for _ in range(15):
                self.assertEqual(vocab.correct("w0 and w199"), "Term0 and Term199")
        self.assertEqual(compile_spy.call_count, 1)
        self.assertEqual(vocab, other)
        self.assertEqual(hash(vocab), hash(other))


class ExchangeTests(Base):
    def test_truncated_last_csv_field_cancels_the_whole_import(self):
        self.add("Older entry", note_folder="Ideas, notes")
        self.add("Newer entry")
        path = self.root / "history.csv"
        export_history(self.history, path)
        # Entries are exported newest first. Interrupt the copy inside the last quoted field.
        path.write_bytes(path.read_bytes().rsplit(b'"', 1)[0])
        other = History(self.root / "copy.db")
        with self.assertRaises(CopyError):
            import_history(other, path)
        self.assertEqual(other.search(), [])

    def test_invalid_json_values_in_markdown_report_copy_errors(self):
        self.add("Older entry")
        self.add("Newer entry")
        path = self.root / "history.md"
        export_history(self.history, path)
        original = path.read_text()
        other = History(self.root / "copy.db")
        for value in ("9" * 400, "true"):
            with self.subTest(value=value[:10]):
                path.write_text(original.replace('"recording": 1.0', '"recording": ' + value))
                with self.assertRaises(CopyError):
                    import_history(other, path)
                self.assertEqual(other.search(), [])

    def test_truncated_last_markdown_entry_cancels_the_whole_import(self):
        self.add("First entry")
        self.add("Second entry")
        path = self.root / "history.md"
        export_history(self.history, path)
        path.write_text(path.read_text().rsplit("\n```", 1)[0])
        other = History(self.root / "copy.db")
        with self.assertRaises(ValueError):
            import_history(other, path)
        self.assertEqual(other.search(), [])

    def test_markdown_and_csv_roundtrip_with_injection_guard(self):
        text = '=A formula?\n```orfeuscribe-entry-v1\n{"bad":true}\n```\n<text>\nZephyrine, "word"; café.'
        ident = self.add(text, mode="outline", input_language="la", note_folder="Talks")
        self.history.amend(ident, text + "\nEdit.")
        self.add("Not in the search.")
        expected = self.history.get(ident)
        for suffix in (".csv", ".md"):
            with self.subTest(suffix=suffix):
                path = self.root / ("export" + suffix)
                self.assertEqual(export_history(self.history, path, "Zephyrine"), 1)
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                if suffix == ".csv":
                    self.assertIn("'=A formula?", path.read_text())
                other = History(self.root / ("imported" + suffix + ".db"))
                self.assertEqual(import_history(other, path), 1)
                actual = other.search()[0]
                for key in expected:
                    if key not in ("id", "audio_path"):
                        self.assertEqual(actual[key], expected[key], key)
                self.assertIsNone(actual["audio_path"])

    def test_long_multiline_unicode_entries_survive_both_formats(self):
        # Longer than the csv module's default field limit (131,072 characters).
        long_text = ("Zephyrine, «café» — naïve 🎙️ 中文\nsecond line\r\nthird\rfourth\t\"quoted\"; " * 2000)
        self.assertGreater(len(long_text), 131072)
        ident = self.add(long_text, raw="'" + long_text, mode="outline")
        self.history.amend(ident, "-" + long_text + "\n")
        self.add("A short one.")
        rows = {row["id"]: row for row in self.history.search()}
        for suffix in (".csv", ".md"):
            with self.subTest(suffix=suffix):
                path = self.root / ("long" + suffix)
                self.assertEqual(export_history(self.history, path), 2)
                other = History(self.root / ("long" + suffix + ".db"))
                self.assertEqual(import_history(other, path), 2)
                imported = sorted(other.search(), key=lambda row: row["created_at"])
                for expected, actual in zip(sorted(rows.values(), key=lambda row: row["created_at"]), imported):
                    for key in ("raw", "final", "edited", "mode", "created_at"):
                        self.assertEqual(actual[key], expected[key], key)

    def test_parser_errors_become_safe_messages(self):
        from orfeuscribe import exchange
        self.add("x" * 50)
        path = self.root / "export.csv"
        export_history(self.history, path)
        with patch.object(exchange, "FIELD_LIMIT", 10):
            with self.assertRaises(exchange.CopyError) as caught:
                import_history(self.history, path)
        self.assertNotIn("field limit", str(caught.exception))
        broken = self.root / "broken.csv"
        broken.write_text(path.read_text().splitlines()[0] + "\n1,not-a-date\n")
        with self.assertRaises(exchange.CopyError):
            import_history(self.history, broken)
        self.assertEqual(len(self.history.search()), 1, "nothing was added")
        import csv
        self.assertEqual(csv.field_size_limit(), 131072, "the process-wide limit is restored")

    def test_command_line_reports_a_damaged_copy_without_a_traceback(self):
        import subprocess
        import sys
        from orfeuscribe.exchange import FIELDS, VERSION_FIELD
        broken = self.root / "broken.csv"
        # The right header, then a truncated row (as after an interrupted copy).
        broken.write_text(",".join((VERSION_FIELD, *FIELDS)) + "\n1,\"unterminated\n", encoding="utf-8")
        run = subprocess.run([sys.executable, "-m", "orfeuscribe", "--import", str(broken), "--history",
                              str(self.root / "cli.db")], capture_output=True, text=True, timeout=60,
                             cwd=Path(__file__).resolve().parent.parent)
        self.assertEqual(run.returncode, 1)
        self.assertNotIn("Traceback", run.stderr)
        self.assertIn("The copy is damaged or was not exported by Orfeu Scribe.", run.stderr)

    def test_invalid_entry_rolls_back_everything(self):
        self.add()
        path = self.root / "broken.md"
        export_history(self.history, path)
        path.write_text(path.read_text() + '\n```orfeuscribe-entry-v1\n{"bad":true}\n```\n')
        with self.assertRaises(ValueError):
            import_history(self.history, path)
        self.assertEqual(len(self.history.search()), 1)


class NotesTests(Base):
    def test_append_only_allowlist_links_and_symlinks(self):
        root = self.root / "notes"
        root.mkdir()
        (root / "Zephyrine.md").write_text("An earlier note.")
        vocab = parse_vocabulary("Zephyrine\nOrrery")
        path = append_folder_note("Zephyrine and Orrery.", {"wm_class": "gedit"}, "Ideas", ["Ideas"], vocab, root,
                                  wikilinks=True)
        before = path.read_bytes()
        append_folder_note("Another point.", {}, "Ideas", ["Ideas"], vocab, root)
        self.assertTrue(path.read_bytes().startswith(before))
        self.assertIn("[[Zephyrine]] and Orrery.", path.read_text())
        self.assertEqual(path.read_text().count("# Ideas"), 1)
        self.assertEqual(link_vocabulary("[[Zephyrine]] and Zephyrine.", vocab, root), "[[Zephyrine]] and [[Zephyrine]].")
        for name in ("../out", "Ideas/child", "a..b", "a\\b", "Other"):
            with self.assertRaises(ValueError):
                append_folder_note("no", {}, name, ["Ideas"], vocab, root)
        with self.assertRaises(ValueError):
            append_folder_note("no", {}, "Ideas", ["Ideas"], vocab, "")
        (root / "Link").symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError):
            append_folder_note("no", {}, "Link", ["Link"], vocab, root)
        victim = self.root / "keep.txt"
        victim.write_text("Before")
        inbox = root / "Inbox"
        inbox.mkdir()
        (inbox / "2026-10-13.md").symlink_to(victim)
        with self.assertRaises(OSError):
            append_folder_note("no", {}, "", ["Inbox"], vocab, root, now=datetime(2026, 10, 13, 12, tzinfo=timezone.utc))
        self.assertEqual(victim.read_text(), "Before")


class RescueStoreTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = RescueStore(Path(temp.name) / "rescue")

    def test_private_files_and_metadata(self):
        ident = self.store.save(wav(), reason="error", message="network", context={"wm_class": "gedit", "title": "x"},
                                mode="email", request={"operation": "dictation", "snapshot": {"pid": 1}, "input_language": "en"})
        self.assertEqual(stat.S_IMODE(os.stat(self.store.directory).st_mode), 0o700)
        for suffix in (".wav", ".json"):
            self.assertEqual(stat.S_IMODE(os.stat(self.store.directory / f"{ident}{suffix}").st_mode), 0o600)
        item = self.store.get(ident)
        self.assertEqual((item["reason"], item["mode"], item["context"]["wm_class"]), ("error", "email", "gedit"))
        self.assertNotIn("snapshot", item["request"])
        self.assertEqual(self.store.audio(ident), wav())

    def test_no_speech_is_not_kept_and_expiry(self):
        self.assertIsNone(self.store.save(wav(0.1), reason="error"))
        old = self.store.save(wav(), reason="cancelled", now=time.time() - TTL - 60)
        new = self.store.save(wav(), reason="error")
        self.assertEqual([item["id"] for item in self.store.items()], [new])
        self.assertFalse((self.store.directory / f"{old}.wav").exists())
        later = time.time() + TTL + 1
        self.assertEqual(self.store.prune(now=later), 1)
        self.assertEqual(list(self.store.directory.iterdir()), [])

    def test_identifiers_outside_the_format_are_refused(self):
        with self.assertRaises(ValueError):
            self.store.audio("../history")
        self.assertIsNone(self.store.get("../../x"))


if __name__ == "__main__":
    unittest.main()
