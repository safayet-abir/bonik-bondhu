/* eslint-disable @typescript-eslint/no-explicit-any -- the snapshot is a stored JSON document (bb-report-v1) */
import { createPortal } from "react-dom";
import { useTranslation } from "react-i18next";

import type { CaseFile } from "../../api/types";
import type { Lang } from "../../i18n";
import { formatDate, todayDhaka } from "../../lib/dates";
import { CaseBrief } from "./CaseBrief";

/** One paper page of a case for the lender's own committee: the owner's approved copy, the officer's private checks and
 *  empty lines to sign. It exists only while printing. Nothing here is advice to lend (the brief's own rule). */
export function CasePrint({ c, officer }: { c: CaseFile; officer: string }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language as Lang;
  const day = (v: string) => formatDate(v.slice(0, 10), lang);
  const who = c.snapshot.sections.profile_summary as Record<string, any> | undefined;
  return createPortal(
    <article id="print-sheet" aria-label={t("print.title")} className="flex flex-col gap-3 bg-white p-6 text-small text-bb-text">
      <header className="flex items-start justify-between gap-4 border-b-2 border-bb-iron pb-2">
        <div>
          <h1 className="font-display text-title font-semibold">{who?.display_name ?? t("lender.case_file")}{c.snapshot.is_demo ? " · DEMO" : ""}</h1>
          {who ? <p>{[t(`profile.type.${who.activity_type}`), who.business_category, who.upazila, who.district].filter(Boolean).join(" · ")}</p> : null}
        </div>
        <p className="text-right">{t("print.title")}<br />{c.organization.name}<br />{t("print.by", { name: officer, date: day(todayDhaka()) })}</p>
      </header>
      <CaseBrief c={c} sheet />
      <section>
        <h2 className="font-semibold">{t("print.checks")}</h2>
        <ul className="grid grid-cols-2 gap-x-6">
          {c.checks.map((k) => (
            <li key={k.item} className="border-b border-bb-border py-1">
              {t(`check.${k.item}`)}: <b>{t(k.state ? `check.state.${k.state}` : "print.not_checked")}</b>{k.note ? ` (${k.note})` : ""}
            </li>
          ))}
        </ul>
      </section>
      {c.review?.decision ? (
        <p><b>{t("lender.decision_recorded", { decision: t(`decision.${c.review.decision}`) })}</b> {c.review.decision_reason}</p>
      ) : null}
      <section>
        <h2 className="font-semibold">{t("print.remarks")}</h2>
        <div className="h-20 rounded border border-bb-border" />
        <div className="mt-10 grid grid-cols-3 gap-8 text-center">
          {[1, 2, 3].map((n) => <p key={n} className="border-t border-bb-iron pt-1">{t("print.sign")}</p>)}
        </div>
      </section>
      <footer className="border-t border-bb-border pt-2 text-caption">
        <p><b>{t("print.rule", { date: day(c.consent.valid_until) })}</b></p>
        <p className="break-all">SHA-256 {c.consent.snapshot_sha256}</p>
      </footer>
    </article>, document.body);
}
