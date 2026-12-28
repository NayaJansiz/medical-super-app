export const SHARED_CARD_PATH = "/c";

/**
 * The link inside the QR code. The code comes after "#", a part that browsers
 * never send to a server, so it cannot end up in a server's log.
 */
export function sharedCardLink(token: string): string {
  return `${window.location.origin}${SHARED_CARD_PATH}#${token}`;
}
