# Understanding `app/security/system_prompt.py`

[`app/security/system_prompt.py`](../../app/security/system_prompt.py) stores the shared system prompt for the Kubernetes and SRE assistant and provides `build_system_prompt()` to return it.

## Prompt responsibilities

The prompt gives the assistant:

- Its domain role and intended audience.
- Guidance to use supplied retrieved context and database results, acknowledge insufficient information, and cite sources.
- Privacy and safety expectations for responses.
- A concise response style and an expected JSON response shape.

These are instructions to the model, not application-level validation. The prompt does not itself enforce the response schema or authorize access to data and tools; those responsibilities belong to application code.

## `HARDENED_SYSTEM_PROMPT`

This module-level constant contains the complete prompt text. Keeping it in one place makes the assistant's shared instructions consistent across requests.

## `build_system_prompt()`

The builder returns the constant unchanged. It takes no arguments and does not add request-specific context. The caller supplies retrieved context and the question separately when assembling the LLM messages.

## How it works with retrieved context

The RAG flow uses this prompt as the system message and formats retrieved chunks separately with [`spotlighting.py`](../../app/security/spotlighting.py). The system instructions describe the expected handling of that context; the spotlighting helper labels the retrieved material in the request.
