# TRUTHGRAPH Architecture

## Overview

TRUTHGRAPH separates API routing (`backend/app/routers/`) from forensic business logic (`backend/app/services/`) and shared data contracts (`backend/app/models/schemas.py` and `frontend/src/types/investigation.ts`).

## Backend Services

- `backend/app/services/claim_extractor.py`: Deterministic regex + heuristic claim extraction (dates, fees, amounts, URLs, eligibility, authority) with abbreviation-safe segmentation (`Rs.`, `No.`, etc.) and Kannada script support.
- `backend/app/services/mutation_analyzer.py`: Deterministic diffing between submitted claims and reference notices, emitting explicit mutation tags (`DATE_CHANGED`, `FEE_ADDED`, `URL_CHANGED`, etc.) and honest `Unverified` / `Source Unavailable` states when no reference exists.
- `backend/app/services/multiversion_analyzer.py`: Multi-version investigation engine comparing submitted variants and AI answers against an Original notice and pairwise against one another, separating observed diffs (`observed_diff`) from similarity-based inferences (`inferred_lineage`).
- `backend/app/services/graph_builder.py`: Builds a directed `networkx.DiGraph` containing `source`, `claim`, `variant`, and `ai_answer` nodes, explicitly separating `observed_diff` from `inferred_lineage`.
- `backend/app/services/counter_notice_service.py`: Generates bilingual (English + Kannada) evidence-based counter-notices and cautious clarifications, strictly gating shareable QR code URLs to validated public non-flagged URLs.
- `backend/app/services/url_analyzer.py`: Uses RapidFuzz similarity and structural heuristics to report URL risk indicators with explicit uncertainty notes. Never auto-visits links.
- `backend/app/services/pdf_extractor.py`: Extracts selectable text from uploaded PDFs via PyMuPDF.
- `backend/app/services/gemini_service.py`: Optional Gemini integration (`google-genai`, verified with `gemini-3.5-flash-lite`) for multimodal screenshot OCR, language detection, Kannada-to-English translation, and structured claim extraction, validated by Pydantic with automatic `404` model fallback and deterministic fallback on missing keys, `429` quota, timeouts, or malformed outputs.
- `backend/app/services/database.py`: SQLite persistence for investigations, paginated history (`ORDER BY created_at DESC`), and challenges.
- `backend/app/services/demo_service.py`: Clearly labelled synthetic demonstration dataset (`DEMO DATA`) for **Meridian Civic Grants Consortium (MCGC)** — an invented organization.

## API Endpoints

- `GET /api/health`
- `GET /api/demo/sample`
- `GET /api/demo/presets`
- `GET /api/investigations` (newest-first paginated history)
- `POST /api/investigations` (JSON or multipart text/AI/PDF/image)
- `POST /api/investigations/multi` (batch multi-version comparison)
- `GET /api/investigations/{investigation_id}`
- `POST /api/investigations/{investigation_id}/versions` (append version to existing investigation)
- `POST /api/investigations/{investigation_id}/challenge`
