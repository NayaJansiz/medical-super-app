import type { ButtonHTMLAttributes } from "react";

const BASE =
  "inline-flex min-h-12 items-center justify-center rounded-xl px-5 py-2 text-base font-medium disabled:opacity-60";

const VARIANTS = {
  primary: "bg-ink text-white hover:bg-black",
  plain: "border border-edge text-ink hover:bg-beige",
  light: "bg-beige text-ink hover:bg-beige-light",
  danger: "bg-rose-700 text-white hover:bg-rose-800",
};

/** For a link that should look like a button. */
export function buttonClass(variant: keyof typeof VARIANTS): string {
  return `${BASE} ${VARIANTS[variant]}`;
}

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: keyof typeof VARIANTS;
}

export default function Button({
  variant = "primary",
  type = "button",
  className = "",
  ...rest
}: ButtonProps) {
  return (
    <button
      type={type}
      className={`${buttonClass(variant)} ${className}`}
      {...rest}
    />
  );
}
