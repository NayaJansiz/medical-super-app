import { usePageTitle } from "./usePageTitle";

/** The page's only h1. Also names the browser tab. */
export default function PageHeader({
  title,
  intro,
}: {
  title: string;
  intro?: string;
}) {
  usePageTitle(title);

  return (
    <header className="mb-8">
      <h1 className="text-3xl font-medium leading-tight tracking-tight rtl:tracking-normal text-ink">
        {title}
      </h1>
      {intro ? (
        <p className="mt-2 max-w-prose text-ink-muted">{intro}</p>
      ) : null}
    </header>
  );
}
