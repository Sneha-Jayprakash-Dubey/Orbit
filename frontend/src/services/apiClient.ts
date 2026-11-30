import type {
  ApiError,
  Business,
  Draft,
  DraftFields,
  Entity,
  Interpretation,
  Payment,
  Product,
  ProposedAction,
  Summary,
  Transaction,
  Category,
  Unit,
  Store,
  LedgerRecord,
} from "../types";

const BUSINESS_STORAGE_KEY = "orbit.businessId";
let activeBusinessId = typeof window === "undefined"
  ? null
  : window.sessionStorage.getItem(BUSINESS_STORAGE_KEY);

export function setActiveBusinessId(businessId: string | null) {
  activeBusinessId = businessId;
  if (typeof window === "undefined") return;
  if (businessId) window.sessionStorage.setItem(BUSINESS_STORAGE_KEY, businessId);
  else window.sessionStorage.removeItem(BUSINESS_STORAGE_KEY);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  headers.set("Content-Type", "application/json");
  const csrfToken = typeof document === "undefined"
    ? null
    : document.cookie.split(";").map((part) => part.trim())
      .find((part) => part.startsWith("orbit_csrf="))?.slice("orbit_csrf=".length);
  if (csrfToken && init?.method && !["GET", "HEAD", "OPTIONS"].includes(init.method.toUpperCase())) {
    headers.set("X-CSRF-Token", decodeURIComponent(csrfToken));
  }
  if (activeBusinessId) headers.set("X-ORBIT-Business", activeBusinessId);
  const response = await fetch(path, {
    ...init,
    headers,
  });
  const body = (await response.json()) as T & ApiError;
  if (!response.ok) {
    throw new Error(body.error?.message ?? `Request failed (${response.status})`);
  }
  return body;
}

