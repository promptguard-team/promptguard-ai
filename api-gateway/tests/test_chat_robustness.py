import asyncio
import time

import anyio
import httpx
import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.clients.classifier import ClassifierClient
from app.models import AuditAction, Base, MLStatus
from tests.helpers import audit_events, override_classifier, override_llm, scoring


async def test_maximum_length_prompt_completes_promptly(app, client, auth_headers):
    # 32 000 characters is exactly ChatRequest's ceiling. "sk-" followed by
    # hyphenated filler is the shape that made the OpenAI-key rule backtrack
    # quadratically and freeze the event loop for seconds. A linear scan takes
    # milliseconds, so the generous bound only trips on a real regression.
    prompt = ("sk-" + "a-" * 16000)[:32000]
    assert len(prompt) == 32000
    started = time.perf_counter()
    resp = await client.post("/chat", json={"prompt": prompt}, headers=auth_headers)
    elapsed = time.perf_counter() - started
    # This prompt matches no rule today, so the whole path (rules, classifier,
    # provider, audit) runs. Accepting 403 as well would let a rule change
    # quietly reduce this to a test of the rule engine alone.
    assert resp.status_code == 200
    assert elapsed < 2.0


@pytest_asyncio.fixture
async def file_db(app, tmp_path):
    """Back the app with a file database whose sessions get their own connections.

    The shared `app` fixture uses one in-memory connection (StaticPool) for every
    session. Concurrent requests then interleave their transactions on that one
    connection, and SQLite raises "cannot commit transaction - SQL statements in
    progress" at random. Production gives each session its own pooled
    connection; so does this.
    """
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'gateway.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    app.state.engine = engine
    app.state.sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    yield
    await engine.dispose()


async def test_concurrent_chats_are_not_starved(app, file_db, client):
    # Registered here rather than through auth_headers so the account is
    # created in file_db's database regardless of fixture ordering.
    credentials = {"email": "chatter@example.com", "password": "secret123"}
    await client.post("/auth/register", json=credentials)
    login = await client.post("/auth/login", json=credentials)
    auth_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    override_classifier(app, scoring(0.05, label="clean"))
    requests = 10
    provider_delay = 0.5

    async def slow_llm(request: httpx.Request) -> httpx.Response:
        await anyio.sleep(provider_delay)
        return httpx.Response(
            200, json={"choices": [{"message": {"content": "mock reply"}}]}
        )

    override_llm(app, slow_llm)
    codes = []

    async def one():
        resp = await client.post(
            "/chat", json={"prompt": "hello there"}, headers=auth_headers
        )
        codes.append(resp.status_code)

    started = time.perf_counter()
    async with anyio.create_task_group() as tg:
        for _ in range(requests):
            tg.start_soon(one)
    elapsed = time.perf_counter() - started

    assert codes == [200] * requests
    # Overlapped, the requests cost about one provider delay (0.5s) plus
    # overhead; run one after another they cost at least 10 * 0.5 = 5s. The
    # bound sits far from both, so it fails only if the requests serialize
    # (a blocked event loop, or a lock/session/connection held across the
    # provider call) and not on a merely slow runner.
    assert elapsed < 2.5


async def test_slow_classifier_does_not_exceed_its_timeout_budget(
    app, client, auth_headers
):
    # httpx.MockTransport never enforces timeouts, so a mocked slow handler
    # would complete and prove nothing. A real socket server that answers
    # after 1.0s makes the 0.2s timeout the only thing that can cut it short.
    answer_delay = 1.0
    body = b'{"label": "clean", "score": 0.0, "model_version": "x"}'

    handlers: set[asyncio.Task] = set()

    async def slow_server(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        handlers.add(asyncio.current_task())
        await reader.read(65536)
        await asyncio.sleep(answer_delay)
        writer.write(
            b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
            + f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n".encode()
            + body
        )
        try:
            await writer.drain()
        except ConnectionError:
            pass
        writer.close()

    server = await asyncio.start_server(slow_server, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    try:
        await app.state.classifier_client.aclose()
        app.state.classifier_client = ClassifierClient(
            base_url=f"http://127.0.0.1:{port}", timeout_seconds=0.2
        )
        started = time.perf_counter()
        resp = await client.post("/chat", json={"prompt": "hi"}, headers=auth_headers)
        elapsed = time.perf_counter() - started
    finally:
        await app.state.classifier_client.aclose()
        server.close()
        for task in handlers:
            task.cancel()
        await asyncio.gather(*handlers, return_exceptions=True)
        await server.wait_closed()

    # A refused or proxied connection would also return fast with `unavailable`,
    # so prove the request actually reached the server and the timeout fired.
    assert handlers
    # The timeout fires at 0.2s; an ignored timeout would wait the full 1.0s.
    assert elapsed < answer_delay * 0.75
    # Fail-closed (the default): the timeout ends the request, not Layer 2.
    assert resp.status_code == 503
    events = await audit_events(app)
    assert len(events) == 1
    assert events[0].action == AuditAction.classifier_error
    assert events[0].ml_status == MLStatus.unavailable


async def test_dribbling_classifier_is_cut_off_by_the_total_budget(
    app, client, auth_headers
):
    # The timeout is a budget for the whole call, not a per-read gap. This
    # server answers with valid headers and then sends the body one byte at a
    # time, well inside any read timeout, so only a total deadline can stop it.
    # Without one, /chat waits out the full dribble and acts on the verdict.
    budget = 0.3
    byte_interval = 0.05
    body = b'{"label": "injection", "score": 0.99, "model_version": "x"}'
    dribble_seconds = len(body) * byte_interval
    assert dribble_seconds > budget * 4

    handlers: set[asyncio.Task] = set()

    async def dribbling_server(
        reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ):
        handlers.add(asyncio.current_task())
        await reader.read(65536)
        writer.write(
            b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
            + f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n".encode()
        )
        try:
            await writer.drain()
            for byte in body:
                writer.write(bytes([byte]))
                await writer.drain()
                await asyncio.sleep(byte_interval)
        except ConnectionError:
            pass
        writer.close()

    server = await asyncio.start_server(dribbling_server, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    try:
        await app.state.classifier_client.aclose()
        app.state.classifier_client = ClassifierClient(
            base_url=f"http://127.0.0.1:{port}", timeout_seconds=budget
        )
        started = time.perf_counter()
        resp = await client.post("/chat", json={"prompt": "hi"}, headers=auth_headers)
        elapsed = time.perf_counter() - started
    finally:
        await app.state.classifier_client.aclose()
        server.close()
        for task in handlers:
            task.cancel()
        await asyncio.gather(*handlers, return_exceptions=True)
        await server.wait_closed()

    # The request really reached the dribbling server rather than failing fast
    # for some unrelated reason.
    assert handlers
    assert elapsed < dribble_seconds / 2
    # The point is that the verdict never arrived and the request was ended
    # (fail-closed, the default) instead of being held open.
    assert resp.status_code == 503
    events = await audit_events(app)
    assert len(events) == 1
    assert events[0].action == AuditAction.classifier_error
    assert events[0].ml_status == MLStatus.unavailable
