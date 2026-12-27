"""`gateway.scrub_system`: the agent's own prompt is masked like a message."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from tests.test_gateway.conftest import BoomDetector, FakeDetector, make_gateway_app

OWNER = "Synthetic Owner"
GUEST = "Synthetic Guest"
TERMS = {OWNER: "PERSON", GUEST: "PERSON"}


def _client(app) -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


def _request(path: str, system, turns: list[str]) -> dict:
    messages = [{"role": "user", "content": turn} for turn in turns]
    if path == "/v1/messages":
        return {"model": "m", "max_tokens": 8, "system": system, "messages": messages}
    return {"model": "m", "instructions": system, "input": messages}


ROUTES = [("/v1/messages", "system"), ("/v1/responses", "instructions")]


@pytest.mark.parametrize("path, field", ROUTES)
async def test_prompt_is_masked_and_stays_identical_as_the_conversation_grows(path, field):
    app, upstream = make_gateway_app(detector=FakeDetector(TERMS), scrub_system=True)
    prompts = []
    async with _client(app) as client:
        for turns in (["hi"], [f"write to {GUEST}"], [f"write to {GUEST}", f"and {OWNER}"]):
            body = _request(path, f"Memory: the user is {OWNER}.", turns)
            assert (await client.post(path, json=body)).status_code == 200
            assert OWNER.encode() not in upstream.request.content
            prompts.append(upstream.sent_json()[field])
    assert prompts == ["Memory: the user is <PERSON_PVT_1>."] * 3


async def test_system_blocks_keep_their_cache_marker_and_the_reply_is_restored():
    app, upstream = make_gateway_app(detector=FakeDetector(TERMS), scrub_system=True)
    cache = {"cache_control": {"type": "ephemeral"}}
    system = [
        {"type": "text", "text": "Rules."},
        {"type": "text", "text": f"User {OWNER}", **cache},
    ]
    upstream.set_json({"content": [{"type": "text", "text": "Hello <PERSON_PVT_1>"}]})
    async with _client(app) as client:
        reply = await client.post("/v1/messages", json=_request("/v1/messages", system, ["hi"]))
    assert upstream.sent_json()["system"] == [
        {"type": "text", "text": "Rules."},
        {"type": "text", "text": "User <PERSON_PVT_1>", **cache},
    ]
    assert reply.json()["content"][0]["text"] == f"Hello {OWNER}"


@pytest.mark.parametrize("path, field", ROUTES)
async def test_off_by_default(path, field):
    app, upstream = make_gateway_app(detector=FakeDetector(TERMS))
    async with _client(app) as client:
        await client.post(path, json=_request(path, f"User {OWNER}", ["hi"]))
    assert upstream.sent_json()[field] == f"User {OWNER}"


@pytest.mark.parametrize("path, field", ROUTES)
@pytest.mark.parametrize(
    "options, status",
    [
        ({"detector": FakeDetector(TERMS), "block_entities": ["PERSON"]}, 400),
        ({"detector": BoomDetector()}, 500),
    ],
    ids=["blocked-type", "detector-failure"],
)
async def test_nothing_is_forwarded_when_the_prompt_cannot_be_masked(path, field, options, status):
    app, upstream = make_gateway_app(scrub_system=True, **options)
    async with _client(app) as client:
        reply = await client.post(path, json=_request(path, f"User {OWNER}", []))
    assert reply.status_code == status
    assert upstream.request is None


@pytest.mark.parametrize("path, field", ROUTES)
async def test_a_request_without_a_prompt_gets_none(path, field):
    app, upstream = make_gateway_app(detector=FakeDetector(TERMS), scrub_system=True)
    body = _request(path, None, ["hi"])
    del body[field]
    async with _client(app) as client:
        assert (await client.post(path, json=body)).status_code == 200
    assert field not in upstream.sent_json()
