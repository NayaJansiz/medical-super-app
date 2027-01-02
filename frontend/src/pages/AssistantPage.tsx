import { useMutation } from "@tanstack/react-query";
import {
  useEffect,
  useId,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { useTranslation } from "react-i18next";

import * as api from "../api/client";
import { errorKey } from "../api/errors";
import type { AssistantReply } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import AssistantStep from "../components/AssistantStep";
import Button from "../components/Button";
import NightPanel, { bigType } from "../components/NightPanel";
import DoctorPage from "../components/DoctorPage";
import LabPhoto from "../components/LabPhoto";
import RecordChoice from "../components/RecordChoice";
import Notice from "../components/Notice";
import UnverifiedBadge from "../components/UnverifiedBadge";
import { usePageTitle } from "../components/usePageTitle";

// The server accepts at most this many characters.
const MAX_QUESTION = 1000;
// The server looks back this far.
const MAX_HISTORY = 4;
// One page for the doctor is made from at most this many.
const MAX_PAGE_TURNS = 20;
const QUESTIONS = ["fever", "sleep", "throat"];

interface Turn {
  id: number;
  question: string;
  reply: AssistantReply;
}

/** The reply follows the language of the question, not of the screen. */
function ReplyText({ reply }: { reply: AssistantReply }) {
  return (
    <p
      lang={reply.language}
      dir={reply.language === "ar" ? "rtl" : "ltr"}
      className="max-w-prose whitespace-pre-line text-start text-lg leading-relaxed"
    >
      {reply.text}
    </p>
  );
}

/** Takes the focus, so it is seen and read out before anything else. */
function EmergencyBanner({ reply }: { reply: AssistantReply }) {
  const { t } = useTranslation();
  const banner = useRef<HTMLDivElement>(null);
  useEffect(() => banner.current?.focus(), [reply]);
  return (
    <div
      ref={banner}
      role="alert"
      tabIndex={-1}
      className="mb-6 rounded-3xl bg-rose-800 p-6 text-xl text-white sm:p-10"
    >
      <h2 className={`mb-5 ${bigType}`}>{t("assistant.emergency")}</h2>
      <ReplyText reply={reply} />
    </div>
  );
}

/**
 * What the assistant wants to know, then the line about emergencies. The
 * children follow the language of the screen, like every button.
 */
function QuestionBack({
  reply,
  children,
}: {
  reply: AssistantReply;
  children?: ReactNode;
}) {
  const [question, ...rest] = reply.text.split("\n\n");
  const language = {
    lang: reply.language,
    dir: reply.language === "ar" ? "rtl" : "ltr",
  };
  return (
    <div className="max-w-prose">
      <p {...language} className="text-start text-2xl leading-relaxed">
        {question}
      </p>
      {children}
      <p {...language} className="mt-4 text-start text-ink-muted">
        {rest.join(" ")}
      </p>
    </div>
  );
}

function Answer({ reply, latest }: { reply: AssistantReply; latest: boolean }) {
  const { t } = useTranslation();
  // An emergency is shown above, once. A fixed refusal has nothing to verify.
  if (reply.outcome === "escalated") return <p>{t("assistant.seeAbove")}</p>;
  if (reply.outcome === "asked") return <QuestionBack reply={reply} />;
  if (reply.action)
    return (
      <QuestionBack reply={reply}>
        <div className="my-6">
          <AssistantStep step={reply.action} open={latest} />
        </div>
      </QuestionBack>
    );
  if (reply.outcome !== "answered")
    return (
      <>
        <ReplyText reply={reply} />
        {reply.used_record ? (
          <p className="mt-5 text-sm text-ink-muted">
            {t("assistant.record.used")}
          </p>
        ) : null}
      </>
    );
  return (
    <>
      <ReplyText reply={reply} />
      <div className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-2 text-sm text-ink-muted">
        {reply.unverified ? <UnverifiedBadge /> : null}
        {reply.used_record ? <span>{t("assistant.record.used")}</span> : null}
        {reply.citations.length > 0 ? (
          <ul
            aria-label={t("assistant.sources")}
            className="flex flex-wrap gap-x-4"
          >
            {reply.citations.map((source) => (
              <li key={source.number}>
                <bdi>[{source.number}]</bdi>{" "}
                {source.url ? (
                  <a
                    href={source.url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-block py-2 text-ink underline underline-offset-4"
                  >
                    <bdi>{source.title}</bdi>
                  </a>
                ) : (
                  <bdi>{source.title}</bdi>
                )}
                {t("common.comma")}
                <bdi>{source.source}</bdi>
              </li>
            ))}
          </ul>
        ) : null}
      </div>
    </>
  );
}

/**
 * The conversation is kept in memory only, and sent along with each question: leaving the page or signing
 * out forgets them.
 */
export default function AssistantPage() {
  const { t, i18n } = useTranslation();
  usePageTitle(t("assistant.title"));
  const { user } = useAuth();
  const boxId = useId();
  const [question, setQuestion] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const box = useRef<HTMLTextAreaElement>(null);

  const asHistory = (some: Turn[]) =>
    some.map((turn) => ({
      question: turn.question,
      answer: turn.reply.text,
    }));
  const page = useMutation({
    mutationFn: () =>
      api.writeDoctorPage(
        asHistory(turns.slice(-MAX_PAGE_TURNS)),
        i18n.language,
      ),
  });
  const ask = useMutation({
    mutationFn: (asked: string) =>
      api.askAssistant(asked, asHistory(turns.slice(-MAX_HISTORY))),
    onSuccess: (reply, asked) => {
      setTurns((before) => [
        ...before,
        { id: before.length, question: asked, reply },
      ]);
      setQuestion("");
    },
  });

  // Stays up after later questions, until the person starts over.
  const emergency = turns.find((turn) => turn.reply.outcome === "escalated");

  const send = (text: string) => {
    const trimmed = text.trim();
    if (ask.isPending) return;
    if (!trimmed) {
      box.current?.focus();
      return;
    }
    setQuestion(trimmed);
    ask.mutate(trimmed);
  };
  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    send(question);
  };
  const handleKey = (event: KeyboardEvent) => {
    if (
      event.key !== "Enter" ||
      event.shiftKey ||
      event.nativeEvent.isComposing
    )
      return;
    event.preventDefault();
    send(question);
  };
  const startOver = () => {
    setTurns([]);
    setQuestion("");
    ask.reset();
    page.reset();
    box.current?.focus();
  };

  const started = turns.length > 0 || ask.isPending;
  const latest = turns[turns.length - 1];

  // The new answer starts at the top of the screen, ready to read.
  const list = useRef<HTMLUListElement>(null);
  useEffect(() => {
    if (!latest || latest.reply.outcome === "escalated") return;
    list.current?.lastElementChild?.scrollIntoView?.({ block: "start" });
  }, [latest]);

  const panel = (
    <NightPanel compact={started} busy={ask.isPending}>
      {!started ? (
        <div className="relative">
          <h1 className={bigType}>{t("assistant.heading")}</h1>
          <p id={`${boxId}-hint`} className="mt-3 max-w-md text-night-muted">
            {t("assistant.hint")}
          </p>
        </div>
      ) : null}
      <form
        onSubmit={handleSubmit}
        className="relative flex max-w-2xl flex-col gap-3 sm:flex-row sm:items-end"
      >
        <label htmlFor={boxId} className="sr-only">
          {t("assistant.question")}
        </label>
        <textarea
          ref={box}
          id={boxId}
          dir="auto"
          rows={2}
          maxLength={MAX_QUESTION}
          enterKeyHint="send"
          aria-describedby={started ? undefined : `${boxId}-hint`}
          placeholder={started ? t("assistant.continue") : undefined}
          className="min-h-12 w-full resize-none rounded-xl bg-paper px-4 py-3 text-lg text-ink placeholder:text-ink-muted"
          value={question}
          readOnly={ask.isPending}
          onChange={(event) => setQuestion(event.target.value)}
          onKeyDown={handleKey}
        />
        <Button
          type="submit"
          variant="light"
          className="shrink-0"
          disabled={ask.isPending}
        >
          {t("assistant.ask")}
        </Button>
      </form>
    </NightPanel>
  );

  if (page.data?.story.length && user)
    return (
      <>
        {emergency ? (
          <div className="print:hidden">
            <EmergencyBanner reply={emergency.reply} />
          </div>
        ) : null}
        <DoctorPage
          name={user.full_name}
          notes={page.data}
          onBack={() => page.reset()}
        />
      </>
    );

  return (
    <>
      {emergency ? <EmergencyBanner reply={emergency.reply} /> : null}
      {started ? (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-2xl font-medium tracking-tight rtl:tracking-normal">
            {t("assistant.title")}
          </h1>
          {turns.length > 0 ? (
            <Button variant="plain" onClick={startOver}>
              {t("assistant.startOver")}
            </Button>
          ) : null}
        </div>
      ) : (
        panel
      )}

      <ul
        ref={list}
        aria-live="polite"
        aria-label={t("assistant.answers")}
        className="divide-y divide-line"
      >
        {turns.map((turn) => (
          <li key={turn.id} className="scroll-mt-4 py-8">
            <h2
              dir="auto"
              className="mb-4 max-w-2xl whitespace-pre-line break-words text-start text-2xl font-medium tracking-tight sm:text-3xl rtl:tracking-normal"
            >
              {turn.question}
            </h2>
            <Answer reply={turn.reply} latest={turn === latest} />
          </li>
        ))}
      </ul>

      <p role="status" className={ask.isPending ? "my-8 text-lg" : ""}>
        {ask.isPending ? t("assistant.looking") : null}
      </p>
      {ask.error ? (
        <div className="my-6">
          <Notice tone="error">
            <p>{t(errorKey(ask.error, { RATE_LIMITED: "assistant.limit" }))}</p>
            {/* The emergency check runs on the server, so it did not run. */}
            <p className="mt-1 font-medium">{t("assistant.ifEmergency")}</p>
          </Notice>
        </div>
      ) : null}
      {started ? panel : null}
      {turns.length > 0 && user?.role === "patient" ? (
        <section className="mt-8 flex flex-wrap items-center justify-between gap-4 border-t border-line pt-6">
          <div>
            <h2 className="text-xl font-medium">
              {t("assistant.doctor.offer")}
            </h2>
            <p className="mt-1 max-w-prose text-ink-muted">
              {t("assistant.doctor.about")}
            </p>
          </div>
          <Button
            variant="plain"
            disabled={page.isPending || ask.isPending}
            onClick={() => page.mutate()}
          >
            {t(
              page.isPending
                ? "assistant.doctor.writing"
                : "assistant.doctor.make",
            )}
          </Button>
          <div role="status" className="basis-full">
            {page.data ? t("assistant.doctor.nothing") : null}
          </div>
          {page.error ? (
            <div className="basis-full">
              <Notice tone="error">
                {t(
                  errorKey(page.error, {
                    DAILY_LIMIT: "assistant.lab.limit",
                    ASSISTANT_UNAVAILABLE: "assistant.doctor.unavailable",
                  }),
                )}
              </Notice>
            </div>
          ) : null}
        </section>
      ) : null}

      {!started && user?.role === "patient" ? (
        <>
          <LabPhoto onExplain={send} />
          <RecordChoice />
        </>
      ) : null}
      {!started ? (
        <ul
          aria-label={t("assistant.examples")}
          className="mt-6 divide-y divide-line"
        >
          {(user?.role === "patient"
            ? ["pressure", "doctor", ...QUESTIONS]
            : QUESTIONS
          ).map((topic) => (
            <li key={topic}>
              <button
                type="button"
                onClick={() => send(t(`assistant.example.${topic}`))}
                className="w-full py-5 text-start text-xl font-medium tracking-tight hover:text-accent sm:text-2xl rtl:tracking-normal"
              >
                {t(`assistant.example.${topic}`)}
              </button>
            </li>
          ))}
        </ul>
      ) : null}
    </>
  );
}
