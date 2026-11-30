# ORBIT

**Run your business by speaking. Understand your business by asking.**

ORBIT is a hackathon prototype for owner-operated shops and small businesses in India. It provides a reviewed voice or typed workflow for everyday records and a read-only assistant for questions grounded in saved records. It is a prototype, not a commercial accounting system.

## What works

- Register and sign in to a business account; manage customers, suppliers, products and settings.
- Describe what happened in ordinary language: money came in, money went out, goods were sold, goods were bought, or the shop had an expense. Gujarati, Hindi and Indian English examples are available in the voice entry screen. A user reviews and confirms before records are saved.
- Ask the needed follow-up before saving a sale or purchase: whether money was paid and how much. Customer receipts separately ask whether the money is for an existing sale, a future order or not linked yet; supplier payments use purchase-specific wording.
- Record exact integer-paise amounts, partial allocations, advances and unallocated payments.
- Correct or reverse saved transactions with versioned proposals and append-only audit records. Corrected payments carry forward active allocations, adjusting the carried amount if the new payment is smaller.
- View a unified ledger, dashboard totals, customer receivables and supplier payables.
- Ask bounded read-only Business Assistant questions about period totals and customer/supplier outstanding balances. Answers include supporting records and methodology. Unknown or unsupported questions request clarification.
- Configure display, recognition and read-back language preferences separately. The bounded parser has automated fixtures for selected Gujarati, Hindi and Indian English phrases, including amounts, parties and quantities. These fixtures do not prove real microphone accuracy or general language coverage. Recognition locales include `en-IN`, `hi-IN` and `gu-IN`.

## Prototype limits

- Browser speech recognition and speech synthesis depend on the browser, device, permissions, network and installed language voices. Automated tests mock browser APIs. No physical microphone workflow has been verified for this submission run; do not present parser fixtures as live speech evidence.
- The new plain-language examples and follow-up screens are localized, but the complete application interface, transaction history and all errors are not translated throughout. Only exact parser patterns covered by tests should be claimed as supported.
- The application screens are mostly English. Some assistant labels and voice prompts are localized, but the full interface is not translated.
- Voice interpretation is a bounded parser, not an unrestricted speech or LLM system. Verify supported commands in `docs/IMPLEMENTATION_STATUS.md` and confirm every draft before saving.
- The Business Assistant uses deterministic phrase routing and authenticated database queries. It supports defined totals and open balances; it does not understand arbitrary questions. It refuses to calculate unpaid expenses because the current expense model has no paid/unpaid status or payee link.
- The prototype reports sales, purchases, expenses, receivables and supplier payables. It does not calculate profit, verify bank payments, reconcile statements, or provide a separate Reports screen.
- No customer research, product-market validation, pricing, traction or partnership claims are available.
- Local development defaults are not production security settings. Review the security and voice limitations before deployment.

## Start with Docker Compose

Prerequisites: Docker Desktop with its Linux engine and Docker Compose v2.

From the repository root:

```powershell
docker compose up --build
```

Open [http://localhost:8080](http://localhost:8080). No `.env` file or paid API key is required for local startup. PostgreSQL data persists in the named `orbit_postgres_data` volume. The frontend is bound to loopback; backend and PostgreSQL ports are internal to the Compose network. The default local database mode trusts connections only inside that private network.

Check status and API health:

```powershell
docker compose ps
Invoke-WebRequest http://localhost:8080 -UseBasicParsing
Invoke-RestMethod http://localhost:8080/api/health
```

To stop the containers without deleting saved records:

```powershell
docker compose down
```

Do not use `docker compose down -v` unless deleting the database volume is intentional. For deployment, configure a strong `PGPASSWORD`, `POSTGRES_HOST_AUTH_METHOD=scram-sha-256`, secure cookies, HTTPS and a managed secret store. Never commit `.env`.

## Environment configuration

`.env.example` documents Compose database settings, local auth mode, `HOST_PORT`, `ORBIT_ENV` and cookie security. The app has no third-party model/API-key dependency. Optional LAN preview is documented in `docker-compose.lan.yml`; it is not recommended for sensitive data and does not provide a secure microphone origin.

## Stack and architecture

- **Frontend:** React 19, TypeScript, Vite, Nginx.
- **Backend:** FastAPI, Pydantic, SQLAlchemy and Alembic.
- **Database:** PostgreSQL for runtime; SQLite only for isolated tests.
- **Data flow:** frontend calls authenticated REST endpoints; backend validates business scope, calculates balances and commits actions; audit and ledger events preserve change history.
- **Authentication:** password hashing, HttpOnly sessions, CSRF-protected writes and role checks. This has automated coverage, but is not an independent production security review.

## Verify

```powershell
cd backend
python -m pytest tests -q -p no:cacheprovider --basetemp .pytest-tmp-local
cd ../frontend
npm test
npm run build
```

Use a new empty `--basetemp` path for each pytest run. Do not point tests at a live database. PostgreSQL integration tests are opt-in and need a disposable database URL.

## Demo

Use a dedicated test business and fictional records. Show the full review-before-save flow, then verify the record in History and the corresponding balance. The assistant can answer supported saved-data questions such as “How much does Asha Stores owe me?” If a real microphone and matching speech service are unavailable, demonstrate typed entry and say clearly that live voice capture was not tested.

See [the acceptance report](docs/SUBMISSION_ACCEPTANCE_REPORT.md), [implementation status](docs/IMPLEMENTATION_STATUS.md), [three-minute demo plan](docs/DEMO_PLAN.md), [pitch deck content](docs/PITCH_DECK_CONTENT.md), and the [PDF pitch deck](docs/ORBIT_Pitch_Deck.pdf).

## Founder and user guides

- [Complete user manual](docs/ORBIT_COMPLETE_USER_MANUAL.md)
- [Voice and typed command catalogue](docs/ORBIT_VOICE_COMMAND_CATALOGUE.md)
- [Financial workflows and balances](docs/ORBIT_FINANCIAL_WORKFLOWS.md)
- [Application walkthrough](docs/ORBIT_APP_WALKTHROUGH.md)
- [Business Assistant guide](docs/ORBIT_BUSINESS_ASSISTANT_GUIDE.md)
- [YouTube demo playbook](docs/ORBIT_YOUTUBE_DEMO_PLAYBOOK.md)
- [Founder cheat sheet](docs/ORBIT_FOUNDER_CHEAT_SHEET.md)
