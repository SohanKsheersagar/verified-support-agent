"""Optional native integrations. Configuration comes exclusively from the server."""

import os


def invoke(model, prompt):
    from langchain.chat_models import init_chat_model

    provider, _, name = model.partition(":")
    credentials = {
        "openai": "OPENAI_API_KEY",
        "google_genai": "GEMINI_API_KEY",
        "anthropic": "ANTHROPIC_API_KEY",
    }
    key = os.environ[credentials[provider]].strip()
    if not name or not key:
        raise ValueError("Missing model or provider credential")
    chat = init_chat_model(name, model_provider=provider, api_key=key, max_retries=0, timeout=12)
    message = chat.invoke(prompt)
    usage = message.usage_metadata or {}
    return message.text, usage.get("total_tokens"), usage.get("input_tokens")
