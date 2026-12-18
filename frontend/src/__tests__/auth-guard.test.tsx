import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppShell } from "@/components/layout/AppShell";

const { replaceMock, pushMock, refreshMock, useSessionMock, usePathnameMock } =
  vi.hoisted(() => ({
    replaceMock: vi.fn(),
    pushMock: vi.fn(),
    refreshMock: vi.fn(),
    useSessionMock: vi.fn(),
    usePathnameMock: vi.fn(),
  }));

vi.mock("next/navigation", () => ({
  usePathname: usePathnameMock,
  useRouter: () => ({
    replace: replaceMock,
    push: pushMock,
    refresh: refreshMock,
  }),
}));

vi.mock("@/lib/auth-client", () => ({
  useSession: useSessionMock,
  signOut: vi.fn(),
  signIn: { email: vi.fn() },
  signUp: { email: vi.fn() },
}));

vi.mock("@/lib/api/health", () => ({
  fetchHealthStatus: vi.fn().mockResolvedValue({ status: "healthy", version: "0.1.0" }),
}));

describe("AppShell Authentication Guard", () => {
  beforeEach(() => {
    replaceMock.mockReset();
    pushMock.mockReset();
    refreshMock.mockReset();
    useSessionMock.mockReset();
    usePathnameMock.mockReset();
  });

  it("blocks protected routes (/upload) and redirects to /login when unauthenticated", async () => {
    usePathnameMock.mockReturnValue("/upload");
    useSessionMock.mockReturnValue({ data: null, isPending: false });

    render(
      <AppShell>
        <div>Protected Upload Form</div>
      </AppShell>
    );

    expect(screen.queryByText("Protected Upload Form")).not.toBeInTheDocument();
    expect(screen.queryByText("Prediction History")).not.toBeInTheDocument();
    await waitFor(() => {
      expect(replaceMock).toHaveBeenCalledWith("/login");
    });
  });

  it("renders /login without sidebar navigation when unauthenticated", () => {
    usePathnameMock.mockReturnValue("/login");
    useSessionMock.mockReturnValue({ data: null, isPending: false });

    render(
      <AppShell>
        <div>Staff Sign In Form</div>
      </AppShell>
    );

    expect(screen.getByText("Staff Sign In Form")).toBeInTheDocument();
    expect(screen.queryByText("Upload Dataset")).not.toBeInTheDocument();
    expect(replaceMock).not.toHaveBeenCalled();
  });

  it("renders protected routes and sidebar when authenticated", async () => {
    usePathnameMock.mockReturnValue("/history");
    useSessionMock.mockReturnValue({
      data: {
        user: {
          id: "u-1",
          name: "Dr. Advisor",
          email: "advisor@university.edu",
          role: "Academic Staff",
        },
      },
      isPending: false,
    });

    render(
      <AppShell>
        <div>Protected History Table</div>
      </AppShell>
    );

    expect(await screen.findByText("Protected History Table")).toBeInTheDocument();
    expect(screen.getByText("Upload Dataset")).toBeInTheDocument();
    expect(replaceMock).not.toHaveBeenCalled();
  });
});
