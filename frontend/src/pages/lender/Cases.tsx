import { ArrowRight, CheckCheck, Clock3, Hourglass, Inbox, KeyRound, type LucideIcon } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { api } from "../../api/client";
import type { LenderCase, Page } from "../../api/types";
import { IconTile, TONES, type Tone } from "../../components/Brand";
import { Button } from "../../components/Button";
import { PAIR } from "../../components/Frame";
import { DemoBadge } from "../../components/DemoBadge";
import { EmptyState } from "../../components/EmptyState";
import { ErrorBanner, Loading } from "../../components/PageShell";
import type { Lang } from "../../i18n";
import { formatDate, formatWhen, todayDhaka } from "../../lib/dates";
import { STATUS_KEY } from "../../lib/financing";
import { formatNumber, formatTaka } from "../../lib/format";
import { LenderShell } from "./LenderShell";

type Tray = "you" | "owner" | "done";
const SOON = 3; // days

const open = (c: LenderCase) => c.status === "approved" && !c.is_expired;
const daysLeft = (c: LenderCase) =>
  c.valid_until ? Math.round((Date.parse(c.valid_until.slice(0, 10)) - Date.parse(todayDhaka())) / 86_400_000) : null;
/** Where the paper lies: on your side, on the owner's side, or finished. */
function trayOf(c: LenderCase): Tray {
  if (c.status === "requested") return "owner";
  if (!open(c)) return "done";
  if (c.meeting?.status === "proposed") return "owner";
  if (c.owner_replied || c.meeting?.status === "declined" || (c.meeting?.status === "confirmed" && !c.meeting.is_past)) return "you";
  if (c.decision) return "done";
  return c.review_status === "info_requested" ? "owner" : "you";
}
/** Ending soon first, then new cases and new answers, then the oldest. */
const rank = (c: LenderCase) => ((daysLeft(c) ?? 99) <= SOON ? 0 : c.owner_replied || !c.last_read_at ? 1 : 2);

/** SCR-L01, the lender's desk: three trays, every case in exactly one of them. Pending cases show no applicant until
 *  the owner approves. Order is by what is waiting, never by how "good" a case is. */
