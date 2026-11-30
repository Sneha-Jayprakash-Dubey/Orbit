# ORBIT YouTube Demo Playbook (3 minutes max)

## Honesty rule

Use a disposable fictional business. Do not show personal data, production records, secrets or a fake microphone interaction. The Business Assistant mic has a mocked UI test, but no real-microphone Business Assistant query has been verified. The latest acceptance summary says no physical microphone workflow was verified in that run; an older dated note in the same report refers to an English Chrome check, so do not rely on that historical note as evidence for this current build. Repeat on the actual recording device before describing this run as live voice. Otherwise say plainly that the video uses typed input.

## Prepare before recording

1. Start ORBIT by the README Docker steps and check `docker compose ps` and `/api/health`.
2. Register a new fictional demo business. Add customer **Asha Stores** in Entities if needed.
3. Ensure recognition permission is granted only if doing the actual microphone take. Select `en` in Settings / composer, and inspect the recognized transcript before proceeding.
4. Choose a simple, known phrase and a date you can see. Confirm the resulting record in History and inspect the balance. Do not assume a clean demo account contains your pre-created rows.
5. In the Assistant, ask the exact supported question `How much does Asha Stores owe me?` only when a saved active sale for Asha exists. Note the displayed amount, range and supporting row.

## Timed sequence and narration

| Time | What to do / say | Expected visible result |
|---|---|---|
| 0:00–0:20 | Show Home. Say: “Small shops handle sales and payments while serving customers. ORBIT is a voice-first business record book: describe what happened, review it, then save it.” | Home hero, supported activity types and entry composer. |
| 0:20–0:55 | If the actual microphone works, click the composer mic and genuinely speak: **“Sold 2 kg of kaju katli for 1200 rupees today.”** If not, type exactly that and explicitly call this a typed demonstration. | A transcript/draft review appears. Proposed product and quantity can need review; an unknown product may be proposed. Do not proceed if classification/amount/quantity is wrong. |
| 0:55–1:25 | Point to source transcript, SALE classification, ₹1,200 total, item and date. Say: “ORBIT shows what it understood before saving. I can correct it or cancel the draft.” Confirm only if every detail is correct and required stock/product checks pass. | Confirmed/success notice only after backend commit. If it fails or asks for unresolved details, stop and show the actual limitation; do not pretend it saved. |
| 1:25–1:50 | Open **History** and locate the newly confirmed sale. | Persisted SALE row with date/type/amount. A draft alone is not proof of save. |
| 1:50–2:25 | Open **Business Assistant**. Ask **“How much did I sell this month?”** | Current-month sales total and supporting saved SALE record, with date range/method. The prior sale should appear only if its date is this month. |
| 2:25–2:50 | Say: “The Assistant reads saved records for this business. Sales and customer collections stay separate; it shows the records behind supported totals.” | Point to the row, methodology/date and amount. Do not call it profit. |
| 2:50–3:00 | Close: “ORBIT helps owners record everyday business activity and ask questions of those records. I am testing speech quality across devices and languages.” | ORBIT screen; no unsupported scale/traction claim. |

## Safer alternative when no test product/stock is ready

Use a typed, verified simple expense command (for example `For delivery, I spent Rs 250 today.`), review the ₹250 EXPENSE/date/description, confirm and show History. Then ask `How much did I spend today?`. This is a less visually rich but lower ambiguity demo. Say typed if typed. Do not claim profit or expense payable.

## Retake checklist

- [ ] Real microphone click and audio were actually recorded, or narration says typed.
- [ ] Transcript matches what was genuinely said.
- [ ] Review values match the intended command.
- [ ] Confirm was clicked and success response arrived.
- [ ] Same record is visible in History.
- [ ] Assistant answer date range and supporting row match saved data.
- [ ] Amount is named correctly (sale total, collection, expense total, receivable or payable).
- [ ] All names/data are fictional; no secrets, actual business records, or private account tabs are visible.
- [ ] Runtime under 3 minutes. Uploading is the founder's separate action; this playbook does not claim a video was uploaded.
