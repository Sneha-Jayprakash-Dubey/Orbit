import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import EntityManager from "./EntityManager";

const { api } = vi.hoisted(() => ({
  api: {
    customers: vi.fn(),
    suppliers: vi.fn(),
    products: vi.fn(),
    categories: vi.fn(),
    units: vi.fn(),
    stores: vi.fn(),
    createCustomer: vi.fn(),
  },
}));

vi.mock("../services/apiClient", () => ({ api }));

describe("EntityManager", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    api.customers.mockResolvedValue([]);
    api.suppliers.mockResolvedValue([]);
    api.products.mockResolvedValue([]);
    api.categories.mockResolvedValue([]);
    api.units.mockResolvedValue([]);
    api.stores.mockResolvedValue([]);
    api.createCustomer.mockResolvedValue({ id: "customer-1", name: "Harbor Store" });
  });

  it("notifies the business view after saving an entity", async () => {
    const user = userEvent.setup();
    const onChanged = vi.fn();
    render(<EntityManager onChanged={onChanged} />);

    await user.click(screen.getByRole("button", { name: "customers" }));
    await user.type(screen.getByLabelText("Name"), "Harbor Store");
    await user.click(screen.getByRole("button", { name: "Add customer" }));

    await waitFor(() => expect(api.createCustomer).toHaveBeenCalledWith("Harbor Store"));
    await waitFor(() => expect(onChanged).toHaveBeenCalledOnce());
    expect(screen.getByRole("status")).toHaveTextContent("Record saved.");
    expect(screen.getByRole("group", { name: "Entity type" })).toHaveClass("entity-tabs");
    expect(screen.getByRole("button", { name: "customers" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByLabelText("Search customers").parentElement).toHaveClass("entity-search");
    expect(screen.getByRole("list", { name: "customers records" })).toHaveClass("entity-list");
  });
});
