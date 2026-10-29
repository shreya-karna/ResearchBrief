import json
import os
import urllib.request


def _ollama() -> bool:
    return os.getenv("RB_PROVIDER") == "ollama"


def available() -> bool:
    return _ollama() or bool(os.getenv("ANTHROPIC_API_KEY"))


def complete(system: str, user: str, max_tokens: int = 1800) -> str:
    if _ollama():  # fully local: nothing leaves the machine
        body = json.dumps({"model": os.getenv("RB_MODEL", "llama3.1"), "stream": False, "format": "json",
                           "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}).encode()
        req = urllib.request.Request(os.getenv("OLLAMA_URL", "http://localhost:11434") + "/api/chat", body,
                                     {"Content-Type": "application/json"})
        return json.load(urllib.request.urlopen(req, timeout=300))["message"]["content"]
    import anthropic
    r = anthropic.Anthropic().messages.create(
        model=os.getenv("RB_MODEL", "claude-sonnet-5-5"), max_tokens=max_tokens,
        system=system, messages=[{"role": "user", "content": user}])
    return "".join(b.text for b in r.content if b.type == "text")


def parse_json(text: str) -> dict:
    a, b = text.find("{"), text.rfind("}")
    return json.loads(text[a:b + 1])
