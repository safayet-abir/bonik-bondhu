"""Our own advisor model (SUG-73/74, OWN_AI_PLAN §6): first for the advisor only, short prompt, vendors behind it
when it is down OR its reply fails the grounding check; LLM_PROVIDER=none still means no AI at all."""
from __future__ import annotations

import httpx

import pytest

from app.ai import reader
from app.ai import advisor
from app.ai.provider import AIUnavailable, Provider, providers
from app.config import get_settings
from tests.api.test_ai_p6 import Fake, tool_call, use
from tests.api.test_risk_p4 import demo_profile, seeded  # noqa: F401  (fixture)


@pytest.fixture(autouse=True)
def _no_reader(monkeypatch):
    """These tests are about the chat-model path; our question reader has its own file (test_reader.py)."""
    monkeypatch.setattr(reader, "answer", lambda *_: None)
    monkeypatch.setattr(reader, "pick", lambda *_: (None, None))


def test_own_first_for_advisor_only(monkeypatch) -> None:
    s = get_settings()
    for k, v in {"LLM_PROVIDER": "groq", "GROQ_API_KEY": "q", "GEMINI_API_KEY": "", "NVIDIA_API_KEY": "",
                 "OWN_AI_URL": "https://own.example/v1/", "OWN_AI_KEY": "k"}.items():
        monkeypatch.setattr(s, k, v)
    plist = providers("advisor")
    assert [p.name for p in plist] == ["own", "groq"]
    assert plist[0].url == "https://own.example/v1" and plist[0].timeout >= 45
    assert plist[0].extra == {"chat_template_kwargs": {"enable_thinking": False}}
    for feature in ("receipt_extraction", "purpose_parse", "news_classify"):
        assert [p.name for p in providers(feature)] == ["groq"]
    monkeypatch.setattr(s, "OWN_AI_URL", "")
    assert [p.name for p in providers("advisor")] == ["groq"]  # empty URL = off, exactly as before
    monkeypatch.setattr(s, "OWN_AI_URL", "https://own.example/v1")
    monkeypatch.setattr(s, "LLM_PROVIDER", "none")
    assert providers("advisor") == []  # AI off means ours too


def test_no_key_sends_no_auth_header(monkeypatch) -> None:
    """13 Dec 2026: an empty key sent "Bearer ", httpx refused it and every own-model call failed unsent."""
    sent = []

    def post(url, **kw):
        sent.append(kw["headers"])
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    monkeypatch.setattr(httpx, "post", post)
    for key in ("", "k"):
        assert Provider("own", "http://x/v1", key, "m", 5).chat([{"role": "user", "content": "hi"}]).text == "ok"
    assert sent == [{}, {"Authorization": "Bearer k"}]


def test_own_reply_and_fallbacks(seeded, client, monkeypatch) -> None:  # noqa: F811
    p = demo_profile(client, "01900000001", "Rahim Store")
    url = f"/api/v1/profiles/{p['id']}/advisor/messages"
    ask = {"message": "Which supplier do I depend on?"}

    own = Fake(tool_call("get_supplier_dependency"), "Supplier 1 gets 65.0% of your purchases.", name="own")
    use(monkeypatch, own)
    r = client.post(url, json=ask).json()
    assert r["mode"] == "llm" and r["reply"].startswith("Supplier 1 gets 65.0%")
    system = own.calls[0]["messages"][0]["content"]
    assert system.startswith("You are Bonik Bondhu AI") and system.count("\n") == advisor.PROMPT_OWN.count("\n")

    # ours invents a number -> the vendor answers (grounded) instead
    vendor = Fake(tool_call("get_supplier_dependency"), "Supplier 1: 65.0%.", name="groq")
    use(monkeypatch, Fake(tool_call("get_supplier_dependency"), "Supplier 1 gets 72% of purchases.", name="own"), vendor)
    r = client.post(url, json=ask).json()
    assert r == {"reply": "Supplier 1: 65.0%.", "language": "en", "tools_used": ["get_supplier_dependency"],
                 "grounded": True, "mode": "llm"}
    assert vendor.calls[0]["messages"][0]["content"] != system  # vendors keep their own prompt

    # ours invents a number and the vendor is down -> template from the tool ours used (never a 503)
    use(monkeypatch, Fake(tool_call("get_supplier_dependency"), "Supplier 1 gets 72%.", name="own"),
        Fake(AIUnavailable("http_503"), name="groq"))
    r = client.post(url, json=ask).json()
    assert r["mode"] == "template" and "65" in r["reply"] and "72" not in r["reply"]

    # ours down -> vendor
    use(monkeypatch, Fake(AIUnavailable("ConnectTimeout"), name="own"), Fake("Hello! Ask me about your money.", name="groq"))
    assert client.post(url, json={"message": "hi"}).json()["mode"] == "llm"
