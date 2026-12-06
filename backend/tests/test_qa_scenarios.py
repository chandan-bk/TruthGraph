"""Phase 7 Deep QA tests covering Scenarios A-H, verification integrity, and security validation."""

import io
from unittest.mock import MagicMock

import pymupdf
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.config import get_settings
from app.main import app
from app.services.demo_service import (
    DEMO_KANNADA_SAMPLE,
    DEMO_OFFICIAL_DOMAIN,
    DEMO_ORIGINAL_NOTICE,
    DEMO_VARIANT_A_TEXT,
    DEMO_VARIANT_B_TEXT,
)
from app.services.gemini_service import GeminiService
from app.services.url_analyzer import analyze_url


@pytest.fixture(autouse=True)
def isolated_qa_env(tmp_path, monkeypatch):
    """Isolate SQLite DB and clear Gemini API key for deterministic QA tests."""
    db_file = tmp_path / "qa_truthgraph.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _make_valid_png_bytes() -> bytes:
    img = Image.new("RGB", (32, 32), color=(15, 23, 42))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_scenario_a_plain_english_forwarded_message():
    client = TestClient(app)
    res = client.post(
        "/api/investigations",
        json={
            "type": "text",
            "language": "en",
            "raw_text": DEMO_VARIANT_A_TEXT,
            "reference_text": DEMO_ORIGINAL_NOTICE,
            "official_domain": DEMO_OFFICIAL_DOMAIN,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["input"]["type"] == "text"
    assert data["overall_verdict"] == "Contradicted"
    tags = {c["mutation_tag"] for c in data["claims"] if c["mutation_tag"]}
    assert "DATE_CHANGED" in tags
    assert len(data["graph"]["nodes"]) >= 5
    assert len(data["graph"]["edges"]) >= 4


def test_scenario_b_kannada_forwarded_message():
    client = TestClient(app)
    res = client.post(
        "/api/investigations",
        json={
            "type": "text",
            "language": "kn",
            "raw_text": DEMO_KANNADA_SAMPLE,
            "use_demo_reference": True,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["input"]["language"] == "kn"
    assert data["overall_verdict"] == "Contradicted"
    categories = {c["category"] for c in data["claims"]}
    assert "Deadline" in categories
    assert "Fee" in categories
    assert "Grant Amount" in categories
    assert "Portal URL" in categories
    assert len(data["phishing_analysis"]) == 1
    assert any("Kannada script detected" in w for w in data["warnings"])


def test_scenario_c_pdf_with_selectable_text():
    client = TestClient(app)
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text(
        (72, 72),
        "Meridian Civic Grants Consortium (MCGC)\n"
        "Application Deadline: 15 October 2026\n"
        "Application Fee: Rs. 0 (No application fee)\n"
        "Grant Amount: Rs. 50,000\n"
        "Portal: https://grants.meridian-consortium.example/apply\n"
        "Eligibility: Registered student teams and civic nonprofits in Karnataka\n"
        "Issuing Authority: Meridian Civic Grants Consortium (MCGC)",
    )
    pdf_bytes = doc.tobytes()
    doc.close()

    res = client.post(
        "/api/investigations",
        data={"type": "pdf", "language": "en", "raw_text": "", "use_demo_reference": "true"},
        files={"file": ("matching_notice.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["overall_verdict"] == "Supported"
    assert any("PyMuPDF" in w for w in data["warnings"])
    assert data["mutation_fingerprint"]["total_mutations"] == 0


def test_scenario_d_image_synthetic_notice_mocked_gemini_and_fallback(monkeypatch):
    client = TestClient(app)
    png_bytes = _make_valid_png_bytes()

    # 1. Without Gemini key + no caption -> fails cleanly with 400 (cannot OCR without key or text)
    no_text_res = client.post(
        "/api/investigations",
        data={"type": "image", "language": "en", "raw_text": "", "use_demo_reference": "true"},
        files={"file": ("notice.png", io.BytesIO(png_bytes), "image/png")},
    )
    assert no_text_res.status_code == 400

    # 2. Mocked Gemini multimodal extraction returning structured synthetic text
    fake_client = MagicMock()
    fake_model_entry = MagicMock()
    fake_model_entry.name = "models/gemini-2.5-flash"
    fake_model_entry.supported_actions = ["generateContent"]
    fake_client.models.list.return_value = [fake_model_entry]
    fake_gen_res = MagicMock()
    fake_gen_res.text = (
        '{"extracted_text": "MCGC Grant Deadline: 30 October 2026. Pay ₹450 fee at '
        'http://meridian-grants-portal.xyz/verify-fee", "detected_language": "en", '
        '"translated_english": null, "claims": []}'
    )
    fake_client.models.generate_content.return_value = fake_gen_res

    monkeypatch.setenv("GEMINI_API_KEY", "FAKE_SECRET_KEY_XYZ_999")
    get_settings.cache_clear()
    monkeypatch.setattr(GeminiService, "_get_client", lambda self: fake_client)

    ocr_res = client.post(
        "/api/investigations",
        data={"type": "image", "language": "en", "raw_text": "", "use_demo_reference": "true"},
        files={"file": ("synthetic_notice.png", io.BytesIO(png_bytes), "image/png")},
    )
    assert ocr_res.status_code == 200
    data = ocr_res.json()
    assert data["overall_verdict"] == "Contradicted"
    tags = {c["mutation_tag"] for c in data["claims"] if c["mutation_tag"]}
    assert "DATE_CHANGED" in tags
    assert "FEE_ADDED" in tags
    assert "URL_CHANGED" in tags
    assert "FAKE_SECRET_KEY_XYZ_999" not in ocr_res.text


def test_scenario_e_ai_generated_answer_incorrect_claim():
    client = TestClient(app)
    res = client.post(
        "/api/investigations",
        json={
            "type": "ai_answer",
            "language": "en",
            "raw_text": (
                "The MCGC grant offers ₹50,000 for Karnataka student teams and nonprofits, "
                "and the deadline is 30 October 2026."
            ),
            "use_demo_reference": True,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["overall_verdict"] in {"Contradicted", "Misleading"}
    assert data["mutation_fingerprint"]["has_inferred_links"] is True
    edge_types = {e["relation_type"] for e in data["graph"]["edges"]}
    assert "inferred_lineage" in edge_types


def test_scenario_f_no_reference_source_integrity():
    client = TestClient(app)
    res = client.post(
        "/api/investigations",
        json={
            "type": "text",
            "language": "en",
            "raw_text": "MCGC Grant deadline is 15 October 2026 with ₹50,000 award.",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["overall_verdict"] == "Source Unavailable"
    assert len(data["claims"]) >= 2
    for claim in data["claims"]:
        assert claim["status"] == "Source Unavailable"
        assert claim["evidence"]["evidence_type"] == "unavailable"
        assert claim["evidence"]["source_url"] is None
        assert claim["evidence"]["retrieved_at"] is None
        assert "no official reference" in claim["evidence"]["exact_passage"].lower()


def test_scenario_g_suspicious_and_malformed_urls():
    # Suspicious URL
    suspicious = analyze_url(
        "http://meridian-grants-portal.xyz/verify-fee",
        official_domain=DEMO_OFFICIAL_DOMAIN,
    )
    assert suspicious.risk_level == "Elevated"
    assert any("HTTP" in ind for ind in suspicious.indicators)

    # Malformed IPv6 / incomplete URLs must not crash
    for bad_url in [
        "http://[invalid-ipv6",
        "http://localhost-only",
        "https://user:pass@grants..example/login",
    ]:
        item = analyze_url(bad_url, official_domain=DEMO_OFFICIAL_DOMAIN)
        assert item.risk_level in {"Low", "Moderate", "Elevated", "Indeterminate"}
        assert len(item.indicators) >= 1


def test_scenario_h_multiple_altered_claims_including_mixed_sentence():
    client = TestClient(app)
    altered_text = (
        "Issuing Authority: Apex Fake Consortium\n"
        "Eligibility: Only commercial enterprises outside Karnataka\n"
        "Grant of ₹25,000 with a ₹750 processing fee. Deadline is 28 November 2026.\n"
        "Apply at http://meridian-grants-portal.xyz/verify-fee"
    )
    res = client.post(
        "/api/investigations",
        json={
            "type": "text",
            "language": "en",
            "raw_text": altered_text,
            "reference_text": DEMO_ORIGINAL_NOTICE,
            "official_domain": DEMO_OFFICIAL_DOMAIN,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["overall_verdict"] == "Contradicted"
    tags = {c["mutation_tag"] for c in data["claims"] if c["mutation_tag"]}
    assert "DATE_CHANGED" in tags
    assert "FEE_ADDED" in tags
    assert "AMOUNT_CHANGED" in tags
    assert "ELIGIBILITY_CHANGED" in tags
    assert "AUTHORITY_CHANGED" in tags
    assert "URL_CHANGED" in tags
    assert data["mutation_fingerprint"]["total_mutations"] >= 6


def test_security_file_and_input_validation_and_gemini_failure(monkeypatch):
    client = TestClient(app)

    # 1. Empty / whitespace input
    empty_res = client.post(
        "/api/investigations",
        json={"type": "text", "language": "en", "raw_text": "    \n  "},
    )
    assert empty_res.status_code == 400

    # 2. Oversized text input (> 50,000 chars)
    oversized_res = client.post(
        "/api/investigations",
        json={"type": "text", "language": "en", "raw_text": "A" * 50001},
    )
    assert oversized_res.status_code == 413

    # 3. Oversized PDF (> 10 MB)
    huge_pdf = b"%PDF-1.4\n" + (b"0" * (10 * 1024 * 1024 + 64))
    huge_pdf_res = client.post(
        "/api/investigations",
        data={"type": "pdf", "language": "en", "raw_text": ""},
        files={"file": ("huge.pdf", io.BytesIO(huge_pdf), "application/pdf")},
    )
    assert huge_pdf_res.status_code == 413

    # 4. Spoofed/corrupted PNG rejected with 400
    corrupt_img_res = client.post(
        "/api/investigations",
        data={"type": "image", "language": "en", "raw_text": "Deadline: 30 Oct 2026"},
        files={"file": ("fake.png", io.BytesIO(b"not-a-real-png"), "image/png")},
    )
    assert corrupt_img_res.status_code == 400

    # 5. Gemini raises runtime exception & returns unexpected malformed JSON; API key never leaked
    monkeypatch.setenv("GEMINI_API_KEY", "SUPER_SECRET_SHOULD_NOT_LEAK")
    get_settings.cache_clear()
    bad_client = MagicMock()
    bad_client.models.list.side_effect = RuntimeError("Connection error with SUPER_SECRET_SHOULD_NOT_LEAK")
    bad_client.models.generate_content.return_value = MagicMock(text="{invalid json")
    monkeypatch.setattr(GeminiService, "_get_client", lambda self: bad_client)

    fallback_res = client.post(
        "/api/investigations",
        json={
            "type": "text",
            "language": "en",
            "raw_text": DEMO_VARIANT_B_TEXT,
            "use_demo_reference": True,
        },
    )
    assert fallback_res.status_code == 200
    assert "SUPER_SECRET_SHOULD_NOT_LEAK" not in fallback_res.text
    assert fallback_res.json()["overall_verdict"] == "Contradicted"

    # 6. CORS header check for configured frontend origin
    cors_res = client.get(
        "/api/health",
        headers={"Origin": "http://localhost:3000"},
    )
    assert cors_res.status_code == 200
    assert cors_res.headers.get("access-control-allow-origin") == "http://localhost:3000"
