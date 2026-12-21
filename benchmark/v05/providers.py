"""Native Messages and GenerateContent transports for the v0.5 follow-up."""

import json
import os
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

CLAUDE = "claude-haiku-4-5"
GEMINI = "gemini-3.8-flash"
MODELS = (CLAUDE, GEMINI)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def decode(model, response):
    """Retain only the assistant script and numeric usage. Omit thoughts and IDs."""
    if model == CLAUDE:
        reason = {"end_turn": "stop", "max_tokens": "length"}.get(response.get("stop_reason"))
        blocks = [b["text"] for b in response.get("content", []) if b.get("type") == "text"]
        returned = response.get("model")
        tokens = response["usage"]["output_tokens"]
    elif model == GEMINI:
        candidates = response.get("candidates", [])
        if len(candidates) != 1:
            raise ValueError("Expected one Gemini candidate")
        c = candidates[0]
        reason = {"STOP": "stop", "MAX_TOKENS": "length"}.get(c.get("finishReason"))
        blocks = [
            b["text"]
            for b in c.get("content", {}).get("parts", [])
            if "text" in b and not b.get("thought")
        ]
        returned = response.get("modelVersion")
        usage = response["usageMetadata"]
        tokens = usage.get("candidatesTokenCount", 0) + usage.get("thoughtsTokenCount", 0)
    else:
        raise ValueError("Unknown follow-up provider")
    if not reason or not isinstance(tokens, int) or tokens < 0:
        raise ValueError("Incomplete or unsupported response")
    if returned and not (returned == model or returned.startswith(model + "-")):
        raise ValueError("Unexpected model version")
    return dict(
        content="".join(blocks),
        finish_reason=reason,
        usage={"output_tokens": tokens},
        model_returned=returned,
    )


def client(model, budget):
    if model not in MODELS:
        raise ValueError("Unknown model")
    claude = model == CLAUDE
    root = os.environ["ANTHROPIC_BASE_URL" if claude else "GOOGLE_GEMINI_BASE_URL"].rstrip("/")
    u = urlsplit(root)
    if u.scheme != "https" or not u.hostname or u.username or u.password or u.query or u.fragment:
        raise ValueError("Set a trusted HTTPS base URL without credentials or query parameters")
    key = os.environ["ANTHROPIC_API_KEY" if claude else "GEMINI_API_KEY"]
    path = "/v1/messages" if claude else f"/v1beta/models/{model}:generateContent"
    headers = (
        {"x-api-key": key, "anthropic-version": "2023-06-01"} if claude else {"x-goog-api-key": key}
    )
    headers["Content-Type"] = "application/json"

    def complete(name, prompt):
        if name != model:
            raise ValueError("Incorrect transport")
        if claude:
            body = {
                "model": name,
                "max_tokens": budget,
                "messages": [{"role": "user", "content": prompt}],
            }
        else:
            body = {
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"maxOutputTokens": budget},
            }
        req = Request(root + path, data=json.dumps(body).encode(), headers=headers)
        for attempt in range(3):
            try:
                with build_opener(NoRedirect()).open(req, timeout=900) as result:
                    payload = json.load(result)
                return decode(name, payload)
            except HTTPError as e:
                if e.code not in (429, 502, 503, 504) or attempt == 2:
                    raise RuntimeError(f"HTTP {e.code}, no result recorded") from None
                time.sleep(3 ** (attempt + 1))

    return complete