export const api = {
  health: () => request<{ status: string }>("/api/health"),
  me: () => request<{
    user: { id: string; email: string };
    business: Business;
    membership: { role: string; permissions: string[] };
  }>("/api/auth/me"),
  register: async (payload: {
    email: string;
    password: string;
    business_name: string;
    business_type: string;
    interface_language: string;
    spoken_languages: string[];
    preferences: Record<string, unknown>;
  }) => {
    const result = await request<{ user: { id: string; email: string }; business: Business }>(
      "/api/auth/register",
      { method: "POST", body: JSON.stringify(payload) },
    );
    setActiveBusinessId(result.business.id);
    return result;
  },
  login: async (email: string, password: string) => {
    setActiveBusinessId(null);
    return request<{
      user: { id: string; email: string };
      memberships: Array<{ business_id: string; business_name: string; role: string }>;
    }>(
      "/api/auth/login",
      { method: "POST", body: JSON.stringify({ email, password }) },
    );
  },
  logout: async () => {
    try {
      return await request<{ status: string }>("/api/auth/logout", { method: "POST" });
    } finally {
      setActiveBusinessId(null);
    }
  },
  updateBusiness: (payload: Partial<Business>) =>
    request<Business>("/api/business", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  summary: () => request<Summary>("/api/dashboard/summary"),
  customers: async () => (await request<{ items: Entity[] }>("/api/customers")).items,
  suppliers: async () => (await request<{ items: Entity[] }>("/api/suppliers")).items,
  products: async () => (await request<{ items: Product[] }>("/api/products")).items,
  transactions: async () => (await request<{ items: Transaction[] }>("/api/transactions")).items,
  ledger: (filters: Record<string, string | number | undefined>) => {
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([key, value]) => {
      if (value !== undefined && value !== "") params.set(key, String(value));
    });
    return request<{ items: LedgerRecord[]; total: number; next_offset: number | null; overdue_available: boolean; status_note: string }>(`/api/ledger?${params.toString()}`);
  },
  askBusiness: (question: string) => request<Record<string, unknown>>("/api/business-assistant/query", {
    method: "POST", body: JSON.stringify({ question }),
  }),
  payments: async () => (await request<{ items: Payment[] }>("/api/payments")).items,
  activeDrafts: async () => (await request<{ items: Draft[] }>("/api/drafts")).items,
  audit: async () => (await request<{ items: Array<Record<string, unknown>> }>("/api/audit")).items,
  createCustomer: (name: string) =>
    request<Entity>("/api/customers", {
      method: "POST",
      body: JSON.stringify({ name }),
    }),
  editCustomer: (id: string, name: string) =>
    request<Entity>(`/api/customers/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ name }),
    }),
  createSupplier: (name: string) =>
    request<Entity>("/api/suppliers", {
      method: "POST",
      body: JSON.stringify({ name }),
    }),
  editSupplier: (id: string, name: string) =>
    request<Entity>(`/api/suppliers/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ name }),
    }),
  createProduct: (name: string, unitLabel: string, sku?: string, kind: "PRODUCT" | "SERVICE" = "PRODUCT") =>
    request<Product>("/api/products", {
      method: "POST",
      body: JSON.stringify({ name, unit_label: unitLabel, sku, kind }),
    }),
  editProduct: (id: string, fields: { name?: string; unit_label?: string; sku?: string }) =>
    request<Product>(`/api/products/${id}`, {
      method: "PATCH",
      body: JSON.stringify(fields),
    }),
  categories: async () =>
    (await request<{ items: Category[] }>("/api/categories")).items,
  createCategory: (name: string) =>
    request<Category>("/api/categories", {
      method: "POST",
      body: JSON.stringify({ name }),
    }),
  editCategory: (id: string, name: string) =>
    request<Category>(`/api/categories/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ name }),
    }),
  units: async () =>
    (await request<{ items: Unit[] }>("/api/units")).items,
  createUnit: (name: string, symbol: string) =>
    request<Unit>("/api/units", {
      method: "POST",
      body: JSON.stringify({ name, symbol }),
    }),
  editUnit: (id: string, fields: { name?: string; symbol?: string }) =>
    request<Unit>(`/api/units/${id}`, {
      method: "PATCH",
      body: JSON.stringify(fields),
    }),
  stores: async () =>
    (await request<{ items: Store[] }>("/api/stores")).items,
  createStore: (name: string, address?: string, active = true) =>
    request<Store>("/api/stores", {
      method: "POST",
      body: JSON.stringify({ name, address, active }),
    }),
  editStore: (id: string, fields: { name?: string; address?: string; active?: boolean }) =>
    request<Store>(`/api/stores/${id}`, {
      method: "PATCH",
      body: JSON.stringify(fields),
    }),
  interpret: (transcript: string, language: "en" | "hi" | "gu", locale: "en-IN" | "hi-IN" | "gu-IN") =>
    request<Interpretation>("/api/voice/interpret", {
      method: "POST",
      body: JSON.stringify({ transcript, language, locale }),
    }),
  createDraft: (intent: string, fields: DraftFields) =>
    request<Draft>("/api/drafts", {
      method: "POST",
      body: JSON.stringify({ intent, fields }),
    }),
  updateDraft: (draft: Draft, fields: DraftFields) =>
    request<Draft>(`/api/drafts/${draft.id}`, {
      method: "PATCH",
      body: JSON.stringify({ expected_version: draft.version, fields }),
    }),
  confirmDraft: (draft: Draft) =>
    request<{ record: Transaction | Payment; audit_event_id: string }>(
      `/api/drafts/${draft.id}/confirm`,
      {
        method: "POST",
        body: JSON.stringify({
          expected_version: draft.version,
          payload_hash: draft.payload_hash,
        }),
      },
    ),
  cancelDraft: (draft: Draft) =>
    request<{ status: string }>(`/api/drafts/${draft.id}/cancel`, {
      method: "POST",
      body: JSON.stringify({ expected_version: draft.version }),
    }),
  proposeAction: (payload: Record<string, unknown>) =>
    request<ProposedAction>("/api/actions/propose", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  confirmAction: (action: ProposedAction, phrase: string) =>
    request<ProposedAction>(`/api/actions/${action.id}/confirm`, {
      method: "POST",
      body: JSON.stringify({ payload_hash: action.payload_hash, confirmation_phrase: phrase }),
    }),
  approveAction: (action: ProposedAction, idempotencyKey: string) =>
    request<{ id: string; status: string; result_ids: string[]; audit_event_id: string }>(
      `/api/actions/${action.id}/approve`,
      {
        method: "POST",
        headers: { "Idempotency-Key": idempotencyKey },
        body: JSON.stringify({
          payload_hash: action.payload_hash,
          expected_versions: action.target_versions,
        }),
      },
    ),
  cancelAction: (action: ProposedAction) =>
    request<{ id: string; status: string }>(`/api/actions/${action.id}/cancel`, {
      method: "POST",
      body: JSON.stringify({ payload_hash: action.payload_hash }),
    }),
};
