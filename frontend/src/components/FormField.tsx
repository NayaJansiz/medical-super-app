import {
  useId,
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
} from "react";

export const controlClass =
  "min-h-11 w-full rounded-lg border bg-white px-3 py-2 text-base text-slate-950 disabled:opacity-60";

interface FieldProps {
  label: string;
  error?: string;
}

function Field({
  id,
  label,
  error,
  children,
}: FieldProps & { id: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="font-medium text-slate-800">
        {label}
      </label>
      {children}
      {error ? (
        <p id={`${id}-error`} role="alert" className="text-sm text-rose-700">
          {error}
        </p>
      ) : null}
    </div>
  );
}

export default function FormField({
  label,
  error,
  ...input
}: FieldProps & InputHTMLAttributes<HTMLInputElement>) {
  const id = useId();
  return (
    <Field id={id} label={label} error={error}>
      <input
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? `${id}-error` : undefined}
        className={`${controlClass} ${error ? "border-rose-700" : "border-slate-500"}`}
        {...input}
      />
    </Field>
  );
}

export function SelectField({
  label,
  ...select
}: { label: string } & SelectHTMLAttributes<HTMLSelectElement>) {
  const id = useId();
  return (
    <Field id={id} label={label}>
      <select
        id={id}
        className={`${controlClass} border-slate-500`}
        {...select}
      />
    </Field>
  );
}
