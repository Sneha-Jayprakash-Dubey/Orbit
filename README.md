# ORBIT

**A voice-first business record assistant for India's owner-operated shops.**

ORBIT helps a shop owner record a sale, purchase, expense, customer receipt, or supplier payment by speaking or typing a short command. It turns the command into a draft, shows what it understood, and saves only after the owner reviews and confirms it. The Business Assistant answers a limited set of questions using saved records.

This is a working prototype for the **Livelihoods and Small Business** theme. It demonstrates one core flow: capture a business event, review the interpreted details, confirm it, and retrieve information from the saved record. It is not a full accounting system, and the supported language patterns are intentionally limited.

## Run the app

Install Docker Desktop with Docker Compose, then run this command from the repository root:

```sh
docker compose up --build
```

Open **http://localhost:8080**. The app registers a business on the first screen. Use a fictional test business and fictional records. The health check is at **http://localhost:8080/api/health**.

No API key or `.env` file is needed to start the app. `.env.example` lists optional local settings. To use a different host port, set `HOST_PORT` (for example, `HOST_PORT=3000`) before running Compose.

Stop the app with `docker compose down`. This keeps the database volume. **Do not use `docker compose down -v` unless you intend to erase the local database.**

## Try the core flow

1. Register a test business and open the voice entry screen.
2. Speak or type a supported command, then check the transcript and draft fields.
3. Fill any missing information, such as the customer or supplier, amount paid, or payment classification.
4. Save the draft changes, review the updated summary, then confirm to create the record.
5. Open transaction history or ask the Business Assistant a supported question about the saved record.

For example, `purchase of Rs 150 for milk` is classified as a purchase with a total of ₹150 and the description `milk`. It does not identify a supplier or a quantity, so the owner must select a supplier and confirm the payment status in the review screen. It does not create an inventory movement.

## What is included

- Voice and typed entry for supported business-event patterns.
- Review and explicit confirmation before a record is saved.
- Sales, purchases, expenses, receipts, and supplier payments with separate balance calculations.
- Customer and supplier records; product-linked quantities and stock movements when the command and reviewed fields include them.
- Transaction history, payment allocations, and a rule-based Business Assistant that cites saved records.
- Hindi, Gujarati, and English parser patterns. Browser speech recognition availability and accuracy depend on the device and browser; review every transcript and amount.

The browser may use its own network speech service. ORBIT receives transcript text from the browser and uses bounded parsing rules; it does not call an LLM or a paid AI API. Without supported browser speech recognition, use the text input. ORBIT does not verify bank activity or calculate accounting profit.

## Guides

- [Complete user manual](docs/ORBIT_COMPLETE_USER_MANUAL.md) — setup, navigation, and everyday use.
- [Voice command catalogue](docs/ORBIT_VOICE_COMMAND_CATALOGUE.md) — supported patterns, examples, and limits.
- [Financial workflows](docs/ORBIT_FINANCIAL_WORKFLOWS.md) — what each record means and how balances work.
- [Business Assistant guide](docs/ORBIT_BUSINESS_ASSISTANT_GUIDE.md) — supported questions, answers, and calculation limits.

## Stack and services

- React, TypeScript, and Vite frontend, served by Nginx.
- FastAPI and SQLAlchemy backend.
- PostgreSQL 16 database, started by Docker Compose with a persistent local volume.
- Browser-provided speech recognition for microphone input; there is no separate speech API key in the app.

For development checks, the frontend tests run with `npm test` from `frontend/`; backend tests run with `pytest` from `backend/`. The Docker Compose command above is the standard startup path.
