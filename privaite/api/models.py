from __future__ import annotations

import asyncio
import json
import math
import time

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import Response

from privaite.api.dependencies import get_config, get_provider_router
from privaite.config.schema import LiteLLMParams
from privaite.utils.errors import provider_error_response

router = APIRouter(prefix="/v1")


async def _upstream_models(params: LiteLLMParams) -> Response:
    headers = {"authorization": f"Bearer {params.api_key}"} if params.api_key else {}
    try:
        async with httpx.AsyncClient(timeout=10, follow_redirects=False, trust_env=False) as client:
            upstream = await client.get(
                (params.api_base or "").rstrip("/") + "/models", headers=headers
            )
            upstream.raise_for_status()
    except (httpx.HTTPError, httpx.InvalidURL) as exc:
        return provider_error_response(exc)
    return Response(upstream.content, media_type=upstream.headers.get("content-type"))


@router.get("/models", response_model=None)
async def list_models(request: Request) -> dict | Response:
    # In gateway mode this path is shared with Codex, which wants its upstream
    # catalog. Only a caller the auth middleware verified as holding a PrivAiTe
    # key gets PrivAiTe's own list; with auth disabled nobody can prove that, so
    # the route always relays (documented in docs/gateway.md).
    if get_config(request).gateway.enabled and not getattr(request.state, "privaite_client", False):
        from privaite.gateway.routes import relay_models

        return await relay_models(request)

    providers = get_config(request).providers
    if providers and providers[0].model_name == "*":
        return await _upstream_models(providers[0].litellm_params)

    # Resolved here rather than as a dependency: the relay branch above has no
    # use for the core router, which a gateway-only app may not even have.
    models = []
    config = get_config(request)
    provider_router = get_provider_router(request)
    for model_name in provider_router.models:
        models.append(
            {
                "id": model_name,
                "object": "model",
                "created": int(time.time()),
                "owned_by": "privaite",
            }
        )
    upstream = config.gateway.openai_responses if config.gateway.enabled else None
    matching = [
        provider
        for provider in config.providers
        if provider.model_name in provider_router.models
        and provider.litellm_params.model == f"openai/{provider.model_name}"
        and provider.litellm_params.api_base is not None
        and (
            upstream is None
            or provider.litellm_params.api_base.rstrip("/") == upstream.base_url.rstrip("/")
        )
    ]
    base_urls = {(provider.litellm_params.api_base or "").rstrip("/") for provider in matching}
    keys = {provider.litellm_params.api_key for provider in matching}
    authorization_allowed = (
        upstream is None
        or upstream.forward_headers is None
        or any(name.lower() == "authorization" for name in upstream.forward_headers)
    )
    if (
        len(base_urls) == 1
        and len(keys) == 1
        and None not in keys
        and "" not in keys
        and authorization_allowed
    ):
        aliases = {provider.model_name for provider in matching}
        headers = {
            "authorization": f"Bearer {matching[0].litellm_params.api_key}",
            "accept-encoding": "identity",
        }
        try:
            async with asyncio.timeout(5):
                async with httpx.AsyncClient(
                    timeout=5, follow_redirects=False, trust_env=False
                ) as client:
                    async with client.stream(
                        "GET", base_urls.pop() + "/models", headers=headers
                    ) as response:
                        response.raise_for_status()
                        if (
                            response.headers.get("content-encoding", "identity").lower()
                            != "identity"
                        ):
                            return {"object": "list", "data": models}
                        body = bytearray()
                        async for chunk in response.aiter_raw():
                            if len(body) + len(chunk) > 2 * 1024 * 1024:
                                return {"object": "list", "data": models}
                            body.extend(chunk)
                payload = json.loads(body)
            entries = payload.get("data") if isinstance(payload, dict) else None
            if not isinstance(entries, list) or any(
                not isinstance(entry, dict) or not isinstance(entry.get("id"), str)
                for entry in entries
            ):
                return {"object": "list", "data": models}
            ids = [entry["id"] for entry in entries]
            if len(ids) != len(set(ids)):
                return {"object": "list", "data": models}
            by_id = {entry["id"]: entry for entry in entries if entry["id"] in aliases}
            for model in models:
                entry = by_id.get(model["id"])
                if entry is None:
                    continue
                for field in ("context_length", "max_completion_tokens"):
                    value = entry.get(field)
                    if (
                        type(value) in (int, float)
                        and value > 0
                        and (isinstance(value, int) or math.isfinite(value))
                    ):
                        model[field] = value
                capabilities = entry.get("capabilities")
                if isinstance(capabilities, dict):
                    safe = {
                        key: value
                        for key, value in capabilities.items()
                        if key
                        in {
                            "vision",
                            "tools",
                            "reasoning",
                            "streaming",
                            "audio",
                            "supports_vision",
                            "supports_tools",
                            "supports_reasoning",
                            "supports_streaming",
                            "supports_audio",
                        }
                        and isinstance(value, bool)
                    }
                    if safe:
                        model["capabilities"] = safe
        except (httpx.HTTPError, httpx.InvalidURL, ValueError, RecursionError, TimeoutError):
            pass
    return {"object": "list", "data": models}
