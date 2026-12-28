# Understanding `app/services/llm_service.py`

[`app/services/llm_service.py`](../../app/services/llm_service.py) provides two small wrappers around the OpenAI chat-completions API. One requests a normal answer; the other requests a JSON-formatted response.

The module reads its API key and default model names from [`app/config.py`](../../app/config.py).

## Shared OpenAI client

`openai_client` is created once when the module is imported:

```python
openai_client = OpenAI(api_key=settings.openai_api_key)
```

Both helper functions reuse this client rather than constructing one for each request.

## `generate()`

`generate(system_prompt, user_message, model=None, temperature=0.0)` requests a regular chat completion.

1. If no model is passed, it uses `settings.llm_model_answer`.
2. It sends `system_prompt` as the system message and `user_message` as the user message.
3. It passes the selected model and temperature to the API.
4. It returns the response text and token counts.

The returned dictionary has this shape:

```python
{
    "text": "...",
    "usage": {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
    },
}
```

If the API response has no message content, `text` is an empty string. If token usage is unavailable, the helper reports zero for each count.

## `generate_with_json()`

`generate_with_json(system_prompt, user_message, model=None, temperature=0.0)` follows the same request and return pattern, with two differences:

- It defaults to `settings.llm_model_grader`, keeping grading calls separate from normal answer generation.
- It passes `response_format={"type": "json_object"}` so the API returns JSON-object-formatted content.

The JSON response is returned as a string under `"text"`; the helper does not decode it into a Python dictionary. A caller that needs structured values must parse the text and validate the resulting data.

## Configuration and errors

The default model names and OpenAI key are defined by the application's settings. Callers may override the model and temperature for an individual request.

The helpers do not catch API or network exceptions, retry requests, or validate the response against an application-specific schema. Errors from the OpenAI SDK propagate to the caller, which is responsible for handling them.

## How the functions differ

| Function | Default model | Response mode |
|---|---|---|
| `generate()` | `llm_model_answer` | Regular text |
| `generate_with_json()` | `llm_model_grader` | JSON object text |

Both helpers return the generated text together with prompt, completion, and total token counts.
