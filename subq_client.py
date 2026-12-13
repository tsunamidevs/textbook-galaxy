"""Minimal SubQ chat client. The API key is read from the SUBQ_API_KEY environment variable."""
import json
import os
import time
import urllib.error
import urllib.request

BASE = "https://api.subq.ai/v1"


def _key():
    value = os.environ.get("SUBQ_API_KEY", "").strip()
    if not value:
        raise RuntimeError("Set SUBQ_API_KEY to call the API. Scoring works without it from the cache.")
    return value


def chat(messages, model, max_tokens=8000, timeout=1800, retries=4, **extra):
    """One chat completion. Returns (text, usage). Raises after retries."""
    body = {"model": model, "messages": messages, "max_tokens": max_tokens}
    body.update(extra)
    data = json.dumps(body).encode("utf-8")
    last = None
    for attempt in range(retries):
        request = urllib.request.Request(
            BASE + "/chat/completions", data=data,
            headers={"Authorization": "Bearer " + _key(), "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                out = json.loads(response.read().decode("utf-8"))
            return out["choices"][0]["message"]["content"], out.get("usage", {})
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", "replace")[:500]
            last = RuntimeError("HTTP %s: %s" % (error.code, detail))
            if error.code in (400, 401, 402, 403, 404, 413, 422):
                raise last
        except Exception as error:  # timeouts, resets
            last = RuntimeError(repr(error)[:300])
        time.sleep(15 * (attempt + 1))
    raise last
