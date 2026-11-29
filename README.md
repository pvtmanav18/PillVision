# PillVision — Simplified Voice-First AI Medicine Companion

**One companion. Two primary actions. One simple conversation.**

PillVision helps elderly people and everyday users understand prescriptions, ask questions naturally by voice, and organize confirmed medication routines across **English, Hindi, Gujarati, Marathi, and Kannada**.

---

## Core Experience

1. **Talk to AI** — Tap the animated emerald-and-gold microphone orb to ask medicine, timing, or remaining-supply questions naturally, hear spoken responses, and ask contextual follow-ups.
2. **Show AI** — Capture or upload a prescription, medicine strip, box, or label. PillVision preprocesses the image, extracts structured fields with per-field confidence and source evidence, asks you to confirm uncertain details, and offers to build a visual **Morning / Afternoon / Evening / Night** daily routine.

---

## Architecture

- **`frontend/`**: Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS v4, Framer Motion, TanStack Query, Zustand, Tesseract.js fallback, Web Speech STT/TTS adapter.
- **`backend/`**: Python FastAPI, SQLAlchemy ORM, Alembic migrations, LangChain + LangGraph multi-turn companion graph (`MemorySaver` checkpoints), OpenCV + Pillow image preprocessing, RAG clinical medicine catalog, deterministic inventory & smart reminder tracking (`Confirmed` / `Skipped` / `Missed` / `Unconfirmed`), RBAC + caregiver consent guards.
- **Root Infra**: `docker-compose.yml` (`pgvector/pgvector:pg16`, `redis:7-alpine`, `backend`, `worker`, `frontend`) and `.env.example`.

---

## Quick Start

### 1. Backend
```powershell
pip install -r backend/requirements.txt
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Frontend
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:3000`.

### 3. Tests
```powershell
python -m pytest backend/app/tests/test_pillvision_backend.py -v
npm.cmd --prefix frontend run test
npm.cmd --prefix frontend run build
```
