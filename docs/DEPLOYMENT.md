# Deployment Guide — RecoverAI

## Local Development (Zero Paid APIs)
```bash
git clone https://github.com/aadithyagit/recover-ai.git
cd recover-ai

# Backend
cd backend
python -m pip install -r requirements.txt
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload

# Frontend (separate terminal)
cd frontend
npm install
npm run dev
```

- Frontend Dashboard: `http://localhost:3000`
- FastAPI OpenAPI Docs: `http://localhost:8000/docs`
- Health / Readiness: `http://localhost:8000/health` | `http://localhost:8000/ready`

## Docker Compose
```bash
cp .env.example .env
docker compose up --build
```

> **Verification Note:** Docker Desktop daemon and frontend `node_modules` were not active in this local audit session, so Docker Compose and `next build` should be run in Docker/CI before publishing a live demo URL. Backend tests (`pytest`) run cleanly on Python 3.11.
