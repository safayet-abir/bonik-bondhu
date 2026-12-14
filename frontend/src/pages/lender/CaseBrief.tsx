/* eslint-disable @typescript-eslint/no-explicit-any -- the snapshot is a stored JSON document (bb-report-v1) */
import { AlertTriangle, Check, CircleAlert } from "lucide-react";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import type { CaseFile } from "../../api/types";
import { PairBars } from "../../components/CashLine";
import type { Lang } from "../../i18n";
import { formatDate } from "../../lib/dates";
import { STATUS_KEY, STATUS_TONE } from "../../lib/financing";
import { formatNumber, formatTaka } from "../../lib/format";

type S = Record<string, any>;
type Point = { text: string; to: string; bad?: boolean };

/** One line per what-if, each said once (the same price rise can come from the app and from the news). */
export function whatIfs(a: S, t: ReturnType<typeof useTranslation>["t"], lang: Lang): { text: string; fits: boolean }[] {
  const n = (v: unknown) => formatNumber(String(v ?? 0), lang);
  const seen = new Map<string, boolean>();
  for (const s of (a.scenarios ?? []) as S[]) {
    const key = s.scenario_type === "input_price_rise" ? (s.parameters?.share ? "scn.price_rise" : "lender.scn_input")
      : ({ supplier_delay: "scn.delay", harvest_price_fall: "lender.scn_price", yield_shortfall: "lender.scn_yield" } as S)[s.scenario_type] ?? "scn.whatif";
    const name = t(key, { supplier: s.supplier ?? t("scn.main_supplier"), days: n(s.parameters?.days), pct: n(Math.round(Number(s.parameters?.pct ?? 0) * 1000) / 10) });
    const short = s.result?.first_shortfall;
    const result = s.result?.kind === "shop_due_dates"
      ? (short ? t("lender.short_on", { date: formatDate(short.date, lang), amount: formatTaka(short.shortfall_vs_reserve, lang) }) : t("scn.covered"))
      : (s.result?.covered ? t("scn.crop_covered", { amount: formatTaka(s.result.surplus_or_shortfall, lang) }) : t("lender.not_covered"));
    seen.set(`${name}: ${result}`, !(short || s.result?.covered === false));
  }
  return [...seen].map(([text, fits]) => ({ text, fits }));
}

/** The half-minute read at the top of a case: what is asked, what the check found, what to look at first and what
 *  holds up. Facts from the shared copy only; never advice to lend or not to lend. */
