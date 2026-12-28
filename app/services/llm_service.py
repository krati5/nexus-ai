"""Small wrappers around OpenAI chat completions used by the application."""

from openai import OpenAI

from app.config import settings


# Reuse one client for both helpers, configured with the application's API key.
openai_client = OpenAI(api_key=settings.openai_api_key)


def generate(system_prompt: str, user_message: str, model: str | None = None, temperature: float = 0.0) -> dict:
    """Generate a regular text response and return it with token usage."""
    # Use the answer model unless the caller explicitly requests another one.
    if model is None:
        model = settings.llm_model_answer

    # Send the system instructions and the user's input as separate chat messages.
    response = openai_client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        temperature=temperature,
    )

    # The SDK may return no text content; normalize that case to an empty string.
    text = response.choices[0].message.content or ""

    # Keep token counts alongside the answer for usage tracking by the caller.
    # A missing usage object is represented by zeros.
    usage = {
        "prompt_tokens": response.usage.prompt_tokens if response.usage else 0,
        "completion_tokens": response.usage.completion_tokens if response.usage else 0,
        "total_tokens": response.usage.total_tokens if response.usage else 0,
    }

    return {"text": text, "usage": usage}

def generate_with_json(
    system_prompt: str,
    user_message: str,
    model: str | None = None,
    temperature: float = 0.0,
) -> dict:
    """Request a JSON-object response and return its text with token usage."""
    # Grading calls use a separate default model from normal answer generation.
    if model is None:
        model = settings.llm_model_grader

    # JSON-object mode asks the API to format the model output as valid JSON.
    response = openai_client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        temperature=temperature,
        # Request the API to format the response as a JSON object.
        response_format={"type": "json_object"},
    )

    # Keep the JSON as response text; this helper does not parse it into Python data.
    text = response.choices[0].message.content or ""

    # Report usage consistently with generate(), including when usage is absent.
    usage = {
        "prompt_tokens": response.usage.prompt_tokens if response.usage else 0,
        "completion_tokens": response.usage.completion_tokens if response.usage else 0,
        "total_tokens": response.usage.total_tokens if response.usage else 0,
    }
    return {"text": text, "usage": usage}