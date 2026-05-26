# Celesta Glow E-commerce — PRD

## Original Problem Statement
> https://github.com/shadnazar/ecom.git, clone this — visit prelaunch.celestaglow.com

User wants the GitHub repo cloned into this environment and running, matching the live prelaunch.celestaglow.com site.

## Status (May 26, 2026)
- Repo `https://github.com/shadnazar/ecom.git` cloned and placed in `/app`
- `.git` and `.emergent` platform folders preserved
- `.env` files preserved (MONGO_URL, REACT_APP_BACKEND_URL) — protected vars intact
- Backend dependencies installed (FastAPI, razorpay, stripe, cloudinary, emergentintegrations, etc.)
- Frontend dependencies installed (React 19, Radix UI, Tailwind, craco, etc.)
- Supervisor: `backend` + `frontend` RUNNING
- Site verified loading at preview URL — matches `prelaunch.celestaglow.com` design

## Architecture
- Backend: FastAPI (Python 3.11) + MongoDB, routes under `/api`
- Frontend: React 19 + craco + Tailwind, react-router-dom v7
- Integrations present in codebase: Razorpay, Stripe, SendGrid, Cloudinary, Emergent LLM, WhatsApp, Delhivery

## Known Notes
- Cloudinary not configured — image uploads will fail until `CLOUDINARY_CLOUD_NAME/API_KEY/API_SECRET` added
- WhatsApp credentials not configured
- Razorpay running in Test Mode

## Next Action Items
- User to specify what change/feature to work on next
- Optionally configure Cloudinary/WhatsApp/Razorpay live keys

## Backlog
- P1: Configure third-party keys (Cloudinary, WhatsApp, Razorpay live)
- P2: Verify all routes/pages render