export function CaseBrief({ c, sheet = false }: { c: CaseFile; sheet?: boolean }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language as Lang;
  const s = c.snapshot.sections as S;
  const fr = s.financing_request as S | undefined;
  if (!fr) return null;
  const a = fr.assessment as S;
  const b = (a.base_result ?? {}) as S;
  const tk = (v: string) => formatTaka(v, lang);
  const day = (v: string) => formatDate(v.slice(0, 10), lang);
  const num = (v: unknown) => formatNumber(String(v), lang);
  const flags = new Set<string>(a.flags ?? []);
  const bad = whatIfs(a, t, lang).filter((w) => !w.fits);
  const farmShort = b.kind === "crop_harvest" && b.covered === false;

  const look = ([
    b.first_shortfall ? { bad: true, to: "cash", text: t("brief.short", { date: day(b.first_shortfall.date), amount: tk(b.first_shortfall.shortfall_vs_reserve) }) } : null,
    farmShort ? { bad: true, to: "cash", text: t("brief.harvest_short", { amount: tk(String(b.surplus_or_shortfall).replace("-", "")) }) } : null,
    a.missing_items?.length ? { bad: true, to: "request", text: t("brief.missing", { n: num(a.missing_items.length) }) } : null,
    flags.has("existing_debt_overdue") ? { bad: true, to: "money", text: t("brief.overdue") } : null,
    flags.has("pre_harvest_cash_shortfall") ? { to: "cash", text: t("brief.pre_harvest") } : null,
    flags.has("request_exceeds_gap") ? { to: "request", text: t("brief.over", { amount: tk(fr.request_minus_gap) }) } : null,
    ...bad.slice(0, 2).map((w) => ({ to: "risks", text: w.text })),
    s.supplier_risk?.high_dependency ? { to: "risks", text: t("brief.supplier", { pct: num(s.supplier_risk.top_share_pct) }) }
      : flags.has("high_supplier_dependency") ? { to: "risks", text: t("flag.high_supplier_dependency") } : null,
    flags.has("weak_price_evidence") ? { to: "request", text: t("brief.prices") } : null,
    flags.has("starting_cash_unknown") ? { to: "request", text: t("brief.no_cash") } : null,
    flags.has("interest_fees_unknown") ? { to: "request", text: t("brief.no_interest") } : null,
    flags.has("reserve_zero") ? { to: "cash", text: t("brief.no_reserve") } : null,
    flags.has("existing_debt_dates_outdated") ? { to: "money", text: t("brief.old_dates") } : null,
  ] as (Point | null)[]).filter((p): p is Point => p !== null).slice(0, 7);

  const cover = s.money_summary?.record_coverage;
  const holds = ([
    b.kind === "shop_due_dates" && !b.first_shortfall ? { to: "cash", text: t("brief.covers", { n: num(b.checks?.length ?? 0) }) } : null,
    b.kind === "crop_harvest" && b.covered ? { to: "cash", text: t("brief.harvest_ok", { amount: tk(b.surplus_or_shortfall) }) } : null,
    cover && cover.weeks_with_records === cover.window_weeks ? { to: "money", text: t("brief.records", { n: num(cover.window_weeks) }) } : null,
    (a.scenarios ?? []).length && !bad.length ? { to: "risks", text: t("brief.whatifs_ok") } : null,
    s.obligations?.no_debt_declared ? { to: "money", text: t("brief.no_loans") } : null,
    c.consent.hash_verified ? { to: "papers", text: t("brief.unchanged") } : null,
  ] as (Point | null)[]).filter((p): p is Point => p !== null).slice(0, 5);

  const tone = { success: "bg-bb-success", danger: "bg-bb-danger", info: "bg-bb-info" }[STATUS_TONE[a.status as keyof typeof STATUS_TONE]];
  const ToneIcon = a.status === "ready_for_lender_review" ? Check : CircleAlert;
  const prop = fr.proposal as S;
  const list = (title: string, items: Point[], icon: (p: Point) => ReactNode, none: string) => (
    <div className="flex min-w-0 flex-col gap-2 p-5">
      <h3 className="font-display text-card font-semibold">{title}</h3>
      {items.length === 0 ? <p className="text-bb-muted">{none}</p> : (
        <ul className="flex flex-col gap-1">
          {items.map((p) => (
            <li key={p.text} className="flex gap-2.5">
              {icon(p)}
              <a href={`#${p.to}`} className="min-w-0 py-1 decoration-bb-border underline hover:decoration-bb-wall">{p.text}</a>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
  return (
    <section id={sheet ? undefined : "brief"} aria-label={t("case.nav.brief")} className="bb-hard scroll-mt-20 overflow-hidden rounded-2xl bg-bb-surface">
      <div className="grid lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
        <div className="flex flex-col gap-4 p-5">
          <div className="flex items-center gap-3">
            <span aria-hidden className={`flex size-10 shrink-0 items-center justify-center rounded-full text-white ${tone}`}><ToneIcon className="size-6" strokeWidth={2.6} /></span>
            <div>
              <p className="font-display text-title font-semibold leading-tight">{t(STATUS_KEY[a.status as keyof typeof STATUS_KEY])}</p>
              <p className="text-small text-bb-muted">{t("asm.not_approval")} · {t("lender.checked_on", { date: day(a.as_of_date) })}</p>
            </div>
          </div>
          {fr.purpose_text ? <p className="border-t border-bb-border pt-3">{fr.purpose_text}</p> : null}
        </div>
        <div className="border-t border-bb-border p-5 lg:border-l lg:border-t-0">
          <PairBars rows={[{ label: t("brief.asked"), value: fr.requested_amount },
                           ...(fr.funding_gap == null ? [] : [{ label: t("brief.needed"), value: fr.funding_gap as string, tone: "brass" as const }])]} />
          {prop.repayment_total ? (
            <p className="mt-3 text-small text-bb-muted">
              {prop.schedule_type === "single_payment"
                ? t("asm.proposal_single", { amount: tk(prop.repayment_total), date: day(prop.first_due_date) })
                : t("asm.proposal_equal", { n: num(prop.installment_count), freq: t(`debt.freq.${prop.frequency}`), total: tk(prop.repayment_total) })}
            </p>
          ) : null}
        </div>
      </div>
      <div className="grid border-t-2 border-bb-iron md:grid-cols-2 md:divide-x md:divide-bb-border">
        {list(t("brief.look"), look, (p) => <AlertTriangle aria-hidden className={`mt-2 size-4 shrink-0 ${p.bad ? "text-bb-danger" : "text-bb-warning"}`} />, t("brief.look_none"))}
        <div className="border-t border-bb-border md:border-t-0">
          {list(t("brief.holds"), holds, () => <Check aria-hidden className="mt-2 size-4 shrink-0 text-bb-success" strokeWidth={3} />, t("brief.holds_none"))}
        </div>
      </div>
      <p className="border-t border-bb-border bg-bb-bg px-5 py-2 text-caption text-bb-muted">{t("brief.source")}</p>
    </section>
  );
}
