"""Public business A2A and a signed adapter to your existing agent callback."""

import hashlib
import hmac
import json
import math
import re
import time
import uuid
from typing import Any, Callable, Dict, Optional
from .client import KaiCallsError, _wrap


class A2AResource:
    """Public customer conversations; an API key grants no owner/fleet privilege."""

    def __init__(self, http: Any):
        self._http = http

    def card(self, handle: str) -> Any:
        return self._http.request("GET", "/api/a2a", query={"handle": handle})

    def send(self, handle: str, text: str, context_id: Optional[str] = None,
             message_id: Optional[str] = None) -> Any:
        if (not _bounded_text(handle, 200) or not isinstance(text, str) or not text.strip()
                or len(text.encode("utf-16-le", errors="surrogatepass")) // 2 > 4000
                or (message_id is not None and not _bounded_text(message_id, 200))
                or (context_id is not None and not _bounded_text(context_id, 512))):
            raise KaiCallsError(0, "invalid_request", "Invalid A2A handle, message or context")
        request_id = message_id if message_id is not None else str(uuid.uuid4())
        message = {"kind": "message", "role": "user", "messageId": request_id,
                   "parts": [{"kind": "text", "text": text}]}
        if context_id is not None:
            message["contextId"] = context_id
        reply = self._http.request("POST", "/api/a2a", query={"handle": handle}, body={
            "jsonrpc": "2.0", "id": request_id, "method": "message/send",
            "params": {"message": message},
        })
        def invalid():
            raise KaiCallsError(200, "invalid_a2a_response", "Invalid A2A response", reply)
        if not isinstance(reply, dict) or reply.get("jsonrpc") != "2.0" or reply.get("id") != request_id:
            invalid()
        if "error" in reply:
            error = reply["error"]
            if (not isinstance(error, dict) or not isinstance(error.get("code"), int)
                    or isinstance(error.get("code"), bool) or not isinstance(error.get("message"), str)):
                invalid()
            raise KaiCallsError(200, "a2a_" + str(error["code"]), error["message"], reply)
        result = reply.get("result")
        if (not isinstance(result, dict) or result.get("kind") != "message" or result.get("role") != "agent"
                or not _bounded_text(result.get("messageId"), 200)
                or not isinstance(result.get("parts"), list) or not 1 <= len(result["parts"]) <= 16
                or any(not isinstance(p, dict) or p.get("kind") != "text" or not isinstance(p.get("text"), str)
                       for p in result["parts"])
                or ("contextId" in result and not _bounded_text(result["contextId"], 512))):
            invalid()
        return _wrap(result)


def _bounded_text(value: Any, maximum: int) -> bool:
    try:
        return isinstance(value, str) and bool(value) and len(value.encode("utf-8")) <= maximum
    except UnicodeError:
        return False


def _context(value: Any) -> bool:
    return _bounded_text(value, 192)


def _identity(value: Any) -> bool:
    return isinstance(value, str) and re.fullmatch(
        r"[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}", value, re.I) is not None


def handle_a2a_request(raw_body: bytes, signature: str, secret: str,
                       handler: Callable[[Dict[str, Any]], Any]) -> Dict[str, Any]:
    """Verify raw bytes before invoking an existing agent. Never approves actions.

    Signature failures raise ValueError (map to HTTP 401). Authenticated request
    and callback errors return JSON-RPC errors. Return the dict as JSON unchanged.
    A fresh signature is not replay protection: deduplicate message_id durably.
    """
    if not isinstance(raw_body, bytes) or len(raw_body) > 65536:
        raise ValueError("A2A raw body must be at most 65536 bytes")
    if not isinstance(secret, str) or not secret or not isinstance(signature, str):
        raise ValueError("Invalid A2A signature")
    match = re.fullmatch(r"t=(\d{1,16}),v1=([a-fA-F0-9]{64})", signature)
    if not match or abs(time.time() - int(match[1])) > 300:
        raise ValueError("Invalid or expired A2A signature")
    expected = hmac.new(secret.encode("utf-8"), match[1].encode("ascii") + b"." + raw_body,
                        hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, match[2].lower()):
        raise ValueError("Invalid A2A signature")
    request_id = None

    def error(code: int, message: str) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}

    try:
        request = json.loads(raw_body.decode("utf-8"))
    except (ValueError, UnicodeError):
        return error(-32700, "Parse error")
    if not isinstance(request, dict):
        return error(-32600, "Invalid request")
    value = request.get("id")
    if isinstance(value, str) or (isinstance(value, (int, float)) and not isinstance(value, bool)
                                  and (not isinstance(value, float) or math.isfinite(value))):
        request_id = value
    if request.get("jsonrpc") != "2.0" or request_id is None:
        return error(-32600, "Invalid request")
    if request.get("method") != "message/send":
        return error(-32601, "Method not found")
    params = request.get("params")
    if not isinstance(params, dict):
        return error(-32602, "Invalid params")
    message, metadata = params.get("message"), params.get("metadata")
    if (not isinstance(message, dict) or message.get("kind") != "message"
            or message.get("role") != "user" or not isinstance(metadata, dict)):
        return error(-32602, "Invalid public message")
    revision = metadata.get("connection_revision")
    if (metadata.get("source") != "public_a2a" or not _identity(metadata.get("business_id"))
            or not _identity(metadata.get("connection_id")) or not isinstance(revision, int)
            or isinstance(revision, bool) or not 1 <= revision <= 9007199254740991):
        return error(-32602, "Invalid connection identity")
    parts = message.get("parts")
    if not isinstance(parts, list) or not 1 <= len(parts) <= 16 or any(
            not isinstance(p, dict) or p.get("kind") != "text" or not isinstance(p.get("text"), str)
            for p in parts):
        return error(-32602, "Text parts required")
    text = "\n".join(p["text"] for p in parts).strip()
    context_id, message_id = message.get("contextId"), message.get("messageId")
    if (not text or len(text.encode("utf-16-le", errors="surrogatepass")) // 2 > 4000
            or not _bounded_text(message_id, 200)
            or (context_id is not None and not _context(context_id))):
        return error(-32602, "Invalid text or context")
    try:
        text.encode("utf-8")
        message_id.encode("utf-8")
    except UnicodeError:
        return error(-32602, "Invalid UTF-8 text")
    try:
        result = handler({"text": text, "context_id": context_id, "message_id": message_id,
                          "source": "public_a2a", "business_id": metadata["business_id"],
                          "connection_id": metadata["connection_id"], "connection_revision": revision})
        output = {"text": result} if isinstance(result, str) else result
        if (not isinstance(output, dict) or not isinstance(output.get("text"), str)
                or not output["text"].strip() or len(output["text"].encode("utf-8")) > 16000):
            return error(-32603, "Invalid agent response")
        next_context = output.get("context_id", context_id)
        if next_context is not None and not _context(next_context):
            return error(-32603, "Invalid agent context")
        reply = {"kind": "message", "role": "agent", "messageId": str(uuid.uuid4()),
                 "parts": [{"kind": "text", "text": output["text"]}]}
        if next_context is not None:
            reply["contextId"] = next_context
        return {"jsonrpc": "2.0", "id": request_id, "result": reply}
    except Exception:
        return error(-32603, "Agent handler failed")
