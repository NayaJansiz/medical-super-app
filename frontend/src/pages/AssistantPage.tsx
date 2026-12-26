import { useMutation } from "@tanstack/react-query";
import {
  useEffect,
  useId,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
} from "react";
import { useTranslation } from "react-i18next";

import * as api from "../api/client";
import { errorKey } from "../api/errors";
import type { AssistantReply } from "../api/types";
import Button from "../components/Button";
import { controlClass } from "../components/FormField";
import Notice from "../components/Notice";
import PageHeader from "../components/PageHeader";
import UnverifiedBadge from "../components/UnverifiedBadge";

// The server accepts at most this many characters.
const MAX_QUESTION = 1000;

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
      className="max-w-prose whitespace-pre-line text-start"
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
      className="mb-8 rounded-xl bg-rose-800 p-5 text-lg text-white"
    >
      <h2 className="mb-2 text-2xl font-medium">{t("assistant.emergency")}</h2>
      <ReplyText reply={reply} />
    </div>
  );
}

function Answer({ reply }: { reply: AssistantReply }) {
  const { t } = useTranslation();
  // An emergency is shown above, once. A fixed refusal has nothing to verify.
  if (reply.outcome === "escalated") return <p>{t("assistant.seeAbove")}</p>;
  if (reply.outcome !== "answered") return <ReplyText reply={reply} />;
  return (
    <>
      {reply.unverified ? (
        <p className="mb-2">
          <UnverifiedBadge />
        </p>
      ) : null}
      <ReplyText reply={reply} />
      {reply.citations.length > 0 ? (
        <>
          <h3 className="mt-4 text-sm font-medium">{t("assistant.sources")}</h3>
          <ul className="mt-1 text-sm text-ink-muted">
            {reply.citations.map((source) => (
              <li key={source.number}>
                <bdi>[{source.number}]</bdi> <bdi>{source.title}</bdi>
                {t("common.comma")}
                <bdi>{source.source}</bdi>
              </li>
            ))}
          </ul>
        </>
      ) : null}
    </>
  );
}

/**
 * Questions and answers are kept in memory only: leaving the page or signing
 * out forgets them.
 */
export default function AssistantPage() {
  const { t } = useTranslation();
  const boxId = useId();
  const [question, setQuestion] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const box = useRef<HTMLTextAreaElement>(null);

  const ask = useMutation({
    mutationFn: api.askAssistant,
    onSuccess: (reply, asked) => {
      setTurns((before) => [
        { id: before.length, question: asked, reply },
        ...before,
      ]);
      setQuestion("");
    },
  });

  // Stays up after later questions, until the person starts over.
  const emergency = turns.find((turn) => turn.reply.outcome === "escalated");

  const send = (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || ask.isPending) return;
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
    box.current?.focus();
  };

  return (
    <>
      {emergency ? <EmergencyBanner reply={emergency.reply} /> : null}
      <PageHeader title={t("assistant.title")} intro={t("assistant.intro")} />

      <form onSubmit={handleSubmit} className="max-w-2xl">
        <label htmlFor={boxId} className="font-medium">
          {t("assistant.question")}
        </label>
        <p id={`${boxId}-hint`} className="mb-2 text-sm text-ink-muted">
          {t("assistant.noNames")}
        </p>
        <textarea
          ref={box}
          id={boxId}
          dir="auto"
          rows={3}
          maxLength={MAX_QUESTION}
          enterKeyHint="send"
          aria-describedby={`${boxId}-hint`}
          className={`${controlClass} border-edge`}
          value={question}
          readOnly={ask.isPending}
          onChange={(event) => setQuestion(event.target.value)}
          onKeyDown={handleKey}
        />
        <Button
          type="submit"
          className="mt-3"
          disabled={ask.isPending || !question.trim()}
        >
          {t("assistant.ask")}
        </Button>
      </form>

      <div className="mt-6 max-w-2xl">
        <p role="status">{ask.isPending ? t("assistant.looking") : null}</p>
        {ask.error ? (
          <Notice tone="error">
            <p>{t(errorKey(ask.error, { RATE_LIMITED: "assistant.limit" }))}</p>
            {/* The emergency check runs on the server, so it did not run. */}
            <p className="mt-1 font-medium">{t("assistant.ifEmergency")}</p>
          </Notice>
        ) : null}
      </div>

      {turns.length === 0 && !ask.isPending ? (
        <section className="mt-4 max-w-2xl">
          <h2 className="font-medium">{t("assistant.examples")}</h2>
          <ul className="mt-3 flex flex-col items-start gap-2">
            {["fever", "sleep", "throat"].map((topic) => (
              <li key={topic}>
                <Button
                  variant="plain"
                  className="text-start"
                  onClick={() => send(t(`assistant.example.${topic}`))}
                >
                  {t(`assistant.example.${topic}`)}
                </Button>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      <ul
        aria-live="polite"
        aria-label={t("assistant.answers")}
        className="mt-4 max-w-2xl divide-y divide-line"
      >
        {turns.map((turn) => (
          <li key={turn.id} className="py-6">
            <h2
              dir="auto"
              className="mb-3 whitespace-pre-line break-words rounded-xl bg-beige px-4 py-3 font-medium"
            >
              {turn.question}
            </h2>
            <Answer reply={turn.reply} />
          </li>
        ))}
      </ul>
      {turns.length > 0 ? (
        <Button variant="plain" className="mt-2" onClick={startOver}>
          {t("assistant.startOver")}
        </Button>
      ) : null}
    </>
  );
}
