# TRUTHGRAPH — Gemini API Verification Report

**Date:** 2026-12-06  
**SDK:** `google-genai` (`3.7.0`)  
**Configuration Source:** `backend/.env` (`GEMINI_API_KEY`, `GEMINI_MODEL`) — loaded strictly on the backend and never exposed to frontend code, HTTP responses, or logs.

---

## 1. Model Connectivity & Discovery

1. Verified `client.models.list()` connectivity against `GEMINI_API_KEY` from `backend/.env`: **PASS** (`19` Gemini `generateContent`-capable models returned).
2. Tested the originally configured `GEMINI_MODEL=gemini-2.5-flash`: **FAILED (`404 NOT_FOUND`)** — the Gemini API returned:
   > `This model models/gemini-2.5-flash is no longer available to new users. Please update your code to use models/gemini-3.5-flash-lite for the latest features and improvements.`
3. Identified currently supported live models in `models.list()`, including:
   - `gemini-3.5-flash-lite` (recommended by API error message)
   - `gemini-3.5-flash`, `gemini-3.6-flash`, `gemini-3.7-flash`, `gemini-3.8-flash`, `gemini-3.1-flash-lite`
4. Updated `backend/.env` and `backend/.env.example` to `GEMINI_MODEL=gemini-3.5-flash-lite`, and enhanced `GeminiService` with:
   - `25s` HTTP request timeout (`HttpOptions(timeout=25000)`).
   - Automatic single-step fallback to `PREFERRED_FALLBACK_MODELS` when a configured model returns `404 NOT_FOUND`.
   - Sanitized error classification for `429` quota/rate limits, timeouts, `404` model errors, and Pydantic validation failures.

---

## 2. Functional Test Results (Real API Calls vs. Mocked Tests)

### A. Real Gemini API Calls (`gemini-3.5-flash-lite`)

| Test | Input | Result | Observed Output |
| --- | --- | --- | --- |
| **English claim extraction** | `DEMO_VARIANT_B_TEXT` | **PASS** | `detected_language="en"`, extracted 4 structured claims (`Amount: ₹50,000`, `Deadline: 30 October 2026`, `Fee: ₹450`, `URL: http://meridian-grants-portal.xyz/verify-fee`), validated via `GeminiTextAnalysisResult` |
| **Kannada language detection & translation** | `DEMO_KANNADA_SAMPLE` | **PASS** | `detected_language="kn"`, accurate `translated_english` preserving original Kannada text separately, extracted 5 structured claims (`Amount`, `Deadline`, `Fee`, `URL`, `Authority`) |
| **Multimodal screenshot OCR** | Synthetic Pillow PNG notice (`720×220`) | **PASS** | `detected_language="en"`, transcribed all 4 notice lines (`MCGC-2026-041`, `30 October 2026`, `Rs. 450`, `http://meridian-grants-portal.xyz/verify-fee`) and extracted 4 structured claims, validated via `GeminiImageExtractionResult` |

### B. Automated Mocked & Fallback Tests (`backend/tests/`)

To conserve API quota and test failure modes deterministically, `pytest` uses mocked Gemini clients for failure injection and isolated fallback testing:
- Missing `GEMINI_API_KEY`: Falls back cleanly to deterministic extraction (`test_image_upload_fallback_without_gemini_key`, `test_scenario_b_kannada_forwarded_message`).
- Invalid model name (`404` -> fallback model retry or deterministic fallback): Covered in Stage 8 tests.
- Quota exhaustion (`429 RESOURCE_EXHAUSTED`), timeouts (`TimeoutError`), and malformed JSON model responses (`ValidationError`): Covered in Stage 8 tests, confirming zero key leakage and clean deterministic fallback.

---

## 3. Verification Integrity Boundaries

- Gemini is used **only** for structured extraction, language detection, Kannada-to-English translation, and screenshot OCR transcription.
- Gemini outputs are **never** treated as verified truth or used to assign `Supported` verdicts; all claim verdicts (`Supported`, `Contradicted`, `Misleading`, `Unverified`, `Source Unavailable`) are computed deterministically against an explicit reference notice.
- When Gemini succeeds, `Investigation.warnings[]` explicitly notes that AI-assisted extraction/translation was used and remains unverified until deterministically compared.

---

## 4. Remaining Limitations

- **API Quota & Latency:** Real Gemini API calls depend on active project quota and network availability; under `429` or timeout conditions, screenshot OCR without user-supplied caption text cannot transcribe image pixels and returns an informative HTTP `400` requesting supplementary text or retry.
- **No external web grounding:** Gemini is intentionally blocked from inventing or claiming external official sources.
