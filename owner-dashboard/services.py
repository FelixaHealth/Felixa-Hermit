"""The services Felixa Hermit knows. Claude login (the testing-only route) is not one of them: it is never recorded."""
SERVICES = {
    "hermit_engine": {"label": "Hermit engine", "role": "Primary", "ai": False},
    "word_rules": {"label": "Word rules", "role": "Backup", "ai": False},
    "anthropic_api": {"label": "Anthropic API", "role": "Optional", "ai": True},
    "openai_api": {"label": "OpenAI API", "role": "Optional", "ai": True},
    "transcription": {"label": "Transcription", "role": "Feature", "ai": False},
    "file_uploads": {"label": "File uploads", "role": "Feature", "ai": False},
}
ORDER = list(SERVICES)
