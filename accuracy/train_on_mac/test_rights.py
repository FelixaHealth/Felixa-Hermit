"""Commercial-data safeguards: rights codes per row, the commercial filter, quarantine, and what reaches the registry entry."""
import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rights as RT, publish_model as PM

POL = RT.load()


class Rights(unittest.TestCase):
    def test_claude_labels_are_restricted_even_on_a_commercial_corpus(self):
        self.assertEqual(RT.code({"source": "silver:teacher"}, POL), "restricted")
        self.assertEqual(RT.code({"source": "weak:cad", "label_source": "teacher:claude"}, POL), "restricted")
        self.assertEqual(RT.code({"source": "weak:cad"}, POL), "commercial")
        self.assertEqual(RT.code({"source": "weak:conda"}, POL), "unverified")
        self.assertEqual(RT.code({"source": "weak:something_new"}, POL), "unverified")      # an unknown corpus is never assumed commercial

    def test_game_answers_on_made_up_or_real_chats_stay_unverified_until_the_owner_decides(self):
        self.assertEqual(RT.code({"source": "sample", "label_source": "human"}, POL), "unverified")
        self.assertEqual(RT.code({"source": "real", "label_source": "human"}, POL), "unverified")

    def test_a_commercial_run_keeps_only_commercial_rows_and_a_research_run_is_never_commercial(self):
        rows = [{"source": "weak:cad"}, {"source": "silver:teacher"}, {"source": "sample"}, {"source": "weak:civil_comments"}]
        kept, dropped = RT.filter_rows(rows, "commercial", POL)
        self.assertEqual([r["source"] for r in kept], ["weak:cad", "weak:civil_comments"])
        self.assertEqual(dict(dropped), {"restricted": 1, "unverified": 1})
        self.assertEqual(RT.run_rights(kept, "commercial", POL), "commercial")
        self.assertEqual(RT.run_rights(kept, "research", POL), "research_only")
        self.assertEqual(len(RT.filter_rows(rows, "research", POL)[0]), 4)
        with self.assertRaises(ValueError): RT.filter_rows(rows, "anything", POL)

    def test_quarantine_lists_the_claude_files_and_the_models_trained_on_them(self):
        self.assertTrue(RT.quarantined("/x/Felixa-Hermit-teach/teacher/silver_teacher.jsonl", POL))
        self.assertFalse(RT.quarantined("/x/weak_cad.jsonl", POL))
        self.assertEqual({m["folder"] for m in POL["quarantine"]["models"]}, {"runs-14b", "runs-s0"})

    def test_the_registry_entry_carries_task_rights_and_output_check(self):
        rec = {"version": "v1", "date": "2026-12-08", "base": "Qwen/Qwen2.5-0.5B-Instruct", "ollama_model": "hermit-marks-v1", "gate": "inconclusive",
               "data_rights": "research_only", "compat": "pass", "taxonomy_version": "2026.12.08-import", "artifact_sha256": "a" * 64}
        e = PM.build_entry(rec, None, None)
        self.assertEqual((e["task"], e["data_rights"], e["compat"], e["taxonomy_version"]), ("marks", "research_only", "pass", "2026.12.08-import"))
        self.assertEqual(PM.build_entry({"version": "v2", "date": "2026-12-08"}, None, None)["data_rights"], "unverified")


if __name__ == "__main__":
    unittest.main()
