"""
Gemini attaches a "thought signature" to each tool call and rejects the next request
if it is missing. Semantic Kernel doesn't know the field and drops it, so this HTTP
transport remembers the signatures from responses and puts them back into requests.
"""

import json

import httpx


class ThoughtSignatureTransport(httpx.AsyncBaseTransport):
    def __init__(self, inner: httpx.AsyncBaseTransport | None = None):
        self._inner = inner or httpx.AsyncHTTPTransport()
        self._extras: dict[str, dict] = {}   # tool call ID -> Gemini's extra fields

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(await request.aread() or b"{}")
        for message in body.get("messages", []):
            for call in message.get("tool_calls") or []:
                if call.get("id") in self._extras:
                    call["extra_content"] = self._extras[call["id"]]

        headers = {k: v for k, v in request.headers.items() if k.lower() != "content-length"}
        response = await self._inner.handle_async_request(httpx.Request(
            request.method, request.url, headers=headers, json=body, extensions=request.extensions,
        ))
        content = await response.aread()
        await response.aclose()

        if response.status_code == 200:
            for choice in json.loads(content).get("choices", []):
                for call in choice.get("message", {}).get("tool_calls") or []:
                    if call.get("extra_content"):
                        self._extras[call["id"]] = call["extra_content"]

        # The body is already decompressed, so its original encoding headers no longer apply
        headers = {k: v for k, v in response.headers.items()
                   if k.lower() not in ("content-encoding", "content-length", "transfer-encoding")}
        return httpx.Response(response.status_code, headers=headers, content=content)

    async def aclose(self) -> None:
        await self._inner.aclose()
