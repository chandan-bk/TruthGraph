# TRUTHGRAPH — Phase 8 Final Report

**Date:** 2026-12-06  
**Status:** Complete & Verified

---

## 1. Features Implemented

1. **Verified Gemini API Integration (`Stage 2`):**
   - Verified live connectivity against `backend/.env` and discovered that `gemini-2.5-flash` returns `404 NOT_FOUND` ("no longer available to new users").
   - Switched default model to the API-recommended `gemini-3.5-flash-lite` in `backend/.env` and `backend/.env.example`.
   - Added `25s` HTTP request timeout (`HttpOptions(timeout=25000)`), automatic single-step `404` fallback across verified live models, sanitized error classification (`429` quota, timeout, `404`, `ValidationError`), and dynamic `Settings` resolution in `GeminiService`.
2. **Investigation History (`Stage 3`):**
   - Added `list_investigations(limit, offset)` in `database.py` (newest-first SQLite ordering + pagination).
   - Added `GET /api/investigations` returning `InvestigationHistoryResponse` (`items`, `total`, `limit`, `offset`, `has_more`) alongside existing `GET /api/investigations/{investigation_id}`.
   - Built `InvestigationHistoryDrawer.tsx` accessible via `History (N)` in `TopBar.tsx`, supporting loading, empty, error, pagination, and one-click restoration of saved investigations after page reload.
3. **Multi-Version Investigation Engine (`Stage 4`):**
   - Built `multiversion_analyzer.py` to compare multiple versions (Original, Variant A, Variant B, AI Answer) deterministically against the Original and pairwise against each other (`VariantPairComparison`), generating per-version mutation fingerprints, unified NetworkX graphs (`observed_diff`, `inferred_lineage`, `supports`, `contradicts`, `references`, `claim_match`), and explicit uncertainty notes stating similarity does not prove copying or authorship.
   - Exposed `POST /api/investigations/multi` and `POST /api/investigations/{investigation_id}/versions`.
   - Added `Single` vs `Multi` mode in `LeftInputPane.tsx`, `+ Add Version` in `ForensicInspectorPane.tsx`, and the `Versions & Diffs` tab in `EvidenceGraphCanvas.tsx`.
4. **Bilingual Counter-Notice & Safe QR Generator (`Stage 5`):**
   - Built `counter_notice_service.py` generating formatted English and Kannada counter-notices (or cautious clarifications when `Source Unavailable` / `Unverified`), separating `disputed_claims`, `verified_facts`, `unresolved_claims`, and `supporting_links`.
   - Implemented strict `validate_public_qr_url()` blocking `localhost`, loopback/private/link-local IPs, reserved domains (`.local`, `.internal`, `.example`, `.test`), malformed URLs, and URLs flagged as `Elevated` risk.
   - Built `CounterNoticePanel.tsx` with English/ಕನ್ನಡ switching, Copy Notice button, and client-side SVG QR rendering via `qrcode`.
5. **Forensic Canvas UI & Integrity Polish (`Stages 6–7`):**
   - Preserved the three-pane dark graphite/navy forensic workstation aesthetic, Kannada script rendering, and strict separation of Extraction Confidence vs. Evidence Reliability vs. Uncertainty Notes.

---

## 2. Files Created or Modified

**Created:**
- `backend/app/services/counter_notice_service.py`
- `backend/app/services/multiversion_analyzer.py`
- `backend/tests/test_phase8_features.py`
- `frontend/src/components/CounterNoticePanel.tsx`
- `frontend/src/components/InvestigationHistoryDrawer.tsx`
- `docs/GEMINI_VERIFICATION.md`
- `docs/PHASE_8_REPORT.md`

**Modified:**
- `backend/.env` (`GEMINI_MODEL` updated from `gemini-2.5-flash` to `gemini-3.5-flash-lite`; `GEMINI_API_KEY` preserved untouched)
- `backend/.env.example`
- `backend/app/models/schemas.py`
- `backend/app/routers/investigations.py`
- `backend/app/services/database.py`
- `backend/app/services/demo_service.py`
- `backend/app/services/gemini_service.py`
- `backend/app/services/investigation_service.py`
- `backend/app/services/mutation_analyzer.py`
- `frontend/package.json` & `frontend/package-lock.json` (added `qrcode` & `@types/qrcode`)
- `frontend/src/types/investigation.ts`
- `frontend/src/lib/api.ts`
- `frontend/src/components/TopBar.tsx`
- `frontend/src/components/LeftInputPane.tsx`
- `frontend/src/components/EvidenceGraphCanvas.tsx`
- `frontend/src/components/ForensicInspectorPane.tsx`
- `frontend/src/app/page.tsx`
- `docs/architecture.md`
- `README.md`

---

## 3. Gemini API Verification Results

