# ORBIT

**Run your business by speaking. Understand your business by asking.**

ORBIT is a prototype for owner-operated shops. It lets an owner type or speak a short business event, review the interpretation, and confirm it before saving. Its Business Assistant answers a limited set of questions from saved records. ORBIT is not a complete accounting product, and live microphone accuracy has not been verified.

## Get started locally

You need Docker Desktop with Docker Compose. From the repository root:

```powershell
docker compose up --build
```

Open [http://localhost:8080](http://localhost:8080), register a test business, and use fictional data. Check the app at [http://localhost:8080/api/health](http://localhost:8080/api/health). To stop it without deleting saved records, run `docker compose down`.

## Your ORBIT guides

- [Complete user manual](docs/ORBIT_COMPLETE_USER_MANUAL.md) — setup, pages, and how to use ORBIT.
- [Founder cheat sheet](docs/ORBIT_FOUNDER_CHEAT_SHEET.md) — quick startup and recovery steps.
- [Voice command catalogue](docs/ORBIT_VOICE_COMMAND_CATALOGUE.md) — tested phrases and parser limits.
- [Financial workflows](docs/ORBIT_FINANCIAL_WORKFLOWS.md) — sales, receipts, purchases, expenses, and balances.
- [Business Assistant guide](docs/ORBIT_BUSINESS_ASSISTANT_GUIDE.md) — supported questions and how answers are calculated.
- [YouTube demo playbook](docs/ORBIT_YOUTUBE_DEMO_PLAYBOOK.md) — a truthful three-minute walkthrough.

## What to expect

- Every transaction requires review and explicit confirmation before it is saved.
- Voice recognition depends on the browser and device. Type the phrase if the microphone is unavailable, and check the transcript before confirming.
- Gujarati, Hindi, and Indian English parser examples are narrow tested patterns, not proof of broad language support.
- Sales, receipts, purchases, supplier payments, and expenses are separate records. ORBIT does not calculate profit or reconcile bank activity.
- For local use, PostgreSQL data stays in the Docker volume `orbit_postgres_data`. Never use `docker compose down -v` unless you intend to erase that data.

## Stack

React, TypeScript, and Vite frontend; FastAPI and SQLAlchemy backend; PostgreSQL database. No LLM API key is required. The Vercel deployment uses a managed PostgreSQL connection configured in Vercel, not a database file in the deployment.
