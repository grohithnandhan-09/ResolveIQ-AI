# ResolveIQ AI — Deployment Guide

## 1. Hindsight Cloud Setup
1. Sign in to [Hindsight Cloud](https://ui.hindsight.vectorize.io/).
2. Generate an API key (`hsk_...`).
3. Use `HINDSIGHT_BASE_URL=https://api.hindsight.vectorize.io`.

## 2. Backend Deployment (Render / Railway / Fly.io)
1. Root directory: `backend`
2. Build command: `pip install -r requirements.txt`
3. Start command: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
4. Environment variables to configure on your hosting provider:
   - `APP_ENV=production`
   - `DEBUG=false`
   - `JWT_SECRET_KEY=<strong-random-64-char-secret>`
   - `DATABASE_URL=<postgresql+psycopg://...>` (Render Postgres recommended; SQLite on Render free tier is ephemeral)
   - `CORS_ORIGINS=https://resolveiq-frontend-qvpi.onrender.com`
   - `ALLOW_DEMO_SEED=false` (set `true` only with strong non-default `SEED_*_PASSWORD` vars >= 10 chars)
   - `GROQ_API_KEY=<your-groq-key>`
   - `GROQ_MODEL=openai/gpt-oss-120b`
   - `HINDSIGHT_BASE_URL=https://api.hindsight.vectorize.io`
   - `HINDSIGHT_API_KEY=<your-hindsight-key>`
   - `HINDSIGHT_STATUS_CACHE_SECONDS=60`

## 3. Frontend Deployment (Vercel)
1. Import the repository into [Vercel](https://vercel.com/).
2. Set **Root Directory** to `frontend`.
3. Build Command: `npm run build` | Output Directory: `dist`.
4. `frontend/vercel.json` handles React Router client-side fallback rewrites automatically.
5. Add Environment Variable in Vercel:
   - `VITE_API_URL=https://your-backend-service-url.onrender.com`
6. Redeploy so Vite bakes `VITE_API_URL` into the bundle.
