export type Intent =
  | "SALE"
  | "PURCHASE"
  | "EXPENSE"
  | "CUSTOMER_RECEIPT"
  | "SUPPLIER_PAYMENT";

export interface DraftFields {
  customer_id?: string;
  supplier_id?: string;
  amount_paise?: number;
  payment_received_paise?: number;
  sale_payment_confirmed?: boolean;
  payment_made_paise?: number;
  purchase_payment_confirmed?: boolean;
  total_paise?: number;
  stated_total_paise?: number;
  item_total_resolution?: "USE_ITEM_TOTAL" | "USE_STATED_TOTAL";
  invalid_amount?: boolean;
  business_date?: string;
  description?: string;
  items?: Array<{
    product_id: string;
    quantity_milli: number;
    unit_price_paise: number | null;
    line_total_paise: number;
  }>;
  unallocated_classification?: "ADVANCE" | "UNALLOCATED";
  method?: string;
  proposed_customer?: { name: string };
  proposed_supplier?: { name: string };
  counterparty_candidate?: { name: string; entity_type: "CUSTOMER" | "SUPPLIER"; matches: Entity[] };
  proposed_product?: {
    name: string;
    unit_label: string;
    quantity_milli?: number;
    line_total_paise?: number;
  };
  source_transcript?: string;
  source_language?: "en" | "hi" | "gu";
  recognition_locale?: "en-IN" | "hi-IN" | "gu-IN";
}

export interface Interpretation {
  intent: Intent | null;
  fields: DraftFields;
  parse_status: "PARSED" | "PARTIAL" | "UNSUPPORTED";
  field_resolution_status: "RESOLVED" | "MISSING" | "AMBIGUOUS";
  missing_fields: string[];
  ambiguities: Array<{
    field: string;
    reason?: string;
    code?: string;
    candidate?: string;
    options?: Array<{ id: string; name: string }>;
  }>;
  source_transcript?: string;
  source_language?: "en" | "hi" | "gu";
  recognition_locale?: "en-IN" | "hi-IN" | "gu-IN";
}

export interface Draft {
  id: string;
  intent: Intent;
  fields: DraftFields;
  status: "INCOMPLETE" | "READY" | "CONFIRMED" | "CANCELLED";
  version: number;
  payload_hash: string;
  missing_fields: string[];
}

export interface Summary {
  sales_total_paise: number;
  purchase_total_paise: number;
  expense_total_paise: number;
  customer_receivables_paise: number;
  supplier_payables_paise: number;
  customer_advances_paise: number;
  supplier_advances_paise: number;
  customer_unallocated_paise: number;
  supplier_unallocated_paise: number;
}

export interface Business {
  id: string;
  name: string;
  business_type: string;
  interface_language: string;
  spoken_languages: string[];
  preferences: Record<string, unknown>;
}

export interface Entity {
  id: string;
  name: string;
}

export interface Product extends Entity {
  unit_label: string;
  stock_milli: number;
  has_stock_data: boolean;
  kind?: "PRODUCT" | "SERVICE";
}

export interface Category extends Entity {}

export interface Unit {
  id: string;
  name: string;
  symbol: string;
}

export interface Store {
  id: string;
  name: string;
  address?: string;
  active: boolean;
}

export interface Transaction {
  id: string;
  type: string;
  customer_id: string | null;
  supplier_id: string | null;
  total_paise: number;
  outstanding_paise: number;
  business_date: string;
  reversed: boolean;
  description?: string | null;
  version: number;
  allocated_paise: number;
  items?: Array<{
    id: string;
    product_id: string;
    quantity_milli: number;
    unit_price_paise: number | null;
    line_total_paise: number;
  }>;
}

export interface Payment {
  id: string;
  type: string;
  customer_id: string | null;
  supplier_id: string | null;
  amount_paise: number;
  allocated_paise: number;
  unallocated_paise: number;
  unallocated_classification: string;
  business_date: string;
  reversed: boolean;
  version: number;
  allocations?: Array<{
    allocation_event_id: string;
    transaction_id: string;
    amount_paise: number;
    transaction_version?: number;
  }>;
}

export interface LedgerRecord {
  id: string;
  record_kind: "TRANSACTION" | "PAYMENT";
  type: string;
  customer_id: string | null;
  supplier_id: string | null;
  amount_paise: number;
  paid_paise: number;
  outstanding_paise: number;
  allocated_paise: number;
  business_date: string;
  payment_status: string;
  reversed: boolean;
  reference: string;
  description?: string | null;
  unallocated_classification?: string;
}

export interface ProposedAction {
  id: string;
  kind: string;
  status: "PROPOSED" | "DESTRUCTIVE_CONFIRMED" | "APPLIED" | "CANCELLED" | "STALE";
  payload: Record<string, unknown>;
  payload_hash: string;
  target_versions: Record<string, number>;
}

export interface ApiError {
  error?: {
    code?: string;
    message?: string;
    details?: Array<{ field: string; reason: string }>;
  };
}
