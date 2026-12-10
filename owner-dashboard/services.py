"""The services Felixa Hermit knows. The Claude login and the OpenAI login are testing-only readers: it is recorded as its own service, never as the Hermit engine, and has no token price."""
SERVICES = {
    "hermit_engine": {"label": "Hermit engine", "role": "Primary", "ai": False},
    "claude_login": {"label": "Claude login (testing)", "role": "Testing", "ai": False},
    "codex_login": {"label": "OpenAI login (testing)", "role": "Testing", "ai": False},
    "word_rules": {"label": "Word rules", "role": "Backup", "ai": False},
    "anthropic_api": {"label": "Anthropic API", "role": "Optional", "ai": True},
    "openai_api": {"label": "OpenAI API", "role": "Optional", "ai": True},
    "google_api": {"label": "Google API", "role": "Optional", "ai": True},
    "mistral_api": {"label": "Mistral API", "role": "Optional", "ai": True},
    "deepseek_api": {"label": "DeepSeek API", "role": "Optional", "ai": True},
    "xai_api": {"label": "xAI API", "role": "Optional", "ai": True},
    "environment_search": {"label": "Environment Setup", "role": "Optional add-on", "ai": False},
    "transcription": {"label": "Transcription", "role": "Feature", "ai": False},
    "file_uploads": {"label": "File uploads", "role": "Feature", "ai": False},
}
ORDER = list(SERVICES)
