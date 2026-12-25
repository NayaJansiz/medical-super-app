import { expect, test } from "vitest";

import i18n from "../i18n";
import { errorKey } from "./errors";
import { shouldRetry } from "./query";
import { ApiError } from "./types";

test.each([
  [0, "NETWORK", "errors.NETWORK"],
  [401, "INVALID_CREDENTIALS", "errors.INVALID_CREDENTIALS"],
  [401, "NOT_AUTHENTICATED", "errors.NOT_AUTHENTICATED"],
  [403, "FORBIDDEN", "errors.FORBIDDEN"],
  [403, "REGISTRATION_CLOSED", "register.closed"],
  [403, "INVITE_REQUIRED", "errors.INVITE_REQUIRED"],
  [404, "NOT_FOUND", "errors.NOT_FOUND"],
  [409, "EMAIL_TAKEN", "errors.EMAIL_IN_USE"],
  [409, "ANYTHING_NEW", "errors.CONFLICT"],
  [429, "RATE_LIMITED", "errors.RATE_LIMITED"],
  [500, "INTERNAL_ERROR", "errors.GENERIC"],
])("%i %s is explained by %s", (status, code, key) => {
  expect(errorKey(new ApiError(status, code, ""))).toBe(key);
  expect(i18n.exists(key)).toBe(true);
});

test("a screen can use its own wording, by code or by status", () => {
  const own = { CONSENT_EXISTS: "by.code", 404: "by.status" };
  expect(errorKey(new ApiError(409, "CONSENT_EXISTS", ""), own)).toBe(
    "by.code",
  );
  expect(errorKey(new ApiError(404, "NOT_FOUND", ""), own)).toBe("by.status");
});

test("a crash in our own code is a generic error", () => {
  expect(errorKey(new TypeError("x"))).toBe("errors.GENERIC");
});

test("only network and waking-server failures are tried again", () => {
  expect(shouldRetry(0, new ApiError(0, "NETWORK", ""))).toBe(true);
  expect(shouldRetry(1, new ApiError(503, "SERVICE_UNAVAILABLE", ""))).toBe(
    true,
  );
  expect(shouldRetry(2, new ApiError(503, "SERVICE_UNAVAILABLE", ""))).toBe(
    false,
  );
  for (const status of [401, 403, 404, 409, 429, 500]) {
    expect(shouldRetry(0, new ApiError(status, "X", ""))).toBe(false);
  }
});
