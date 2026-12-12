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


if __name__ == "__main__":
    unittest.main()
