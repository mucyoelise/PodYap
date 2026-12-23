"""Gemini client used for scripts, titles and cover art."""

import logging
import os

import httpx
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

load_dotenv()

logger = logging.getLogger("gemini_client")

# Tried in order: the next model is used when one is busy, rate limited or too slow
GEMINI_MODELS = ("gemini-3.8-flash", "gemini-3.5-flash-lite")
GEMINI_TIMEOUT_MS = 90_000


def generate_text(prompt, system=None, pdfs=(), max_tokens=16000, fast=False):
    """Return Gemini's text. pdfs is a list of raw PDF bytes.

    max_tokens includes the model's thinking tokens. fast tries the lighter
    model first.
    """
    models = GEMINI_MODELS[::-1] if fast else GEMINI_MODELS
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY environment variable is required")

    contents = [
        *(types.Part.from_bytes(data=pdf, mime_type="application/pdf") for pdf in pdfs),
        prompt,
    ]
    config = types.GenerateContentConfig(
        system_instruction=system, max_output_tokens=max_tokens
    )
    http_options = types.HttpOptions(timeout=GEMINI_TIMEOUT_MS)

    with genai.Client(api_key=api_key, http_options=http_options) as client:
        for model in models:
            try:
                response = client.models.generate_content(
                    model=model, contents=contents, config=config
                )
                break
            except (errors.APIError, httpx.TimeoutException) as e:
                code = getattr(e, "code", None)
                retryable = code is None or code == 429 or code >= 500
                if not retryable or model == models[-1]:
                    raise
                logger.warning(f"{model} unavailable ({code or 'timeout'}), trying next")

    reason = response.candidates[0].finish_reason if response.candidates else None
    if reason != types.FinishReason.STOP or not (response.text or "").strip():
        raise ValueError(f"Gemini did not return a complete answer ({reason})")
    logger.info(f"Text generated with {model}")
    return response.text
