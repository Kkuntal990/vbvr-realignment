"""Audited same-model generateContent fallback for stateless text/image requests only.

Caller enforces the original retry delay and one POST. Never use for Omni/continuations.
Current REST responseFormat: https://ai.google.dev/gemini-api/docs/generate-content/structured-output
"""
import json
import socket
import time
import urllib.error
import urllib.request
from urllib.parse import quote


def convert(body):
    if body.get("previous_interaction_id") or "omni" in body["model"] or body.get("store"):
        raise ValueError("generateContent fallback is only for stateless planning, review and images")
    kind = body["response_format"]["type"]
    if kind not in {"text", "image"} or (kind == "text" and body["response_format"].get("mime_type") != "application/json"):
        raise ValueError("Unsupported fallback response type")
    parts = []
    for content in body["input"]:
        if content.get("type") != "user_input":
            raise ValueError("Only single user media prompts are supported")
        for part in content["content"]:
            if part["type"] == "text":
                parts.append({"text": part["text"]})
            elif part["type"] in {"image", "video"} and part.get("data"):
                parts.append({"inlineData": {"mimeType": part["mime_type"], "data": part["data"]}})
            else:
                raise ValueError("Unsupported media part")
    fmt = body["response_format"]
    if kind == "text":
        config = {"responseFormat": {"text": {"mimeType": "APPLICATION_JSON", "schema": fmt["schema"]}}}
    else:
        # Nano Banana's generateContent route uses modality selection + ImageConfig.
        # Its documented responseFormat.image example currently returns INVALID_ARGUMENT.
        config = {"responseModalities": ["TEXT", "IMAGE"], "imageConfig": {
            "aspectRatio": fmt.get("aspect_ratio", "16:9"), "imageSize": fmt.get("image_size", "2K")}}
    thinking = body.get("generation_config", {}).get("thinking_level")
    if thinking:
        config["thinkingConfig"] = {"thinkingLevel": thinking.upper()}
    return {"contents": [{"role": "user", "parts": parts}], "generationConfig": config}


def normalize(response):
    output = []
    for candidate in response.get("candidates", []):
        for part in candidate.get("content", {}).get("parts", []):
            if part.get("thought"):
                continue
            if "text" in part:
                output.append({"type": "text", "text": part["text"]})
            inline = part.get("inlineData", part.get("inline_data", {}))
            mime = inline.get("mimeType", inline.get("mime_type", ""))
            if inline.get("data") and mime.startswith("image/"):
                output.append({"type": "image", "mime_type": mime, "data": inline["data"]})
    return {"id": response.get("responseId"), "steps": [{"type": "model_output", "content": output}],
            "modelVersion": response.get("modelVersion"), "usageMetadata": response.get("usageMetadata"),
            "promptFeedback": response.get("promptFeedback"),
            "finishReasons": [c.get("finishReason") for c in response.get("candidates", [])],
            "transport": "generateContent"}


def call(client, body, key, timeout):
    request_body = convert(body)
    url = client.API + "/models/" + quote(body["model"], safe="") + ":generateContent"
    request = urllib.request.Request(url, data=json.dumps(request_body).encode(),
        headers={"x-goog-api-key": key.secret, "Content-Type": "application/json"}, method="POST")
    start = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            result = json.loads(response.read())
    except urllib.error.HTTPError as exc:
        text = exc.read().decode(errors="replace").replace(key.secret, "[REDACTED]")
        try:
            decoded = json.loads(text)
            if isinstance(decoded, list):
                decoded = next((x for x in decoded if isinstance(x, dict) and "error" in x), {})
            error = decoded.get("error", {}) if isinstance(decoded, dict) else {}
            if not isinstance(error, dict):
                error = {}
        except ValueError:
            error = {}
        raise client.GoogleApiError(f"HTTP {exc.code} ({key.name}, generateContent): "
            + str(error.get("message", text))[:500], exc.code, error.get("status")) from None
    except (TimeoutError, socket.timeout, ConnectionError, urllib.error.URLError) as exc:
        raise client.UnknownOutcomeError(f"{type(exc).__name__} after generateContent POST ({key.name})") from None
    return normalize(result), {"transport": "generateContent", "endpoint": url,
        "attempts": [{"status": 200, "elapsed_s": time.monotonic()-start}]}
