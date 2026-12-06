"""Phase 8 tests for Gemini resilience, Investigation History, Multi-Version Engine, and Counter-Notice QR validation."""

import time
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from google.genai.errors import APIError

from app.config import get_settings
from app.main import app
from app.services.counter_notice_service import validate_public_qr_url
from app.services.demo_service import (
    DEMO_AI_ANSWER_TEXT,
    DEMO_OFFICIAL_DOMAIN,
    DEMO_ORIGINAL_NOTICE,
    DEMO_VARIANT_A_TEXT,
    DEMO_VARIANT_B_TEXT,
)
from app.services.gemini_service import GeminiService


@pytest.fixture(autouse=True)
def isolated_phase8_db(tmp_path, monkeypatch):
    """Isolate SQLite DB and ensure tests never make unintended live Gemini calls."""
    db_file = tmp_path / "phase8_truthgraph.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_gemini_404_model_fallback_and_failure_modes(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "SECRET_PHASE8_KEY_NEVER_LEAK")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-deprecated-99")
    get_settings.cache_clear()

    svc = GeminiService()

    # 1. Invalid model (404) retries once on a valid model from list() and succeeds
    fake_client = MagicMock()
    m1 = MagicMock()
    m1.name = "models/gemini-3.5-flash-lite"
    m1.supported_actions = ["generateContent"]
    fake_client.models.list.return_value = [m1]

    call_count = {"n": 0}

    def side_effect_404_then_ok(model, contents, config):
        call_count["n"] += 1
        if model == "gemini-deprecated-99":
            raise APIError(404, {"error": {"code": 404, "status": "NOT_FOUND", "message": "not found"}}, None)
        res = MagicMock()
        res.text = '{"detected_language": "en", "translated_english": null, "claims": []}'
        return res

    fake_client.models.generate_content.side_effect = side_effect_404_then_ok
    monkeypatch.setattr(GeminiService, "_get_client", lambda self: fake_client)
    res, warn = svc.analyze_text("Deadline is 15 October 2026.", "en")
    assert res is not None
    assert warn is not None and "gemini-3.5-flash-lite" in warn
    assert "SECRET_PHASE8_KEY_NEVER_LEAK" not in warn

    # 2. Quota failure (429) falls back cleanly without leaking secret
    fake_client.models.generate_content.side_effect = APIError(
        429,
        {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": "quota SECRET_PHASE8_KEY_NEVER_LEAK"}},
        None,
    )
    res429, warn429 = svc.analyze_text("Deadline is 15 October 2026.", "en")
    assert res429 is None
    assert "429" in (warn429 or "")
    assert "SECRET_PHASE8_KEY_NEVER_LEAK" not in (warn429 or "")

    # 3. Timeout falls back cleanly
    fake_client.models.generate_content.side_effect = TimeoutError("timed out")
    res_to, warn_to = svc.analyze_text("Deadline is 15 October 2026.", "en")
    assert res_to is None
    assert "timeout" in (warn_to or "").lower()

    # 4. Malformed JSON falls back cleanly
    fake_client.models.generate_content.side_effect = None
    fake_client.models.generate_content.return_value = MagicMock(text="{bad json")
    res_bad, warn_bad = svc.analyze_text("Deadline is 15 October 2026.", "en")
    assert res_bad is None
    assert "malformed" in (warn_bad or "").lower()


def test_investigation_history_ordering_pagination_and_reopen():
    client = TestClient(app)

    created_ids: list[str] = []
    for idx in range(3):
        res = client.post(
            "/api/investigations",
            json={
                "type": "text",
                "language": "en",
                "raw_text": f"Case {idx} deadline is 30 October 2026.",
                "use_demo_reference": True,
            },
        )
        assert res.status_code == 200
        created_ids.append(res.json()["investigation_id"])
        time.sleep(0.01)

    # Newest-first pagination
    page1 = client.get("/api/investigations?limit=2&offset=0")
    assert page1.status_code == 200
    p1 = page1.json()
    assert p1["total"] == 3
    assert len(p1["items"]) == 2
    assert p1["has_more"] is True
    assert p1["items"][0]["investigation_id"] == created_ids[2]
    assert p1["items"][1]["investigation_id"] == created_ids[1]

    page2 = client.get("/api/investigations?limit=2&offset=2")
    assert page2.status_code == 200
    p2 = page2.json()
    assert len(p2["items"]) == 1
    assert p2["has_more"] is False
    assert p2["items"][0]["investigation_id"] == created_ids[0]

    # Reopen individual investigation
    reopen = client.get(f"/api/investigations/{created_ids[0]}")
    assert reopen.status_code == 200
    assert reopen.json()["investigation_id"] == created_ids[0]

    # Missing investigation returns 404
    missing = client.get("/api/investigations/inv-does-not-exist")
    assert missing.status_code == 404


def test_multiversion_investigation_and_append_version():
    client = TestClient(app)

    res = client.post(
        "/api/investigations/multi",
        json={
            "versions": [
                {
                    "label": "Original Notice",
                    "role": "original",
                    "type": "text",
                    "language": "en",
                    "raw_text": DEMO_ORIGINAL_NOTICE,
                },
                {
                    "label": "Variant A",
                    "role": "variant",
                    "type": "text",
                    "language": "en",
                    "raw_text": DEMO_VARIANT_A_TEXT,
                },
                {
                    "label": "Variant B",
                    "role": "variant",
                    "type": "text",
                    "language": "en",
                    "raw_text": DEMO_VARIANT_B_TEXT,
                },
            ],
            "official_domain": DEMO_OFFICIAL_DOMAIN,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["overall_verdict"] == "Contradicted"
    assert len(data["versions"]) == 3
    assert len(data["variant_comparisons"]) == 1

    pair = data["variant_comparisons"][0]
    assert pair["source_label"] == "Variant A"
    assert pair["target_label"] == "Variant B"
    assert "not proven copying" in pair["uncertainty_note"].lower()
    assert any("fee" in d.lower() for d in pair["additional_diffs"])

    inv_id = data["investigation_id"]

    # Append AI Answer as a 4th version
    add_res = client.post(
        f"/api/investigations/{inv_id}/versions",
        json={
            "label": "AI Answer",
            "role": "ai_answer",
            "type": "ai_answer",
            "language": "en",
            "raw_text": DEMO_AI_ANSWER_TEXT,
        },
    )
    assert add_res.status_code == 200
    updated = add_res.json()
    assert len(updated["versions"]) == 4
    assert len(updated["variant_comparisons"]) == 3
    edge_types = {e["relation_type"] for e in updated["graph"]["edges"]}
    assert "observed_diff" in edge_types
    assert "inferred_lineage" in edge_types
    assert "contradicts" in edge_types
    assert "supports" in edge_types
    assert "claim_match" in edge_types


def test_counter_notice_bilingual_and_qr_url_validation():
    client = TestClient(app)

    # 1. Valid public URL -> generates QR target URL + English & Kannada notices
    pub_res = client.post(
        "/api/investigations",
        json={
            "type": "text",
            "language": "en",
            "raw_text": "Deadline extended to 30 October 2026 with ₹450 fee.",
            "reference_text": "Application Deadline: 15 October 2026\nApplication Fee: ₹0",
            "official_domain": "karnataka.gov.in",
            "source_url": "https://karnataka.gov.in/notices/grant-2026",
        },
    )
    assert pub_res.status_code == 200
    cn = pub_res.json()["counter_notice"]
    assert cn["qr_target_url"] == "https://karnataka.gov.in/notices/grant-2026"
    assert cn["qr_unavailable_reason"] is None
    assert "Disputed / Altered Claims" in cn["english_notice"]
    assert "ವಿವಾದಿತ / ಬದಲಾದ ಅಂಶಗಳು" in cn["kannada_notice"]
    assert len(cn["disputed_claims"]) >= 2

    # 2. Unverified investigation -> cautious clarification, no QR URL
    unv_res = client.post(
        "/api/investigations",
        json={
            "type": "text",
            "language": "en",
            "raw_text": "Deadline is 30 October 2026.",
        },
    )
    assert unv_res.status_code == 200
    unv_cn = unv_res.json()["counter_notice"]
    assert unv_cn["qr_target_url"] is None
    assert "Cautious Clarification" in unv_cn["title"]
    assert len(unv_cn["unresolved_claims"]) >= 1

    # 3. Direct unit check blocking localhost, private IPs, and .example domains
    for blocked in [
        "http://localhost:3000/notice",
        "http://127.0.0.1:8000/api",
        "http://192.168.1.50/portal",
        "https://portal.internal.local/apply",
        "https://grants.meridian-consortium.example/notices/1",
    ]:
        ok_url, reason = validate_public_qr_url(blocked)
        assert ok_url is None
        assert reason is not None
