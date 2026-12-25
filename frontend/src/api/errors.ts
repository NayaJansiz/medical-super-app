import { ApiError } from "./types";

const BY_CODE: Record<string, string> = {
  NETWORK: "errors.NETWORK",
  INVALID_CREDENTIALS: "errors.INVALID_CREDENTIALS",
  EMAIL_TAKEN: "errors.EMAIL_IN_USE",
  INVITE_REQUIRED: "errors.INVITE_REQUIRED",
  REGISTRATION_CLOSED: "register.closed",
};

const BY_STATUS: Record<number, string> = {
  401: "errors.NOT_AUTHENTICATED",
  403: "errors.FORBIDDEN",
  404: "errors.NOT_FOUND",
  409: "errors.CONFLICT",
  429: "errors.RATE_LIMITED",
};

/**
 * The translation key for an error. A screen can pass its own wording by error
 * code or status, for example `{ CONSENT_EXISTS: "...", 404: "..." }`.
 */
export function errorKey(
  error: unknown,
  overrides: Record<string, string> = {},
): string {
  if (!(error instanceof ApiError)) return "errors.GENERIC";
  return (
    overrides[error.code] ??
    BY_CODE[error.code] ??
    overrides[String(error.status)] ??
    BY_STATUS[error.status] ??
    "errors.GENERIC"
  );
}
