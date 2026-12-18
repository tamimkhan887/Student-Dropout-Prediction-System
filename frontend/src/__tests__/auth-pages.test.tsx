import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import LoginPage from "@/app/login/page";
import RegisterPage from "@/app/register/page";

const { signInEmailMock, signUpEmailMock, pushMock, refreshMock } = vi.hoisted(
  () => ({
    signInEmailMock: vi.fn(),
    signUpEmailMock: vi.fn(),
    pushMock: vi.fn(),
    refreshMock: vi.fn(),
  })
);

vi.mock("@/lib/auth-client", () => ({
  signIn: { email: signInEmailMock },
  signUp: { email: signUpEmailMock },
  signOut: vi.fn(),
  useSession: () => ({ data: null, isPending: false }),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: pushMock,
    refresh: refreshMock,
  }),
}));

describe("Better Auth Login and Register Pages", () => {
  beforeEach(() => {
    signInEmailMock.mockReset();
    signUpEmailMock.mockReset();
    pushMock.mockReset();
    refreshMock.mockReset();
  });

  it("submits email and password to Better Auth signIn.email and redirects", async () => {
    signInEmailMock.mockResolvedValueOnce({ data: { user: { id: "u-1" } }, error: null });

    render(<LoginPage />);

    fireEvent.change(screen.getByLabelText("Academic Email"), {
      target: { value: "staff@university.edu" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "StrongPass123!" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Sign In/i }));

    await waitFor(() => {
      expect(signInEmailMock).toHaveBeenCalledWith({
        email: "staff@university.edu",
        password: "StrongPass123!",
      });
      expect(pushMock).toHaveBeenCalledWith("/");
    });
  });

  it("validates password mismatch and submits registration to Better Auth signUp.email", async () => {
    signUpEmailMock.mockResolvedValueOnce({ data: { user: { id: "u-2" } }, error: null });

    render(<RegisterPage />);

    fireEvent.change(screen.getByLabelText("Full Name"), {
      target: { value: "Dr. Jane Smith" },
    });
    fireEvent.change(screen.getByLabelText("Academic Email"), {
      target: { value: "jane@university.edu" },
    });
    fireEvent.change(screen.getByLabelText("Password (min. 8 characters)"), {
      target: { value: "StrongPass123!" },
    });
    fireEvent.change(screen.getByLabelText("Confirm Password"), {
      target: { value: "DifferentPass!" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Create Account/i }));

    expect(await screen.findByText("Passwords do not match.")).toBeInTheDocument();
    expect(signUpEmailMock).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText("Confirm Password"), {
      target: { value: "StrongPass123!" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Create Account/i }));

    await waitFor(() => {
      expect(signUpEmailMock).toHaveBeenCalledWith({
        name: "Dr. Jane Smith",
        email: "jane@university.edu",
        password: "StrongPass123!",
      });
      expect(pushMock).toHaveBeenCalledWith("/");
    });
  });
});
