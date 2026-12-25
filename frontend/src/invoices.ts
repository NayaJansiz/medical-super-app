import { useQuery } from "@tanstack/react-query";

import * as api from "./api/client";
import { queryKeys } from "./api/query";

export const MAX_AMOUNT = 1_000_000_000; // the server's limit

export function useInvoices() {
  return useQuery({ queryKey: queryKeys.invoices, queryFn: api.listInvoices });
}

/**
 * A whole amount from what was typed, or null. Accepts Arabic digits and
 * thousands separators, but no decimals: the server stores whole units.
 */
export function readAmount(text: string): number | null {
  const plain = text
    .trim()
    .replace(/[٠-٩]/g, (digit) => String("٠١٢٣٤٥٦٧٨٩".indexOf(digit)));
  if (!/^(\d+|\d{1,3}([,٬ ]\d{3})+)$/.test(plain)) return null;
  const amount = Number(plain.replace(/\D/g, ""));
  return amount > 0 && amount <= MAX_AMOUNT ? amount : null;
}
