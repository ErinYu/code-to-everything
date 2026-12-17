"""One prompt per request, with a local cache and an explicit live-call budget."""
from hashlib import sha256
import http.client
import json
import os
from pathlib import Path
import re
import time
import urllib.error
import urllib.request


ARRAY_INSTRUCTION = (
    "You are a machine-readable JSON endpoint. Output exactly one JSON array of two "
    "strings on a single line. The first character must be [ and the last must be ]. "
    "Use plain ASCII double quotes (U+0022) around both strings. No curly quotes, "
    "Markdown, code fences, explanations, or text before or after the array."
)


def digest(value):
    return sha256(value.encode("utf-8")).hexdigest()


def write_json(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def extract(text):
    text = text.strip()
    fenced = re.fullmatch(r"```(?:py|python|json)?\s*\n(.*)\n```", text, re.I | re.S)
    return fenced.group(1).strip() if fenced else text


def request_completion(model, prompt, tokens, instruction=None, *, thinking=False):
    messages = [{"role": "user", "content": prompt}]
    if instruction:
        messages.insert(0, {"role": "system", "content": instruction})
    body = {
        "model": model,
        "messages": messages,
        "max_tokens": tokens, "temperature": 0,
        "thinking": {"type": "disabled"},
    }
    key = os.environ.get("DEEPSEEK_API_KEY")
    if thinking:
        body["thinking"] = {"type": "enabled"}
        body["reasoning_effort"] = "high"
        body.pop("temperature")
    if not key:
        raise RuntimeError("Set DEEPSEEK_API_KEY for uncached generation")
    request = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    start = time.monotonic()
    for attempt in range(1, 4):
        try:
            with urllib.request.urlopen(request, timeout=900 if thinking else 150) as response:
                result = json.load(response)
            break
        except urllib.error.HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504) or attempt == 3:
                raise RuntimeError(f"DeepSeek HTTP {error.code}, no score recorded") from error
        except (http.client.IncompleteRead, ConnectionError, TimeoutError, urllib.error.URLError) as error:
            if attempt == 3:
                raise RuntimeError("DeepSeek transport failed, no score recorded") from error
        time.sleep(2 ** attempt)
    choice = result["choices"][0]
    if choice["finish_reason"] not in ("stop", "length"):
        raise RuntimeError(f"API stopped with {choice['finish_reason']}, no score recorded")
    return {
        "content": choice["message"]["content"] or "",
        "finish_reason": choice["finish_reason"], "usage": result.get("usage"),
        "model_returned": result["model"], "request_id": result["id"],
        "attempts": attempt,
        "elapsed_s": round(time.monotonic() - start, 3),
    }


def completion(directory: Path, model, seed, suite, item, offline, *,
               rule_tokens=256, rule_format="original"):
    tokens = 4096 if suite == "outputs" else rule_tokens
    instruction = ARRAY_INSTRUCTION if suite != "outputs" and rule_format == "array" else None
    record = dict(model=model, seed=seed, suite=suite, id=item["id"],
                  prompt_sha256=digest(item["prompt"]), max_tokens=tokens,
                  temperature=0, thinking="disabled", provider="deepseek")
    if instruction:
        record["system"] = instruction
    key = digest(json.dumps(record, sort_keys=True))
    path = directory / f"{key}.json"
    if path.exists():
        stored = json.loads(path.read_text(encoding="utf-8"))
        if stored["request"] != record:
            raise ValueError(f"Cache mismatch at {path}")
        return stored["response"], key
    if offline:
        raise RuntimeError(f"No cached response for {model} {suite} {item['id']}")
    response = request_completion(model, item["prompt"], tokens, instruction)
    write_json(path, dict(request=record, response=response))
    return response, key
