import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import AuthSetup from "./AuthSetup";

const { api, setActiveBusinessId } = vi.hoisted(() => ({
  api: {
    login: vi.fn(),
    me: vi.fn(),
    register: vi.fn(),
  },
  setActiveBusinessId: vi.fn(),
}));

vi.mock("../services/apiClient", () => ({ api, setActiveBusinessId }));

describe("AuthSetup business selection", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("requires a choice when an account belongs to multiple businesses", async () => {
    const user = userEvent.setup();
    const onAuthenticated = vi.fn();
    api.login.mockResolvedValue({
      user: { id: "user-1", email: "owner@example.test" },
      memberships: [
        { business_id: "business-1", business_name: "First Shop", role: "OWNER" },
        { business_id: "business-2", business_name: "Second Shop", role: "STAFF" },
      ],
    });
    api.me.mockResolvedValue({ business: { id: "business-2", name: "Second Shop" } });

    render(<AuthSetup onAuthenticated={onAuthenticated} />);
    await user.click(screen.getByRole("button", { name: "Existing account" }));
    await user.type(screen.getByLabelText("Email"), "owner@example.test");
    await user.type(screen.getByLabelText("Password"), "password-123");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByLabelText("Business")).toBeInTheDocument();
    expect(onAuthenticated).not.toHaveBeenCalled();
    await user.selectOptions(screen.getByLabelText("Business"), "business-2");
    await user.click(screen.getByRole("button", { name: "Open business" }));

    await waitFor(() => expect(onAuthenticated).toHaveBeenCalledWith({
      id: "business-2",
      name: "Second Shop",
    }));
    expect(setActiveBusinessId).toHaveBeenCalledWith("business-2");
    expect(api.me).toHaveBeenCalledOnce();
  });

  it("stores the onboarding language as the initial speech preference", async () => {
    const user = userEvent.setup();
    const onAuthenticated = vi.fn();
    api.register.mockResolvedValue({ business: { id: "business-1", name: "Gujarati Shop" } });
    render(<AuthSetup onAuthenticated={onAuthenticated} />);
    await user.type(screen.getByLabelText("Email"), "owner@example.test");
    await user.type(screen.getByLabelText("Password"), "password-123");
    await user.type(screen.getByLabelText("Business name"), "Gujarati Shop");
    await user.type(screen.getByLabelText("Business type"), "Retail");
    await user.selectOptions(screen.getByLabelText("Interface language"), "gu");
    await user.click(screen.getByRole("button", { name: "Create local business" }));
    await waitFor(() => expect(api.register).toHaveBeenCalledWith(expect.objectContaining({
      interface_language: "gu",
      preferences: { recognition_language: "gu", speech_language: "gu" },
    })));
    expect(onAuthenticated).toHaveBeenCalledOnce();
  });
});
