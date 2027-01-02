import { useMutation } from "@tanstack/react-query";
import { useId, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import * as api from "../api/client";
import { errorKey } from "../api/errors";
import type { LabReport, LabRow } from "../api/types";
import { useFormat } from "../i18n/format";
import { placeOf } from "../labResults";
import { openPicture, toJpeg } from "../picture";
import Button from "./Button";
import { controlClass } from "./FormField";
import Notice from "./Notice";

// The server accepts at most this many characters in one question.
const MAX_QUESTION = 1000;

/** "12 to 16", "up to 200", "from 40", or that nothing is printed. */
function useRange() {
  const { t } = useTranslation();
  const format = useFormat();
  return ({ low, high }: LabRow) => {
    const from = low === null ? "" : format.number(low);
    const to = high === null ? "" : format.number(high);
    if (from && to) return t("assistant.lab.range", { from, to });
    if (to) return t("assistant.lab.upTo", { to });
    if (from) return t("assistant.lab.from", { from });
    return t("assistant.lab.noRange");
  };
}

/** The draft, to compare with the paper and correct. */
function Draft({
  report,
  onExplain,
}: {
  report: LabReport;
  onExplain: (question: string) => void;
}) {
  const { t } = useTranslation();
  const rangeOf = useRange();
  const [rows, setRows] = useState(() =>
    report.results.map((row, id) => ({ ...row, id, typed: String(row.value) })),
  );
  const read = rows.map((row) => ({
    ...row,
    value: row.typed.trim() === "" ? NaN : Number(row.typed),
  }));
  const outside = read.filter((row) =>
    ["below", "above"].includes(placeOf(row)),
  );

  const question = t("assistant.lab.question", {
    results: outside
      .map((row) =>
        t(`assistant.lab.result_${placeOf(row)}`, {
          name: row.name,
          value: row.value,
          unit: row.unit,
          range: rangeOf(row),
        }),
      )
      .join("\n"),
  });

  if (report.results.length === 0)
    return (
      <div role="status" className="mt-5 text-lg">
        {t("assistant.lab.nothing")}
      </div>
    );
  return (
    <div className="mt-8">
      <h3 className="text-2xl font-medium">{t("assistant.lab.check")}</h3>
      <p className="mt-2 max-w-prose text-ink-muted">
        {t("assistant.lab.checkHint")}
      </p>
      <ul className="mt-4 divide-y divide-line">
        {read.map((row) => {
          const place = placeOf(row);
          return (
            <li key={row.id} className="py-5">
              <div className="flex flex-wrap items-end justify-between gap-3">
                <label className="flex flex-col gap-1.5 font-medium">
                  <bdi className="self-start">{row.name}</bdi>
                  <span className="flex items-center gap-2 font-normal">
                    <input
                      type="number"
                      step="any"
                      inputMode="decimal"
                      dir="ltr"
                      value={row.typed}
                      onChange={(event) =>
                        setRows((before) =>
                          before.map((old) =>
                            old.id === row.id
                              ? { ...old, typed: event.target.value }
                              : old,
                          ),
                        )
                      }
                      className={`${controlClass} max-w-32 border-edge`}
                    />
                    <bdi>{row.unit}</bdi>
                  </span>
                </label>
                <Button
                  variant="plain"
                  aria-label={t("assistant.lab.removeName", { name: row.name })}
                  onClick={() =>
                    setRows((before) => before.filter((o) => o.id !== row.id))
                  }
                >
                  {t("assistant.lab.remove")}
                </Button>
              </div>
              <p className="mt-2 text-ink-muted">
                {t("assistant.lab.printed", { range: rangeOf(row) })}
              </p>
              {place === "below" || place === "above" ? (
                <p className="font-medium text-rose-700">
                  {t(`assistant.lab.${place}`)}
                </p>
              ) : null}
            </li>
          );
        })}
      </ul>
      {report.unread > 0 ? (
        <p className="mb-4 font-medium">
          {t("assistant.lab.unread", { shown: report.unread })}
        </p>
      ) : null}
      {outside.length > 0 ? (
        <>
          {question.length > MAX_QUESTION ? (
            <p className="mb-4 font-medium">{t("assistant.lab.tooMany")}</p>
          ) : null}
          <Button
            disabled={question.length > MAX_QUESTION}
            onClick={() => onExplain(question)}
          >
            {t("assistant.lab.explain")}
          </Button>
        </>
      ) : null}
      {read.length > 0 && outside.length === 0 ? (
        <p className="max-w-prose text-lg">{t("assistant.lab.noneOutside")}</p>
      ) : null}
    </div>
  );
}

/**
 * A photo of a lab report. The person covers their name, the assistant copies
 * the numbers, and the person checks them before anything is explained.
 */
export default function LabPhoto({
  onExplain,
}: {
  onExplain: (question: string) => void;
}) {
  const { t } = useTranslation();
  const id = useId();
  const file = useRef<HTMLInputElement>(null);
  const [picture, setPicture] = useState<HTMLImageElement | null>(null);
  const [broken, setBroken] = useState(false);
  const [hidden, setHidden] = useState(20);
  const read = useMutation({
    mutationFn: async (chosen: HTMLImageElement) =>
      api.readLabPhoto(toJpeg(chosen, hidden / 100)),
  });

  const choose = async (chosen: File | undefined) => {
    if (!chosen) return;
    read.reset();
    setHidden(20);
    try {
      setPicture(await openPicture(chosen));
      setBroken(false);
    } catch {
      setPicture(null);
      setBroken(true);
    }
  };

  return (
    <section aria-labelledby={id} className="border-b border-line py-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h2
          id={id}
          className="text-xl font-medium tracking-tight rtl:tracking-normal"
        >
          {t("assistant.lab.title")}
        </h2>
        <Button
          variant={picture ? "plain" : "primary"}
          disabled={read.isPending}
          onClick={() => file.current?.click()}
        >
          {t(picture ? "assistant.lab.other" : "assistant.lab.choose")}
        </Button>
      </div>
      <input
        ref={file}
        type="file"
        accept="image/jpeg,image/png,image/webp"
        aria-label={t("assistant.lab.choose")}
        className="hidden"
        onChange={(event) => {
          void choose(event.target.files?.[0]);
          // The same file can be picked again.
          event.target.value = "";
        }}
      />
      <p className="mt-2 max-w-prose text-ink-muted">
        {t("assistant.lab.about")}
      </p>
      {broken ? (
        <div className="mt-4">
          <Notice tone="error">{t("assistant.lab.broken")}</Notice>
        </div>
      ) : null}

      {picture && !read.data ? (
        <div className="mt-6 max-w-md">
          <label htmlFor={`${id}-hide`} className="text-lg font-medium">
            {t("assistant.lab.cover")}
          </label>
          <input
            id={`${id}-hide`}
            type="range"
            min={0}
            max={60}
            value={hidden}
            disabled={read.isPending}
            onChange={(event) => setHidden(Number(event.target.value))}
            className="my-3 h-8 w-full accent-accent"
          />
          <div className="relative border border-line">
            <img
              src={picture.src}
              alt={t("assistant.lab.picture")}
              className="w-full"
            />
            <div
              aria-hidden="true"
              className="absolute inset-x-0 top-0 bg-black"
              style={{ height: `${hidden}%` }}
            />
          </div>
          <p className="my-4 text-ink-muted">{t("assistant.lab.sent")}</p>
          {read.error ? (
            <div className="mb-4">
              <Notice tone="error">
                {t(
                  errorKey(read.error, {
                    DAILY_LIMIT: "assistant.lab.limit",
                    ASSISTANT_UNAVAILABLE: "assistant.lab.unavailable",
                  }),
                )}
              </Notice>
            </div>
          ) : null}
          <Button
            disabled={read.isPending}
            onClick={() => read.mutate(picture)}
          >
            {t(read.isPending ? "assistant.lab.reading" : "assistant.lab.read")}
          </Button>
        </div>
      ) : null}
      {read.data ? <Draft report={read.data} onExplain={onExplain} /> : null}
    </section>
  );
}
