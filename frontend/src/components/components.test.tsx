import { act, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { ToastProvider, useToast } from "./Toasts";
import UnverifiedBadge from "./UnverifiedBadge";

afterEach(() => {
  vi.useRealTimers();
});

function Buttons() {
  const toast = useToast();
  return (
    <>
      <button onClick={() => toast("success", "profile.saved")}>ok</button>
      <button onClick={() => toast("error", "errors.NETWORK")}>bad</button>
    </>
  );
}

test("a success message leaves by itself, an error waits to be closed", () => {
  vi.useFakeTimers();
  render(
    <ToastProvider>
      <Buttons />
    </ToastProvider>,
  );
  act(() => screen.getByText("ok").click());
  act(() => screen.getByText("bad").click());
  expect(screen.getByText("Health profile saved.")).toBeVisible();

  act(() => vi.advanceTimersByTime(60_000));
  expect(screen.queryByText("Health profile saved.")).toBeNull();
  expect(screen.getByText(/Cannot reach the server/)).toBeVisible();

  act(() => screen.getByRole("button", { name: "Close" }).click());
  expect(screen.queryByText(/Cannot reach the server/)).toBeNull();
});

test("unverified content is marked in words", () => {
  render(<UnverifiedBadge />);
  expect(screen.getByText("Not reviewed by a clinician")).toBeVisible();
});
