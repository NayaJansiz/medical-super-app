import { lazy, type ComponentType } from "react";

import type { Role } from "../api/types";

export interface Page {
  path: string;
  /** Translation key, used for the menu and as the page's name. */
  label: string;
  /** Who sees it. Missing means everyone who is signed in. */
  roles?: Role[];
  component: ComponentType;
}

/**
 * Every signed-in page. The menu and the routes both read this list, so they
 * cannot disagree. It is a convenience only: the server decides who may see
 * what. Each page is its own download.
 */
export const pages: Page[] = [
  {
    path: "/",
    label: "nav.home",
    component: lazy(() => import("../pages/HomePage")),
  },
  {
    path: "/profile",
    label: "profile.title",
    roles: ["patient"],
    component: lazy(() => import("../pages/ProfilePage")),
  },
  {
    path: "/consents",
    label: "consents.title",
    roles: ["patient"],
    component: lazy(() => import("../pages/ConsentsPage")),
  },
];

export function pagesFor(role: Role): Page[] {
  return pages.filter((page) => !page.roles || page.roles.includes(role));
}
