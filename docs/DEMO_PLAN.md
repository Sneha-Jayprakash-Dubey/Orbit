# ORBIT three-minute demo plan

## Recording checklist

- Use an isolated disposable business with fictional contacts and amounts; never record a production business.
- Verify Compose health and `/api/health` first. Use the port shown by Compose (`8080` for the normal setup; this audit used `18080` because 8080 was already occupied).
- Use a desktop browser. Before a live speech claim, check microphone permission, recognition locale and a complete real microphone-to-saved-history flow on the recording device. If that cannot be completed, use typed entry and label the voice path “not live-tested.”
- Prepare one fictional customer and supplier, a sale or purchase with a known paid/unpaid answer, and a balance that can be checked. Use the plain-language labels and answer the payment follow-up before confirming. Have the Business Assistant answer a question whose amount and supporting record can be checked.
- Hide personal browser data and use only fictional names. Do not show secrets, `.env`, cookies, database rows from existing businesses or private tabs.
- Capture the submitted record in History, the derived balance and the Assistant's date/method/supporting record. Keep the published recording under three minutes.

## Script (2:45 target)

**0:00–0:20 — Opening**  
“This is ORBIT: run your business by speaking, understand it by asking. It is a prototype for owner-operated small businesses. Every transaction is reviewed before it is saved.”

**0:20–1:05 — Entry**  
On a dedicated demo account, select Indian English and speak a real command such as “Sold ₹5,000 to Asha Stores today” if microphone recognition is available on this device. Show the original transcript, ordinary-language transaction type, party, amount and any quantity. Answer whether the customer paid all, some or none before confirming. If actual recognition is unavailable, type the command and say: “This run demonstrates the reviewed entry workflow; microphone capture was not verified.”

**1:05–1:35 — Review and save**  
Review the date and customer, correct a field if needed, and explicitly confirm. Wait for the API success response. Open History and show the saved sale. Do not describe a draft as saved before confirmation succeeds.

**1:35–2:00 — Balance**  
Show a previously recorded fictional partial receipt and the resulting customer receivable. State that the dashboard derives the balance from the sale less active allocated receipts; advances and unallocated receipts are separate.

**2:00–2:35 — Business Assistant**  
Ask “How much does Asha Stores owe me?” Show the answer, all-time date range, calculation method and supporting sale. Point to the row and show that the number matches the dashboard. The assistant supports defined questions, not arbitrary natural language.

**2:35–2:55 — Honest limits**  
“Speech quality depends on the browser and language provider. This interface is mostly English. ORBIT does not yet track unpaid expense obligations or calculate profit.”

**2:55–3:00 — Close**  
“Our next step is testing the daily workflow with small businesses on their own devices and languages.”

## Before claiming live voice or language support

Record locale, device/browser, permission state, exact spoken phrase, original transcript, interpreted fields, spoken read-back availability, explicit confirmation, persisted history row and balance. Repeat independently for `en-IN`, `hi-IN` and `gu-IN`. Typed text, mocked APIs and parser fixtures are not live voice evidence. If any step fails or cannot be observed, report that locale as NOT VERIFIED.
