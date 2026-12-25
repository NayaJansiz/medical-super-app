import { expect, test } from "vitest";

import ar from "./ar.json";
import en from "./en.json";

// "a.b" -> text, for every text in a language file.
function flatten(value: unknown, path = ""): Record<string, string> {
  if (typeof value === "string") return { [path]: value };
  return Object.assign(
    {},
    ...Object.entries(value as object).map(([key, child]) =>
      flatten(child, path ? `${path}.${key}` : key),
    ),
  ) as Record<string, string>;
}

const PLURAL = /_(zero|one|two|few|many|other)$/;
const names = (texts: Record<string, string>) =>
  [...new Set(Object.keys(texts).map((key) => key.replace(PLURAL, "")))].sort();
const placeholders = (text: string) => (text.match(/{{\w+}}/g) ?? []).sort();

const english = flatten(en);
const arabic = flatten(ar);

test("English and Arabic have the same texts", () => {
  expect(names(arabic)).toEqual(names(english));
});

test("no text is empty", () => {
  for (const [key, text] of [
    ...Object.entries(english),
    ...Object.entries(arabic),
  ]) {
    expect(text.trim(), key).not.toBe("");
  }
});

test("translations keep the same placeholders", () => {
  for (const key of Object.keys(english)) {
    if (PLURAL.test(key) || !arabic[key]) continue;
    expect(placeholders(arabic[key]), key).toEqual(placeholders(english[key]));
  }
});
