import { useState } from "react";

import Button from "./Button";

/** A step that is hard to take back: the first press only asks. */
export default function ConfirmButton({
  label,
  confirmLabel,
  keepLabel,
  disabled,
  onConfirm,
}: {
  label: string;
  confirmLabel: string;
  keepLabel: string;
  disabled: boolean;
  onConfirm: () => void;
}) {
  const [asking, setAsking] = useState(false);

  if (!asking) {
    return (
      <Button
        variant="plain"
        disabled={disabled}
        onClick={() => setAsking(true)}
      >
        {label}
      </Button>
    );
  }
  return (
    <div className="flex flex-wrap gap-2">
      <Button
        variant="danger"
        disabled={disabled}
        onClick={() => {
          setAsking(false);
          onConfirm();
        }}
      >
        {confirmLabel}
      </Button>
      <Button
        variant="plain"
        disabled={disabled}
        onClick={() => setAsking(false)}
      >
        {keepLabel}
      </Button>
    </div>
  );
}
