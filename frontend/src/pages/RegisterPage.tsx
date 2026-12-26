import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";

import * as api from "../api/client";
import { errorKey } from "../api/errors";
import { queryKeys } from "../api/query";
import { ApiError, type RegisterRole } from "../api/types";
import Button from "../components/Button";
import FormField, { SelectField } from "../components/FormField";
import Notice from "../components/Notice";
import PageHeader from "../components/PageHeader";
import WelcomeLayout from "../layout/WelcomeLayout";

interface FieldErrors {
  fullName?: string;
  email?: string;
  password?: string;
  inviteCode?: string;
}

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export default function RegisterPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const registration = useQuery({
    queryKey: queryKeys.registration,
    queryFn: api.registrationMode,
  });

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<RegisterRole>("patient");
  const [inviteCode, setInviteCode] = useState("");
  const [inviteNeeded, setInviteNeeded] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [serverError, setServerError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  // If the check fails, keep the plain form: the server enforces the rule.
  const mode = inviteNeeded ? "invite" : (registration.data ?? "open");

  const validate = (): FieldErrors => {
    const errors: FieldErrors = {};
    if (!fullName.trim()) errors.fullName = t("validation.required");
    if (!email.trim()) errors.email = t("validation.required");
    else if (!EMAIL_PATTERN.test(email.trim()))
      errors.email = t("validation.invalidEmail");
    if (!password) errors.password = t("validation.required");
    else if (password.length < 8)
      errors.password = t("validation.passwordTooShort");
    if (mode === "invite" && !inviteCode.trim())
      errors.inviteCode = t("validation.required");
    return errors;
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setServerError("");
    const errors = validate();
    setFieldErrors(errors);
    if (Object.keys(errors).length > 0) return;

    setSubmitting(true);
    try {
      await api.register({
        email: email.trim(),
        password,
        full_name: fullName.trim(),
        role,
        ...(mode === "invite" ? { invite_code: inviteCode.trim() } : {}),
      });
      navigate("/login", { replace: true, state: { registered: true } });
    } catch (error) {
      if (error instanceof ApiError && error.code === "INVITE_REQUIRED") {
        setInviteNeeded(true);
      }
      setServerError(errorKey(error));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <WelcomeLayout>
      <PageHeader title={t("register.title")} />

      {serverError ? (
        <div className="mb-6">
          <Notice tone="error">{t(serverError)}</Notice>
        </div>
      ) : null}

      {mode === "closed" ? (
        <Notice tone="info">{t("register.closed")}</Notice>
      ) : (
        <form
          onSubmit={handleSubmit}
          noValidate
          className="flex flex-col gap-5"
        >
          <FormField
            label={t("fields.fullName")}
            type="text"
            autoComplete="name"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            error={fieldErrors.fullName}
          />
          <FormField
            label={t("fields.email")}
            type="email"
            dir="ltr"
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            error={fieldErrors.email}
          />
          <FormField
            label={t("fields.password")}
            type="password"
            autoComplete="new-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            error={fieldErrors.password}
          />
          <SelectField
            label={t("fields.role")}
            value={role}
            onChange={(e) => setRole(e.target.value as RegisterRole)}
          >
            <option value="patient">{t("roles.patient")}</option>
            <option value="doctor">{t("roles.doctor")}</option>
            <option value="student">{t("roles.student")}</option>
          </SelectField>
          {mode === "invite" ? (
            <FormField
              label={t("fields.inviteCode")}
              type="text"
              autoComplete="off"
              value={inviteCode}
              onChange={(e) => setInviteCode(e.target.value)}
              error={fieldErrors.inviteCode}
            />
          ) : null}
          <Button type="submit" disabled={submitting}>
            {submitting ? t("register.submitting") : t("register.submit")}
          </Button>
        </form>
      )}

      <p className="mt-6 text-ink-muted">
        {t("register.haveAccount")}{" "}
        <Link
          to="/login"
          className="inline-flex min-h-11 items-center font-medium text-accent underline underline-offset-4"
        >
          {t("register.loginLink")}
        </Link>
      </p>
    </WelcomeLayout>
  );
}
