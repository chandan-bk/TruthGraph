# TRUTHGRAPH — Phase 7 Deep QA & Validation Report

**Date:** 2026-12-06  
**Scope:** Full-stack regression testing, Investigation Scenarios A–H, Verification Integrity audit, Security & File Validation, Responsive UI/UX audit across desktop (`1440×900`) and narrower (`768×900`) viewports, and live browser end-to-end verification.

---

## 1. Regression Summary

| Check | Command | Result | Notes |
| --- | --- | --- | --- |
| Backend Pytest Suite | `.\.venv\Scripts\python.exe -m pytest -v` (in `backend/`) | **PASS (19/19)** | Includes `test_health.py` (2), `test_investigations.py` (8), `test_qa_scenarios.py` (9) |
| Frontend ESLint | `npm.cmd run lint` (in `frontend/`) | **PASS** | Zero ESLint errors or warnings |
| Frontend TypeScript | `npx.cmd tsc --noEmit` (in `frontend/`) | **PASS** | Zero type errors |
| Production Build | `npm.cmd run build` (in `frontend/`) | **PASS** | Compiled cleanly; static/app routes generated |
| Live API + Browser QA | Uvicorn (`:8000`) + Next.js (`:3000`) at `1440×900` & `768×900` | **PASS** | Zero console errors, zero HTTP ≥ 400 errors across all verified flows |

---

## 2. Investigation Workflow Scenarios (A–H)

All scenarios below were executed via automated integration tests (`backend/tests/test_qa_scenarios.py`) and/or live browser interaction:

| Scenario | Input Accepted | Claims Extracted | Verdict | Evidence Available | Mutation Fingerprint | Graph Nodes & Edges | UI Inspector / Fallback Behavior | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **A. Plain English forwarded message** (`DEMO_VARIANT_A_TEXT` vs `DEMO_ORIGINAL_NOTICE`) | Yes (`POST /api/investigations`) | Yes (Deadline, Amount, Eligibility, Portal URL, omitted Fee) | `Contradicted` | Yes (User/Demo reference passage + timestamps) | `DATE_CHANGED` detected; URL no longer misclassified as `AUTHORITY_CHANGED` | Source, Variant, and Claim nodes with `observed_diff`, `contradicts`, `supports` edges | Updates inspector & timeline cleanly | **PASS** |
| **B. Kannada forwarded message** (`DEMO_KANNADA_SAMPLE`) | Yes (`language="kn"`) | Yes (Deadline, Fee, Grant Amount, Portal URL) | `Contradicted` | Yes (Synthetic MCGC reference) | `DATE_CHANGED`, `FEE_ADDED`, `URL_CHANGED` | Source, Variant, Claim nodes + Phishing analysis (`meridian-grants-portal.xyz`) | Browser verified HTTP 200; deterministic fallback warning displayed when `GEMINI_API_KEY` is unset | **PASS** |
| **C. PDF with selectable text** (in-memory PyMuPDF PDF matching MCGC baseline) | Yes (`multipart/form-data`, `.pdf`) | Yes (Deadline, Fee `Rs. 0`, Grant Amount `Rs. 50,000`, Eligibility, Authority, Portal URL) | `Supported` | Yes (Matched baseline passages + retrieval timestamp) | `ORIGIN ▸ VERIFIED_MATCH` (`0` mutations) | Source, PDF Variant, Claim nodes with `supports` edges | PyMuPDF extraction note surfaced in `warnings[]` | **PASS** |
| **D. Image containing a synthetic notice** (valid PNG, both mocked Gemini OCR & unconfigured fallback) | Yes (`multipart/form-data`, `.png`) | Yes (via mocked Gemini structured JSON; 400 cleanly returned if no API key AND no caption) | `Contradicted` (on mocked Variant B OCR) | Yes (when reference supplied) | `DATE_CHANGED`, `FEE_ADDED`, `URL_CHANGED` | Source, Variant, Claim nodes | API key never leaked in response; fallback requires supplementary text when key is absent | **PASS** |
| **E. AI-generated answer with incorrect claim** | Yes (`type="ai_answer"`) | Yes (Deadline `30 Oct 2026`, Amount `₹50,000`) | `Misleading` / `Contradicted` | Yes (MCGC reference) | `has_inferred_links: true` | `ai_answer` node connected via dashed `inferred_lineage` edge | Epistemic Boundary strip clarifies similarity-based inference is not proven provenance | **PASS** |
| **F. Input with no reference source** | Yes (`reference_text` omitted) | Yes (extracted deterministically) | `Source Unavailable` | No (`evidence_type="unavailable"`, `source_url=None`, `retrieved_at=None`) | `SUBMITTED ▸ SOURCE_UNAVAILABLE` | `Official Source: Unavailable` node linked via `references` | Inspector shows `Reliability: Unavailable (No Source)` & `Retrieved: Not retrieved (no reference source)` — verified live + Challenge re-evaluation (`inv-bfeb537a0f`) | **PASS** |
| **G. Input containing suspicious & malformed URLs** | Yes | Yes | `Elevated` risk indicator for `.xyz` lookalike; safe handling for malformed IPv6/missing-host URLs | Heuristic indicators + uncertainty notes | `URL_CHANGED` when reference differs | `Portal URL` claim node + `PhishingAnalysisItem` | Never auto-visits links; RapidFuzz similarity + indicators + explicit uncertainty note | **PASS** |
| **H. Multiple altered claims (mixed grant + fee sentence)** | Yes | Yes (Deadline, Fee, Grant Amount, Eligibility, Authority, Portal URL) | `Contradicted` | Yes | `total_mutations >= 6` (`DATE_CHANGED`, `FEE_ADDED`, `AMOUNT_CHANGED`, `ELIGIBILITY_CHANGED`, `AUTHORITY_CHANGED`, `URL_CHANGED`) | All facets represented as claim nodes & edges | All 6 mutation categories extracted cleanly without cross-dropping mixed amounts | **PASS** |