export function Cases() {
  const { t, i18n } = useTranslation();
  const lang = i18n.language as Lang;
  const [cases, setCases] = useState<LenderCase[] | null>(null);
  const [allDone, setAllDone] = useState(false);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    api<Page<LenderCase>>("/lender/cases").then((r) => setCases(r.items)).catch(setError);
  }, []);

  const n = (v: number) => formatNumber(String(v), lang);
  const day = (iso: string) => formatDate(iso.slice(0, 10), lang);
  const all = cases ?? [];
  const you = all.filter((c) => trayOf(c) === "you").sort((a, b) => rank(a) - rank(b) || a.created_at.localeCompare(b.created_at));
  const owner = all.filter((c) => trayOf(c) === "owner");
  const done = all.filter((c) => trayOf(c) === "done");
  const soon = you.filter((c) => (daysLeft(c) ?? 99) <= SOON).length;

  function row(c: LenderCase) {
    const kind = c.applicant ? PAIR[c.applicant.activity_type === "shop" ? 0 : 1] : null;
    const left = daysLeft(c);
    const hurry = open(c) && !c.decision && left !== null && left <= SOON;
    const name = c.applicant?.display_name;
    const next = c.status === "requested" ? t("desk.sent", { date: day(c.created_at) })
      : open(c) && c.owner_replied ? t("desk.replied")
      : open(c) && c.meeting?.status === "proposed" ? t("desk.meeting_offered")
      : open(c) && c.meeting?.status === "declined" ? t("desk.meeting_other")
      : open(c) && c.meeting?.status === "confirmed" && !c.meeting.is_past && c.meeting.at ? t("desk.meeting_at", { when: formatWhen(c.meeting.at, lang) })
      : c.decision ? t("desk.decided", { decision: t(`decision.${c.decision}`) })
      : !open(c) ? t(`consent.status.${c.is_expired ? "expired" : c.status}`)
      : c.review_status === "info_requested" ? t("desk.asked")
      : c.last_read_at ? t("desk.continue") : t("desk.new");
    return (
      <li key={c.consent_id} className="relative flex items-start gap-3 border-t border-bb-border px-4 py-3.5 first:border-t-0 has-[a:hover]:bg-bb-primary-soft">
        {kind ? <IconTile icon={kind.icon} tone={kind.tone} /> : <IconTile icon={Hourglass} tone="sky" />}
        <div className="min-w-0 flex-1">
          <p className="flex flex-wrap items-center gap-x-2 font-display text-card font-semibold leading-snug">
            {name ? (open(c)
              ? <Link to={`/lender/cases/${c.consent_id}`} className="after:absolute after:inset-0">{name}</Link>
              : <span>{name}</span>) : <span className="text-bb-muted">{t("lender.awaiting_owner")}</span>}
            {c.applicant?.is_demo ? <DemoBadge /> : null}
          </p>
          <p className="text-small text-bb-muted">
            {[c.applicant ? t(`profile.type.${c.applicant.activity_type}`) : null, c.assessment_status ? t(STATUS_KEY[c.assessment_status]) : null,
              open(c) && c.checked ? t("desk.checked", { done: n(c.checked), all: n(c.checks_total) }) : null].filter(Boolean).join(" · ")}
          </p>
          <p className={`mt-0.5 text-small font-semibold ${open(c) && (c.owner_replied || !c.last_read_at) ? "text-bb-info" : open(c) && c.meeting?.status === "confirmed" && !c.meeting.is_past ? "text-bb-success" : ""}`}>{next}</p>
        </div>
        <div className="shrink-0 text-right">
          {c.requested_amount ? <p className="tabular font-display text-card font-semibold">{formatTaka(c.requested_amount, lang)}</p> : null}
          {open(c) && left !== null ? (
            <p className={`flex items-center justify-end gap-1 text-small ${hurry ? "font-semibold text-bb-danger" : "text-bb-muted"}`}>
              {hurry ? <Clock3 aria-hidden className="size-4" /> : null}
              {left <= 0 ? t("desk.ends_today") : t("desk.days_left", { n: n(left) })}
            </p>
          ) : null}
        </div>
      </li>
    );
  }

  const tray = (key: Tray, icon: LucideIcon, tone: Tone, items: LenderCase[], foot?: ReactNode) => (
    <section aria-labelledby={`tray-${key}`} className="bb-hard flex h-fit flex-col overflow-hidden rounded-2xl bg-bb-surface">
      <div className={`flex items-center gap-3 border-b-2 border-bb-iron px-4 py-3 ${TONES[tone]}`}>
        <IconTile icon={icon} tone={tone} size="sm" />
        <h2 id={`tray-${key}`} className="flex-1 font-display text-card font-semibold">{t(`desk.tray.${key}`)}</h2>
        <span className="tabular font-display text-title font-semibold">{n(items.length)}</span>
      </div>
      {items.length ? <ul>{(key === "done" && !allDone ? items.slice(0, 4) : items).map(row)}</ul>
        : <p className="px-4 py-6 text-bb-muted">{t(`desk.empty.${key}`)}</p>}
      {foot}
    </section>
  );

  return (
    <LenderShell title={t("desk.title")}
                 line={cases && all.length ? t(soon ? "desk.line_soon" : "desk.line", { you: n(you.length), owner: n(owner.length), soon: n(soon) }) : undefined}>
      <ErrorBanner error={error} />
      {!cases && !error ? <Loading /> : null}
      {cases && all.length === 0 ? (
        <EmptyState icon={<Inbox className="size-10" />} message={t("lender.no_cases")}
                    action={<Link to="/lender/request" className="font-semibold text-bb-primary underline">{t("desk.enter_code")}</Link>} />
      ) : null}
      {all.length ? (
        <div className="grid gap-5 lg:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)]">
          {tray("you", Inbox, "turmeric", you)}
          <div className="flex flex-col gap-5">
            {tray("owner", Hourglass, "sky", owner)}
            <Link to="/lender/request"
                  className="bb-hard flex items-center gap-3 rounded-2xl bg-bb-wall p-4 text-white transition-transform duration-100 active:translate-x-0.5 active:translate-y-0.5">
              <IconTile icon={KeyRound} tone="turmeric" />
              <span className="flex-1"><span className="block font-display text-card font-semibold">{t("desk.enter_code")}</span>
                <span className="text-small text-[#d6ece8]">{t("desk.enter_code_hint")}</span></span>
              <ArrowRight aria-hidden className="size-5" />
            </Link>
          </div>
          {done.length ? (
            <div className="lg:col-span-2">
              {tray("done", CheckCheck, "leaf", done, done.length > 4 ? (
                <div className="border-t border-bb-border p-3">
                  <Button variant="secondary" onClick={() => setAllDone((v) => !v)}>{t(allDone ? "desk.less" : "desk.more", { n: n(done.length) })}</Button>
                </div>
              ) : null)}
            </div>
          ) : null}
        </div>
      ) : null}
    </LenderShell>
  );
}
