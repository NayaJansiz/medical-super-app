import { lazy, type ComponentType } from "react";

import type { Role } from "../api/types";
import type { IconName } from "../components/Icon";

export interface Page {
  path: string;
  /** Translation key, used for the menu and as the page's name. */
  label: string;
  /** One or two words, for the tabs on a phone. */
  shortLabel: string;
  icon: IconName;
  /** Reached from another page, so it has no place in the menu. */
  hidden?: boolean;
  /** Who sees it. Missing means everyone who is signed in. */
  roles?: Role[];
  component: ComponentType;
}

const DRUG_READERS: Role[] = ["patient", "doctor", "pharmacist", "super_admin"];
const DrugsPage = lazy(() => import("../pages/DrugsPage"));

/**
 * Every signed-in page. The menu and the routes both read this list, so they
 * cannot disagree. It is a convenience only: the server decides who may see
 * what. Each page is its own download.
 */
export const pages: Page[] = [
  {
    path: "/",
    label: "nav.home",
    shortLabel: "nav.home",
    icon: "home",
    component: lazy(() => import("../pages/HomePage")),
  },
  {
    path: "/visits",
    label: "visits.title",
    shortLabel: "visits.title",
    icon: "calendar",
    roles: ["patient"],
    component: lazy(() => import("../pages/VisitsPage")),
  },
  {
    path: "/visits",
    label: "visits.title",
    shortLabel: "visits.title",
    icon: "calendar",
    roles: ["doctor"],
    component: lazy(() => import("../pages/DoctorVisitsPage")),
  },
  {
    path: "/invoices",
    label: "invoices.title",
    shortLabel: "invoices.title",
    icon: "file",
    roles: ["doctor"],
    component: lazy(() => import("../pages/DoctorInvoicesPage")),
  },
  {
    // Under /visits so that the Visits entry stays lit; a sixth tab is too
    // many for a phone.
    path: "/visits/invoices",
    label: "invoices.title",
    shortLabel: "invoices.title",
    icon: "file",
    hidden: true,
    roles: ["patient"],
    component: lazy(() => import("../pages/InvoicesPage")),
  },
  {
    path: "/times",
    label: "times.title",
    shortLabel: "nav.times",
    icon: "clock",
    roles: ["doctor"],
    component: lazy(() => import("../pages/TimesPage")),
  },
  {
    path: "/visits/new",
    label: "visits.book",
    shortLabel: "visits.book",
    icon: "calendar",
    hidden: true,
    roles: ["patient"],
    component: lazy(() => import("../pages/BookVisitPage")),
  },
  {
    path: "/profile",
    label: "profile.title",
    shortLabel: "nav.profile",
    icon: "file",
    roles: ["patient"],
    component: lazy(() => import("../pages/ProfilePage")),
  },
  {
    // From Home: a sixth tab is too many for a phone.
    path: "/card",
    label: "card.title",
    shortLabel: "card.title",
    icon: "file",
    hidden: true,
    roles: ["patient"],
    component: lazy(() => import("../pages/HealthCardPage")),
  },
  {
    path: "/card/share",
    label: "share.title",
    shortLabel: "share.title",
    icon: "eye",
    hidden: true,
    roles: ["patient"],
    component: lazy(() => import("../pages/ShareCardPage")),
  },
  {
    path: "/readings",
    label: "readings.title",
    shortLabel: "readings.title",
    icon: "pulse",
    hidden: true,
    roles: ["patient"],
    component: lazy(() => import("../pages/ReadingsPage")),
  },
  {
    path: "/patients",
    label: "patients.title",
    shortLabel: "patients.title",
    icon: "pulse",
    hidden: true,
    roles: ["doctor"],
    component: lazy(() => import("../pages/PatientsPage")),
  },
  {
    path: "/patients/:id",
    label: "readings.title",
    shortLabel: "readings.title",
    icon: "pulse",
    hidden: true,
    roles: ["doctor"],
    component: lazy(() => import("../pages/PatientReadingsPage")),
  },
  {
    path: "/consents",
    label: "consents.title",
    shortLabel: "nav.sharing",
    icon: "eye",
    roles: ["patient"],
    component: lazy(() => import("../pages/ConsentsPage")),
  },
  {
    path: "/access",
    label: "access.title",
    shortLabel: "nav.access",
    icon: "clock",
    roles: ["patient"],
    component: lazy(() => import("../pages/AccessLogPage")),
  },
  {
    path: "/drugs",
    label: "drugs.title",
    shortLabel: "drugs.title",
    icon: "pill",
    roles: ["doctor", "pharmacist", "super_admin"],
    component: DrugsPage,
  },
  {
    // From Home: a sixth tab is too many for a phone.
    path: "/drugs",
    label: "drugs.title",
    shortLabel: "drugs.title",
    icon: "pill",
    hidden: true,
    roles: ["patient"],
    component: DrugsPage,
  },
  {
    path: "/drugs/check",
    label: "check.title",
    shortLabel: "check.title",
    icon: "pill",
    hidden: true,
    roles: DRUG_READERS,
    component: lazy(() => import("../pages/CheckDrugsPage")),
  },
  {
    path: "/drugs/:id",
    label: "drugs.title",
    shortLabel: "drugs.title",
    icon: "pill",
    hidden: true,
    roles: DRUG_READERS,
    component: lazy(() => import("../pages/DrugPage")),
  },
  {
    // Home links here, only while the server says a model can answer.
    path: "/assistant",
    label: "assistant.title",
    shortLabel: "assistant.title",
    icon: "file",
    hidden: true,
    component: lazy(() => import("../pages/AssistantPage")),
  },
];

export function pagesFor(role: Role): Page[] {
  return pages.filter((page) => !page.roles || page.roles.includes(role));
}