---

## 3. Bugs Discovered & Fixes Applied During QA

1. **Sentence splitter broke on `Rs.` currency abbreviations (`claim_extractor.py`)**
   - *Bug:* `_split_segments` split `"Application Fee: Rs. 0"` and `"Grant Amount: Rs. 50,000"` at `"Rs. "`, separating `"Rs."` from the numeric value and causing Scenario C (`matching_notice.pdf`) to misreport `Grant Amount` as `TEXT_REMOVED` (`Misleading`) instead of `Supported`.
   - *Fix:* Added negative lookbehinds for `Rs.`, `No.`, `Dr.`, `Mr.`, and `Ms.` in `_split_segments`, plus Kannada Unicode (`\u0C80-\u0CFF`) sentence-start splitting.

2. **Mixed grant + fee sentences skipped `Grant Amount` extraction (`claim_extractor.py`)**
   - *Bug:* Any sentence containing `"fee"` caused `Grant Amount` extraction to skip the entire sentence, missing `"Grant of ₹25,000 with a ₹750 processing fee"`.
   - *Fix:* Added `_extract_contextual_money()` to match money tokens by local context window (`fee`/`charge` vs `grant`/`amount`/`award`) so both facets extract cleanly.

3. **Header line containing `"CONSORTIUM"` shadowed `"Issuing Authority:"` (`claim_extractor.py`)**
   - *Bug:* Generic header text matched `Authority` before explicit `"Issuing Authority:"` lines.
   - *Fix:* Explicit `"issuing authority"` / `"issued by"` labels now take precedence over generic header mentions.

4. **Malformed URLs could raise `ValueError` in `urlparse().hostname` (`url_analyzer.py`)**
   - *Bug:* Inputs like `http://[invalid-ipv6` could raise `ValueError` when accessing `parsed.hostname`.
   - *Fix:* Added `_safe_parse_url()` guarding `urlparse`, `.hostname`, and `.port`, returning structured malformed-URL risk indicators cleanly.

