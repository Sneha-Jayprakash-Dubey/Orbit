import { describe, expect, it } from "vitest";
import { buildDraftSummary } from "./voiceCopy";
import type { Draft, Entity, Product } from "../types";

const draft: Draft = {
  id: "draft-demo",
  intent: "SALE",
  status: "READY",
  version: 1,
  payload_hash: "hash",
  missing_fields: [],
  fields: {
    customer_id: "customer-1",
    amount_paise: 120_000,
    total_paise: 120_000,
    payment_received_paise: 70_000,
    sale_payment_confirmed: true,
    business_date: "2026-11-29",
    items: [{ product_id: "product-1", quantity_milli: 2_000, unit_price_paise: 60_000, line_total_paise: 120_000 }],
  },
};
const customers: Entity[] = [{ id: "customer-1", name: "Asha Stores" }];
const products: Product[] = [{ id: "product-1", name: "Kaju katli", unit_label: "kg", stock_milli: 0, has_stock_data: false }];

describe("pending sale read-back", () => {
  it.each(["gu", "hi"])("includes every amount and sale detail for %s", (language) => {
    const summary = buildDraftSummary(language, draft, customers, [], products);
    expect(summary).toContain("Asha Stores");
    expect(summary).toContain("Kaju katli");
    expect(summary).toContain("2");
    expect(summary).toContain("kg");
    expect(summary).toContain("1,200");
    expect(summary).toContain("700");
    expect(summary).toContain("500");
    expect(summary).toContain("2026-11-29");
  });
});

describe("pending receipt read-back", () => {
  it.each(["gu", "hi", "en"])("uses the selected language and actual structured fields (%s)", (language) => {
    const receipt: Draft = {
      ...draft,
      intent: "CUSTOMER_RECEIPT",
      status: "INCOMPLETE",
      missing_fields: ["unallocated_classification"],
      fields: {
        customer_id: "customer-1",
        amount_paise: 102000,
        business_date: "2026-11-29",
        source_transcript: "received 1020 from Asha store today",
      },
    };
    const summary = buildDraftSummary(language, receipt, customers, [], products);
    expect(summary).toContain("Asha Stores");
    expect(summary).toContain("1,020");
    expect(summary).toContain("2026-11-29");
    expect(summary).not.toContain("1,000");
    expect(summary).not.toContain("unallocated_classification");
    if (language === "hi") expect(summary).toContain("रुपये");
    if (language === "gu") expect(summary).toContain("રૂપિયા");
    if (language === "en") expect(summary).toContain("Received");
  });

  it("uses the unresolved spoken party and exact amount from the structured draft", () => {
    const unresolved: Draft = {
      ...draft,
      intent: "CUSTOMER_RECEIPT",
      status: "INCOMPLETE",
      missing_fields: ["customer_id", "unallocated_classification"],
      fields: {
        counterparty_candidate: {
          name: "Asha Store",
          entity_type: "CUSTOMER",
          matches: [],
        },
        amount_paise: 125_000,
        business_date: "2026-11-29",
      },
    };
    const summary = buildDraftSummary("hi", unresolved, [], [], []);
    expect(summary).toContain("Asha Store");
    expect(summary).toContain("1,250");
    expect(summary).toContain("2026-11-29");
    expect(summary).not.toContain("1,050");
    const corrected: Draft = {
      ...unresolved,
      fields: { ...unresolved.fields, customer_id: "customer-1" },
    };
    expect(buildDraftSummary("hi", corrected, customers, [], [])).toContain("Asha Stores");
    expect(buildDraftSummary("hi", corrected, customers, [], [])).not.toContain("Asha Store से");
  });
});
