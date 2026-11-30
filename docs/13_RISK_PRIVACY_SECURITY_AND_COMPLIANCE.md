# 13 — Risk, Privacy, Security, and Compliance

This is an engineering/product risk register, not legal advice or a compliance certification. Legal obligations depend on deployment, data types, geography, users, and current law; obtain qualified review before launch.

| Risk | Current control/evidence | Gap and action | Priority |
|---|---|---|---|
| Incorrect intent, amount, date, or party posts money | Draft review, field validation, explicit confirmation, deterministic parser tests, idempotent services. | Measure critical-field error end to end; fail closed on ambiguity; PG integration. | Critical |
| Duplicate on retry/double submit | Idempotency and tests. | Verify under PostgreSQL concurrency; define user-event duplicate detection separately. | Critical |
| Cross-business disclosure or unauthorized write | Membership context and server-side role checks; tests. | PG E2E tenant isolation; review every new route/query. | Critical |
| PostgreSQL not actually available or migrations drift | Compose config and opt-in integration test exist. | Live PG test skipped in dated report; add required CI and versioned migrations/backup restore. | Critical |
| Lost/corrupt financial data | PostgreSQL persistent volume configured. | No verified backup/restore, RPO/RTO, monitoring, disaster recovery evidence. | Critical before production |
| Password/session compromise | Salted PBKDF2, hashed tokens, HttpOnly/SameSite, CSRF, rate limit documented/tests. | PG path, recovery, proxy/HTTPS, secret lifecycle, threat review remain. | High |
| Audio/transcript exposure | Browser recognition; backend receives transcript, no Whisper/raw-audio pipeline. | Provider may process audio. Explain before mic use; verify browser/provider behavior; define transcript retention/access/export/deletion. | High |
| Misleading language promise | UI locale choices and parser tests are bounded; English live mic only. | Label language capability accurately; add per-language UX/ASR evaluation. | High |
| Device/connectivity loss | Web interface; no offline guarantee. | Test failures/retries and unsaved draft status; do not claim offline. | High |
| Data lock-in / migration loss | SQLite importer backup and non-empty-target protections. | This is not business app export; implement customer export and verify restore before broad rollout. | High |
| Audit controls overclaimed | PostgreSQL triggers reject ordinary update/delete for listed tables. | DB admin can alter/bypass; not tamper-proof. Use appropriate backups/controls and precise wording. | Medium/high |
| Regulatory or tax misrepresentation | No certification found. | Identify applicable obligations and qualified review; avoid “compliant” claims absent evidence. | High before commercial launch |
| Analytics answer wrong or leaks records | No conversational query feature found. | Keep deferred until scoped SQL, explanation, access, and adversarial evaluation. | High if introduced |
| Integration creates duplicate authority | No verified external integration. | Define system of record, mapping, replay, rollback, and reconciliation per connector. | High if introduced |

## Data handling principles

- Collect minimum account/business data; avoid putting secrets or unnecessary personal data in logs.
- Keep tenant scoping and least privilege on the server; staff restrictions cannot rely on hidden frontend controls.
- Explain browser audio processing and whether the application stores audio or transcript. Current app has no bundled audio model; do not infer third-party retention from code alone.
- Define purpose, retention, correction, export, deletion, backup retention, and incident response before production use.
- Do not put live customer financial information into screenshots, demo fixtures, or public issue reports.
- Test restore from backup and migration on a separate copy; preserve original storage until verified and explicitly retired.

## Security wording for demos

Accurately state implemented local controls and test scope. Do not claim “bank-grade,” end-to-end encryption, tamper-proof, certified, fully compliant, production hardened, or secure in all deployment configurations. Current repository tests do not replace a production security review.