5. **Oversized text inputs & spoofed image uploads lacked strict bounds (`schemas.py`, `investigations.py`)**
   - *Bug:* JSON and multipart text fields had no character ceiling, and image uploads checked extension/MIME only without verifying image decodability.
   - *Fix:* Added `MAX_TEXT_CHARS = 50000` (HTTP `413`) and Pillow `Image.verify()` validation on image uploads (HTTP `400` on corrupted/spoofed images).

6. **Raw exception text in Gemini fallback warnings (`gemini_service.py`)**
   - *Bug:* `str(exc)` was interpolated directly into user-visible warnings.
   - *Fix:* Sanitized exception reporting to `type(exc).__name__` so internal client/request details cannot leak into API responses.

7. **Verification integrity & UI clarity (`mutation_analyzer.py`, `ForensicInspectorPane.tsx`)**
   - *Fix:* Prefixed unavailable evidence passages with `[Submitted excerpt — no official reference available]`, added an explicit **Evidence Reliability** pill separate from **Extraction Confidence (%)** and **Uncertainty Note**, added explicit `"Not retrieved (no reference source)"` timestamp display when `retrieved_at` is `null`, and added an explanation sentence under the Overall Investigation Verdict.

8. **React Flow canvas overlaps & auto-fit (`EvidenceGraphCanvas.tsx`, `investigation_service.py`)**
   - *Bug:* Browser QA at `1440×900` and `768×900` revealed: (a) initial load slightly clipped the right Claim column before clicking `Fit View`, (b) the absolute-positioned `Epistemic Boundary` box overlapped top-left nodes, (c) the `MiniMap` occluded bottom Claim nodes, and (d) `language="kn"` on English text emitted `"Kannada script detected..."`.
   - *Fix:* Added `AutoFitOnChange` (`fitView` on `investigation_id` change), moved `Epistemic Boundary` into a non-overlapping strip above the canvas, made `MiniMap` opt-in (off by default via a header toggle), and distinguished Kannada script presence vs. language setting in `investigation_service.py`. Re-verified in live browser at both `1440×900` and `768×900` with `0` node overlaps and `0` clipping in the default view.

---

## 4. Remaining Limitations

1. **Live Gemini API execution unverified in this environment:** `GEMINI_API_KEY` was not configured during QA, so live Gemini multimodal OCR and live Kannada-to-English LLM translation were tested via mocked structured responses (`test_scenario_d_image_synthetic_notice_mocked_gemini_and_fallback`) and deterministic fallback paths rather than a live Google GenAI API call.
2. **Scanned image-only PDFs:** PyMuPDF extracts selectable text only; scanned PDFs without embedded text return HTTP `400` prompting the user to upload as a screenshot image.
3. **Optional MiniMap overlap when toggled ON:** Leaving the MiniMap off by default eliminates all node occlusion; if a user clicks the `Minimap` toggle ON in an 8-node graph, the bottom-right `128×84` minimap can still sit over the bottom-right corner of the lowest Claim node until panned/zoomed.

---

## 5. Exact Reproduction Commands

```powershell
# 1. Backend tests (19 tests)
cd "c:\Users\Chandan B K\Desktop\TruthGraph\backend"
.\.venv\Scripts\python.exe -m pytest -v

# 2. Frontend lint, TypeScript check, and production build
cd "c:\Users\Chandan B K\Desktop\TruthGraph\frontend"
npm.cmd run lint
npx.cmd tsc --noEmit
npm.cmd run build

# 3. Start Backend & Frontend locally
# Terminal 1:
cd "c:\Users\Chandan B K\Desktop\TruthGraph\backend"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000

# Terminal 2:
cd "c:\Users\Chandan B K\Desktop\TruthGraph\frontend"
npm.cmd run start -- -p 3000
```
