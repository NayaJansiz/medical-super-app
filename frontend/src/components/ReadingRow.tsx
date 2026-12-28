import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import type { Reading } from "../api/types";
import { useFormat } from "../i18n/format";

/** One reading: the number first, and in red why it needs attention. */
export default function ReadingRow({
  reading,
  children,
}: {
  reading: Reading;
  children?: ReactNode;
}) {
  const { t } = useTranslation();
  const format = useFormat();
  const { kind, value, diastolic, flag } = reading;
  return (
    <li className="flex flex-wrap items-end justify-between gap-4 py-5">
      <div>
        <p className="text-sm text-ink-muted">{t(`readings.kinds.${kind}`)}</p>
        <p className="text-2xl font-medium">
          {/* The upper number stays on the left in Arabic too, as on a meter. */}
          <bdi dir="ltr">
            {format.number(value)}
            {diastolic === null ? null : `/${format.number(diastolic)}`}
          </bdi>{" "}
          <span className="text-base font-normal">
            {t(`readings.units.${kind}`)}
          </span>
        </p>
        {flag ? (
          <p className="font-medium text-rose-700">
            {t(`readings.flags.${flag}`)}
          </p>
        ) : null}
        <p className="text-sm text-ink-muted">
          {format.dateTime(reading.measured_at)}
        </p>
      </div>
      {children}
    </li>
  );
}
