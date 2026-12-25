import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link, useLocation } from "react-router-dom";

import { errorKey } from "../api/errors";
import { useAuth } from "../auth/AuthContext";
import Button from "../components/Button";
import FormField from "../components/FormField";
import Notice from "../components/Notice";
import PageHeader from "../components/PageHeader";
import WelcomeLayout from "../layout/WelcomeLayout";

interface FieldErrors {
  email?: string;
  password?: string;
}

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export default function LoginPage() {
  const { t } = useTranslation();
  const { login, sessionEnded } = useAuth();
  const location = useLocation();
  const justRegistered =
    (location.state as { registered?: boolean } | null)?.registered === true;

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [serverError, setServerError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const validate = (): FieldErrors => {
    const errors: FieldErrors = {};
    if (!email.trim()) errors.email = t("validation.required");
    else if (!EMAIL_PATTERN.test(email.trim()))
      errors.email = t("validation.invalidEmail");
    if (!password) errors.password = t("validation.required");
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
      await login({ email: email.trim(), password });
    } catch (error) {
      setServerError(errorKey(error));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <WelcomeLayout>
      <PageHeader title={t("login.title")} />

      {justRegistered ? (
        <div className="mb-6">
          <Notice tone="info">{t("login.accountCreated")}</Notice>
        </div>
      ) : null}

      {sessionEnded && !serverError ? (
        <div className="mb-6">
          <Notice tone="info">{t("errors.NOT_AUTHENTICATED")}</Notice>
        </div>
      ) : null}

      {serverError ? (
        <div className="mb-6">
          <Notice tone="error">{t(serverError)}</Notice>
        </div>
      ) : null}

      <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-5">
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
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          error={fieldErrors.password}
        />
        <Button type="submit" disabled={submitting}>
          {submitting ? t("login.submitting") : t("login.submit")}
        </Button>
      </form>

      <p className="mt-6 text-slate-700">
        {t("login.noAccount")}{" "}
        <Link
          to="/register"
          className="inline-flex min-h-11 items-center font-medium text-brand-700 underline underline-offset-4"
        >
          {t("login.registerLink")}
        </Link>
      </p>
    </WelcomeLayout>
  );
}