See [GEMINI_VERIFICATION.md](file:///c:/Users/Chandan%20B%20K/Desktop/TruthGraph/docs/GEMINI_VERIFICATION.md) for full details.
- `client.models.list()` succeeded (`19` Gemini models returned).
- `gemini-2.5-flash` failed with HTTP `404 NOT_FOUND` (deprecated for new users).
- Updated configuration to `gemini-3.5-flash-lite`, which passed live English extraction, live Kannada language detection & translation, live multimodal screenshot OCR, and Pydantic structured schema validation.

---

## 4. Real API Tests vs. Mocked Tests

- **Real API Tests (executed directly and via live browser):**
  - `models.list()` discovery (`19` models).
  - Live `gemini-3.5-flash-lite` English claim extraction, Kannada translation/extraction, and synthetic PNG screenshot OCR.
  - Live browser Kannada preset (`DEMO: Kannada Forwarded Variant`) end-to-end through FastAPI -> Gemini -> React UI (`Translated English Text (from kn)` rendered).
- **Mocked Tests (in `pytest` to conserve API quota and test error paths deterministically):**
  - Missing `GEMINI_API_KEY` fallback (`test_image_upload_fallback_without_gemini_key`, `test_scenario_b_kannada_forwarded_message`).
  - `404` model fallback retry, `429 RESOURCE_EXHAUSTED`, `TimeoutError`, malformed JSON `ValidationError`, and API key non-leakage (`test_gemini_404_model_fallback_and_failure_modes`, `test_security_file_and_input_validation_and_gemini_failure`).

---

## 5. Backend Test Results

Command: `.\.venv\Scripts\python.exe -m pytest -v` (in `backend/`)  
Result: **23 passed in 3.95s** (zero failures, zero warnings):
- `tests/test_health.py`: 2 passed
- `tests/test_investigations.py`: 8 passed
- `tests/test_phase8_features.py`: 4 passed
- `tests/test_qa_scenarios.py`: 9 passed

---

## 6. Frontend Lint and TypeScript Results

- `npm.cmd run lint` (`eslint .`): **PASS (0 errors)**
- `npx.cmd tsc --noEmit`: **PASS (0 errors)**

---

## 7. Production Build Results

- `npm.cmd run build` (`next build`): **PASS** (`Route (app) / 87.1 kB`, `First Load JS 190 kB`).

---

## 8. Browser Verification Results

Verified live (`http://localhost:3000` ↔ `http://localhost:8000`) across `1440×900` and `768×900` viewports:
- **Console errors:** `0`
- **Failed network requests:** `0`
- **1440×900:** `API Online | Gemini Active`, `History (N)`, Counter-Notice English/Kannada tabs + Copy Notice, QR disabled on `.example` demo domain with explanation, SVG QR rendered (`132×132`) on `https://karnataka.gov.in/notices/grant-2026`, Multi-Version `Demo Set` comparison (`POST /api/investigations/multi` HTTP `200`, `21` nodes / `40` edges, `Versions & Diffs` tab), node selection updating Right Pane, and History persistence after full page reload (`inv-0fe702bfa9` restored with graph & QR).
- **768×900:** Vertical responsive stacking with `0` panel overlaps, `0` horizontal overflow, and clean Kannada rendering (`inv-42e38350f5` via live Gemini translation).

---

## 9. Known Limitations

1. **Workspace Git initialization:** The workspace root does not currently have a `.git` repository (`git status` reports `not a git repository`). `.gitignore` already excludes `backend/.env`, `*.db`, and `frontend/.env*` for when `git init` is run.
2. **Cold-start status flash:** Before initial client `fetchHealth()` resolves on page load, TopBar briefly displays `API Offline | Deterministic Mode` and `History (0)` for a fraction of a second before updating to `API Online | Gemini Active` and `History (N)`.
3. **Image-only PDFs:** PyMuPDF extracts selectable text only; scanned PDFs without embedded text return HTTP `400` prompting upload as an image screenshot.

---

## 10. Exact Commands to Start Backend and Frontend

**Backend (Terminal 1 — `http://localhost:8000`):**
```powershell
cd "c:\Users\Chandan B K\Desktop\TruthGraph\backend"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

**Frontend (Terminal 2 — `http://localhost:3000`):**
```powershell
cd "c:\Users\Chandan B K\Desktop\TruthGraph\frontend"
npm.cmd run dev
```

---

## 11. Instructions for Running the Demo

1. Open `http://localhost:3000`. The synthetic `DEMO DATA` case (`demo-mcgc-2026-041` for the invented **Meridian Civic Grants Consortium**) loads automatically.
2. Click nodes in the React Flow **Evidence Graph** or steps in **Mutation Timeline** / **Versions & Diffs** to inspect observed vs. inferred relationships.
3. Try the **Multi** mode in the Left Pane -> click **Demo Set** -> **Compare All Versions** to run live multi-version comparison.
4. Click **History (N)** in the Top Bar to reopen previously saved cases after refreshing the browser.
5. Inspect the **Counter-Notice** panel in the Right Pane to toggle **English / ಕನ್ನಡ**, copy the notice, and test QR validation (use a real public URL like `https://karnataka.gov.in/...` in Single mode's optional reference fields to see the QR code render).

---

## 12. API Key Privacy & `.gitignore` Confirmation

- `GEMINI_API_KEY` is read exclusively in `backend/app/config.py` from `backend/.env` and never transmitted to the frontend, logged, or embedded in error messages.
- `.gitignore` explicitly excludes `backend/.env`, `frontend/.env*` (except `.env.example`), and `*.db` SQLite databases.
- Verified in automated tests (`test_security_file_and_input_validation_and_gemini_failure`, `test_gemini_404_model_fallback_and_failure_modes`) that injected secrets never appear in API responses or warning messages.
