"""Shared test helpers for the /chat suites."""

import httpx
from sqlalchemy import select

from app.clients.classifier import ClassifierClient
from app.clients.llm import LLMClient
from app.core.config import get_settings
from app.models import AuditEvent


async def audit_events(app):
    """Every audit row written so far."""
    maker = app.state.sessionmaker
    async with maker() as session:
        result = await session.execute(select(AuditEvent))
        return list(result.scalars())


def override_llm(app, handler):
    """Replace the LLM client with one backed by `handler`."""
    app.state.llm_client = LLMClient(
        api_base="https://llm.test/v1",
        api_key="test-key",
        model="test-model",
        transport=httpx.MockTransport(handler),
    )


def override_classifier(app, handler):
    """Replace the classifier client with one backed by `handler`."""
    app.state.classifier_client = ClassifierClient(
        base_url="http://ml.test", transport=httpx.MockTransport(handler)
    )


def fail_open(app):
    """Run `app` with CLASSIFIER_FAIL_CLOSED=false (the opt-in fail-open mode)."""
    settings = get_settings().model_copy(update={"classifier_fail_closed": False})
    app.dependency_overrides[get_settings] = lambda: settings


def scoring(score, label="injection", version="test-model-0"):
    """A classifier handler that always returns `score`."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json={"label": label, "score": score, "model_version": version}
        )

    return handler


def counting_llm(app, reply="mock reply"):
    """Replace the LLM client with one that records every request it receives.

    Returns the list the handler appends to, so a blocking test can assert the
    prompt never reached the provider. Asserting only the 403 cannot catch a
    handler that forwards first and blocks afterwards.
    """
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, json={"choices": [{"message": {"content": reply}}]})

    override_llm(app, handler)
    return calls
