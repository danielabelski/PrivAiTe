"""A `model_name: "*"` provider: the upstream, not PrivAiTe, decides which models exist."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from privaite.config.schema import LiteLLMParams, PrivAiTeConfig, ProviderConfig
from privaite.verify import Capture
from tests.test_api.test_forwarded_params import (
    EMAIL,
    _assert_refused,
    _make_app,
    _no_default_openai_endpoint,  # noqa: F401
    _post,
    _provider,
)

CHAT = "/v1/chat/completions"


@pytest.fixture
def capture():
    server = Capture().start()
    yield server
    server.stop()


def _chat(model, **extra) -> dict:
    return {"model": model, "messages": [{"role": "user", "content": f"mail {EMAIL}"}], **extra}


@pytest.mark.asyncio
@pytest.mark.parametrize("model", ["triage", "cx/gpt-6-sol[1m]", "anthropic/claude-x", "openai/x"])
async def test_an_unlisted_model_reaches_the_upstream_verbatim_and_scrubbed(capture, model):
    app = _make_app(_provider("*", capture.base_url))
    resp = await _post(app, CHAT, _chat(model))
    assert resp.status_code == 200
    assert resp.json()["choices"][0]["message"]["content"] == f"mail {EMAIL}"
    wire = json.loads(capture.bodies[-1])
    assert wire["model"] == model
    assert wire["messages"][0]["content"] == "mail <EMAIL_ADDRESS_PVT_1>"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "model", ["triage", "anthropic/x", "azure/x", "bedrock/x", "gemini/x", "ollama/x"]
)
@pytest.mark.parametrize(
    ("path", "payload"),
    [
        (CHAT, {**_chat(None), "stream": True}),
        ("/v1/completions", {"prompt": f"mail {EMAIL}"}),
        ("/v1/completions", {"prompt": f"mail {EMAIL}", "stream": True}),
        ("/v1/embeddings", {"input": f"mail {EMAIL}"}),
    ],
)
async def test_every_call_path_uses_the_catch_all(capture, path, payload, model):
    app = _make_app(_provider("*", capture.base_url))
    await _post(app, path, {**payload, "model": model})
    assert json.loads(capture.bodies[0])["model"] == model
    assert EMAIL not in capture.bodies[0]
    assert "<EMAIL_ADDRESS_PVT_1>" in capture.bodies[0]


@pytest.mark.asyncio
async def test_forward_params_of_the_catch_all_apply_to_every_model(capture):
    app = _make_app(_provider("*", capture.base_url, forward_params=["top_k"]))
    assert (await _post(app, CHAT, _chat("triage", top_k=5))).status_code == 200
    assert json.loads(capture.bodies[-1])["top_k"] == 5
    _assert_refused(await _post(app, CHAT, _chat("triage", api_base="x")), "api_base")


def test_a_catch_all_next_to_a_named_model_is_refused_at_load():
    with pytest.raises(ValidationError, match="only provider"):
        PrivAiTeConfig(
            providers=[_provider("*", "http://127.0.0.1:9/v1"), _provider("known", None)]
        )


@pytest.mark.asyncio
async def test_without_a_catch_all_an_unknown_model_is_still_404(capture):
    app = _make_app(_provider("known", capture.base_url))
    assert (await _post(app, CHAT, _chat("triage"))).status_code == 404
    assert capture.bodies == []


@pytest.mark.asyncio
@pytest.mark.parametrize("model", [5, ["triage"], {"a": "b"}])
async def test_a_model_that_is_not_a_string_is_refused(capture, model):
    app = _make_app(_provider("*", capture.base_url))
    assert (await _post(app, CHAT, _chat(model))).status_code == 400
    assert capture.bodies == []


@pytest.mark.parametrize(
    "params",
    [
        {"model": "openai/*"},
        {"model": "*", "api_base": "http://127.0.0.1:9/v1"},
        {"model": "gemini/*", "api_base": "http://127.0.0.1:9/v1"},
        {"model": "openai/gpt-4o", "api_base": "http://127.0.0.1:9/v1"},
    ],
)
def test_a_catch_all_without_a_pinned_upstream_is_refused_at_load(params):
    with pytest.raises(ValidationError, match="api_base"):
        ProviderConfig(model_name="*", litellm_params=LiteLLMParams(**params))
