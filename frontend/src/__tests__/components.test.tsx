import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Badge } from "@/components/ui/Badge";
import { DataTable } from "@/components/ui/DataTable";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorAlert } from "@/components/ui/ErrorAlert";
import { LoadingState } from "@/components/ui/LoadingState";
import { StatCard } from "@/components/ui/StatCard";

describe("Reusable UI components", () => {
  it("renders Badge, StatCard, LoadingState, and EmptyState", () => {
    render(
      <div>
        <Badge variant="danger">High Risk</Badge>
        <StatCard title="Records Analyzed" value={42} subtitle="Test cohort" />
        <LoadingState message="Fetching..." />
        <EmptyState title="No items" description="Upload a file." />
      </div>
    );

    expect(screen.getByText("High Risk")).toBeInTheDocument();
    expect(screen.getByText("Records Analyzed")).toBeInTheDocument();
    expect(screen.getByText("42")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Fetching...");
    expect(screen.getByText("No items")).toBeInTheDocument();
  });

  it("renders ErrorAlert with retry handler", () => {
    const onRetry = vi.fn();
    render(
      <ErrorAlert
        title="Load failed"
        message="Backend unreachable"
        errorCode="NETWORK_ERROR"
        onRetry={onRetry}
      />
    );

    expect(screen.getByRole("alert")).toHaveTextContent("Backend unreachable");
    expect(screen.getByText("[NETWORK_ERROR]")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("renders DataTable rows and empty state", () => {
    const cols = [
      { key: "id", header: "ID", render: (r: { id: string }) => r.id },
    ];
    const { rerender } = render(
      <DataTable columns={cols} data={[{ id: "stu-1" }]} rowKey={(r) => r.id} />
    );
    expect(screen.getByText("stu-1")).toBeInTheDocument();

    rerender(
      <DataTable
        columns={cols}
        data={[]}
        rowKey={(r) => r.id}
        emptyTitle="Empty table"
        emptyDescription="Nothing here"
      />
    );
    expect(screen.getByText("Empty table")).toBeInTheDocument();
  });
});
