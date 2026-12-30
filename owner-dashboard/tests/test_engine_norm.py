import unittest

import licensing


class EngineNorm(unittest.TestCase):
    def test_phantom_can_have_several_readers_and_hermit_has_one(self):
        self.assertEqual(licensing.engine_norm("phantom", "claude_login,openai_login,ollama"), "claude_login,openai_login,ollama")
        self.assertEqual(licensing.engine_norm("phantom", "ollama, ollama,claude"), "ollama,claude")
        self.assertEqual(licensing.engine_norm("phantom", "claude"), "claude")
        self.assertIsNone(licensing.engine_norm("phantom", "claude_login,nope"))
        self.assertIsNone(licensing.engine_norm("phantom", ""))
        self.assertEqual(licensing.engine_norm("hermit", "engine_claude"), "engine_claude")
        self.assertIsNone(licensing.engine_norm("hermit", "claude_login,engine"))

    def test_the_hermit_form_options_all_name_a_hermit_function(self):
        keys = {k for k, _, _, _ in licensing.CATALOGS["hermit"]}
        for k in ("escalation", "stage", "patternmap", "toxic", "deescalation", "results", "predictive", "health", "live", "decipher", "chat"):
            self.assertIn(k, keys)


if __name__ == "__main__":
    unittest.main()
