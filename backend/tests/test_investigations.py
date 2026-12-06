"""Comprehensive integration tests for TRUTHGRAPH backend services and API routes."""

import io
import pymupdf
import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from app.services.demo_service import (
    DEMO_OFFICIAL_DOMAIN,
    DEMO_ORIGINAL_NOTICE,
    DEMO_VARIANT_A_TEXT,
    DEMO_VARIANT_B_TEXT,
)
from app.services.url_analyzer import analyze_url


@pytest.fixture(autouse=True)
def isolated_test_db(tmp_path, monkeypatch):
    """Use an isolated temporary SQLite DB and ensure no real Gemini calls occur in unit tests."""
    db_file = tmp_path / "test_truthgraph.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_create_investigation_with_demo_reference_detects_mutations_and_persists():
    client = TestClient(app)
    res = client.post(
        "/api/investigations",
        json={
            "type": "text",
            "language": "en",
            "raw_text": DEMO_VARIANT_B_TEXT,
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
    assert "URL_CHANGED" in tags

    # Verify Supported claim exists too (₹50,000)
    statuses = {c["status"] for c in data["claims"]}
    assert "Supported" in statuses

    # Verify phishing URL indicator
    assert len(data["phishing_analysis"]) == 1
    assert data["phishing_analysis"][0]["domain"] == "meridian-grants-portal.xyz"
    assert data["phishing_analysis"][0]["risk_level"] == "Elevated"

    # Verify persistence via GET
    inv_id = data["investigation_id"]
    get_res = client.get(f"/api/investigations/{inv_id}")
    assert get_res.status_code == 200
    assert get_res.json()["investigation_id"] == inv_id


def test_without_reference_returns_source_unavailable_no_fabrication():
    client = TestClient(app)
    res = client.post(
        "/api/investigations",
        json={
            "type": "text",
            "language": "en",
            "raw_text": "Apply before 30 October 2026 at http://meridian-grants-portal.xyz/verify-fee with ₹450 fee.",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["overall_verdict"] == "Source Unavailable"
    assert all(c["status"] == "Source Unavailable" for c in data["claims"])
    assert all(c["evidence"]["evidence_type"] == "unavailable" for c in data["claims"])


def test_challenge_with_supplied_reference_reevaluates_investigation():
    client = TestClient(app)
    create_res = client.post(
        "/api/investigations",
        json={
            "type": "text",
            "language": "en",
            "raw_text": DEMO_VARIANT_B_TEXT,
        },
    )
    assert create_res.status_code == 200
    inv_id = create_res.json()["investigation_id"]
    assert create_res.json()["overall_verdict"] == "Source Unavailable"

    challenge_res = client.post(
        f"/api/investigations/{inv_id}/challenge",
        json={
            "challenger_note": "Supplying official MCGC synthetic notice for deterministic check.",
            "supplied_reference_text": DEMO_ORIGINAL_NOTICE,
            "supplied_source_title": "MCGC Official Notice",
            "supplied_source_url": "https://grants.meridian-consortium.example/notices/mcgc-2026-041",
            "official_domain": DEMO_OFFICIAL_DOMAIN,
        },
    )
    assert challenge_res.status_code == 200
    updated = challenge_res.json()
    assert updated["overall_verdict"] == "Contradicted"
    assert len(updated["challenges"]) == 1
    assert "Re-evaluated" in updated["challenges"][0]["resolution_note"]


def test_ai_answer_marks_inferred_lineage_explicitly():
    client = TestClient(app)
    res = client.post(
        "/api/investigations",
        json={
            "type": "ai_answer",
            "language": "en",
            "raw_text": "The MCGC grant is ₹50,000 and the deadline is 30 October 2026.",
            "use_demo_reference": True,
        },
    )
    assert res.status_code == 200
    data = res.json()
    edge_types = {e["relation_type"] for e in data["graph"]["edges"]}
    assert "inferred_lineage" in edge_types
    assert data["mutation_fingerprint"]["has_inferred_links"] is True


def test_pdf_upload_extraction_and_validation():
    client = TestClient(app)

    # Create a real in-memory PDF using PyMuPDF
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text(
        (72, 72),
        "MCGC Notice Update: Application Deadline: 30 October 2026.\n"
        "Application Fee: Rs. 450 verification fee.\n"
        "Portal: http://meridian-grants-portal.xyz/verify-fee",
    )
    pdf_bytes = doc.tobytes()
    doc.close()

    res = client.post(
        "/api/investigations",
        data={
            "type": "pdf",
            "language": "en",
            "raw_text": "",
            "use_demo_reference": "true",
        },
        files={"file": ("notice.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["input"]["file_name"] == "notice.pdf"
    assert data["overall_verdict"] == "Contradicted"
    assert any("PyMuPDF" in w for w in data["warnings"])

    # Invalid file extension rejected cleanly
    bad_res = client.post(
        "/api/investigations",
        data={"type": "pdf", "language": "en", "raw_text": ""},
        files={"file": ("bad.txt", io.BytesIO(b"hello"), "text/plain")},
    )
    assert bad_res.status_code == 400


def test_image_upload_fallback_without_gemini_key():
    from PIL import Image

    client = TestClient(app)
    img = Image.new("RGB", (16, 16), color=(15, 23, 42))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    png_bytes = buf.getvalue()
    res = client.post(
        "/api/investigations",
        data={
            "type": "image",
            "language": "en",
            "raw_text": "Deadline: 30 October 2026",
            "use_demo_reference": "true",
        },
        files={"file": ("shot.png", io.BytesIO(png_bytes), "image/png")},
    )
    assert res.status_code == 200
    data = res.json()
    assert any("GEMINI_API_KEY" in w for w in data["warnings"])
    assert data["overall_verdict"] == "Contradicted"


def test_url_analyzer_risk_and_uncertainty():
    elevated = analyze_url(
        "http://meridian-grants-portal.xyz/verify-fee",
        official_domain=DEMO_OFFICIAL_DOMAIN,
    )
    assert elevated.risk_level == "Elevated"
    assert elevated.similarity_score > 0
    assert "cannot prove" in elevated.uncertainty_note.lower()

    official = analyze_url(
        f"https://{DEMO_OFFICIAL_DOMAIN}/apply",
        official_domain=DEMO_OFFICIAL_DOMAIN,
    )
    assert official.risk_level == "Low"
    assert official.similarity_score == 100.0


def test_variant_a_does_not_misclassify_url_as_authority_changed():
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
    tags = {c["mutation_tag"] for c in data["claims"] if c["mutation_tag"]}
    assert "DATE_CHANGED" in tags
    assert "AUTHORITY_CHANGED" not in tags
    assert "URL_CHANGED" not in tags
