# TRUTHGRAPH

**Trace the source. Verify the claim. Expose the mutation.**

TRUTHGRAPH is a digital evidence investigation platform built for **HACKFIZZ 1.0**. It extracts structured claims from forwarded messages, PDFs, screenshots, and AI-generated answers, compares multiple versions deterministically against reference notices, constructs a NetworkX evidence graph distinguishing observed differences from similarity-based inferences, persists investigation history in SQLite, generates bilingual (English & Kannada) evidence-based counter-notices with validated public-URL QR codes, and reports phishing URL risk indicators without fabricating official sources.

## Folder Structure

```text
TRUTHGRAPH/
  backend/
    app/
      models/schemas.py
      routers/investigations.py
      services/
        claim_extractor.py
        counter_notice_service.py
        database.py
        demo_service.py
        gemini_service.py
        graph_builder.py
        investigation_service.py
        multiversion_analyzer.py
        mutation_analyzer.py
        pdf_extractor.py
        url_analyzer.py
      config.py
      main.py
    tests/
      test_health.py
      test_investigations.py
      test_phase8_features.py
      test_qa_scenarios.py
    .env.example
    requirements.txt
  frontend/
    src/
      app/
        globals.css
        layout.tsx
        page.tsx
      components/
        CounterNoticePanel.tsx
        EvidenceGraphCanvas.tsx
        ForensicInspectorPane.tsx
        InvestigationHistoryDrawer.tsx
        LeftInputPane.tsx
        TopBar.tsx
      lib/api.ts
      types/investigation.ts
    .env.example
    eslint.config.mjs
    next.config.ts
    package.json
  docs/
    architecture.md
    GEMINI_VERIFICATION.md
    PHASE_8_REPORT.md
    QA_REPORT.md
  .gitignore
  README.md
```

## Installation

### Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
# Optional: set GEMINI_API_KEY in backend/.env (GEMINI_MODEL=gemini-3.5-flash-lite)
```

### Frontend
```powershell
cd frontend
npm.cmd install
Copy-Item .env.example .env.local
```

## Running Locally

### Start Backend (Port 8000)
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

### Start Frontend (Port 3000)
```powershell
cd frontend
npm.cmd run dev
```

## Key Features

- **Three-Pane Forensic Canvas:** Left investigation input (`Single` or `Multi` version mode, PDF/screenshot/AI answer/Kannada), Center interactive React Flow evidence graph + expandable Mutation Timeline & Versions/Pairwise Diffs drawer, Right Forensic Inspector.
- **Investigation History:** Slide-over History drawer backed by SQLite (`GET /api/investigations`) with newest-first pagination and one-click restoration.
- **Multi-Version Engine:** Compare Original + Variant A + Variant B + AI Answer in one batch or append versions incrementally (`POST /api/investigations/multi`, `POST /api/investigations/{id}/versions`).
- **Bilingual Counter-Notice & Safe QR:** Generates English and Kannada counter-notices distinguishing disputed, confirmed, and unresolved claims, and generates QR codes strictly for validated public non-flagged URLs.
