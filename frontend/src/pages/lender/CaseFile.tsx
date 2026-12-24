/* eslint-disable @typescript-eslint/no-explicit-any -- the snapshot is a stored JSON document (bb-report-v1) */
import {
  AlertTriangle, CheckCircle2, ChevronDown, Copy, ExternalLink, FileCheck2, Fingerprint as FingerprintIcon, Globe, HandCoins, HelpCircle, IdCard,
  Landmark, ListChecks, Lock, MessageSquare, MinusCircle, Newspaper, NotebookPen, NotebookText, ShieldCheck, Sprout, Store, TrendingUp, Truck,
  Printer, SlidersHorizontal, Umbrella, Wallet, XCircle, type LucideIcon,
} from "lucide-react";
import { useCallback, useEffect, useState, type ReactNode } from "react";
import { flushSync } from "react-dom";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";

import { api, ApiError, type FieldErrors } from "../../api/client";
import type { Benchmark, CaseFile as CaseFileT, Decision } from "../../api/types";
import { IconTile, type Tone } from "../../components/Brand";
import { Button } from "../../components/Button";
import { Card } from "../../components/Card";
import { MeetingCard, MeetingOffer, Talk } from "../../components/CaseTalk";
import { CashLine, PairBars } from "../../components/CashLine";
import { Chips } from "../../components/Chips";
import { DemoBadge } from "../../components/DemoBadge";
import { GraphView, type SupplyGraphData } from "../../components/SupplyGraph";
import { EconomyFigures } from "../../components/Economy";
import { ErrorBanner, Loading } from "../../components/PageShell";
import { StatusBanner } from "../../components/StatusBanner";
import type { Lang } from "../../i18n";
import { formatDate } from "../../lib/dates";
import { formatNumber, formatTaka } from "../../lib/format";
import { benchmarkText } from "../../lib/sharing";
import { useAuth } from "../../state/Auth";
import { CaseBrief, whatIfs } from "./CaseBrief";
import { CasePrint } from "./CasePrint";
import { LenderShell } from "./LenderShell";
import { Checklist, TermsTrial } from "./LenderTools";

type S = Record<string, any>;

/** One paper of the file: its own tile and colour, as each part of the owner's app has. */
function Section({ title, icon, tone, children }: { title: string; icon: LucideIcon; tone: Tone; children: ReactNode }) {
  return (
    <Card className="flex min-w-0 flex-col gap-3">
      <div className="flex items-center gap-3 border-b border-bb-border pb-3"><IconTile icon={icon} tone={tone} size="sm" />
        <h2 className="font-display text-h3 font-semibold leading-tight">{title}</h2></div>
      {children}
    </Card>
  );
}

function KV({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-1 text-small">
      {rows.map(([k, v]) => (
        <div key={k} className="contents">
          <dt className="text-bb-muted">{k}</dt>
          <dd className="tabular text-right">{v ?? "—"}</dd>
        </div>
      ))}
    </dl>
  );
}

function useFmt() {
  const { t, i18n } = useTranslation();
  const lang = i18n.language as Lang;
  return {
    t, lang,
    tk: (v: string | null | undefined) => (v == null ? "—" : formatTaka(v, lang)),
    num: (v: string | number | null | undefined) => (v == null ? "—" : formatNumber(String(v), lang)),
    day: (v: string | null | undefined) => (v ? formatDate(v.slice(0, 10), lang) : "—"),
  };
}

const ANSWER_ICON = { yes: CheckCircle2, no: XCircle, insufficient_information: HelpCircle, not_applicable: MinusCircle } as const;
const ANSWER_TONE = { yes: "text-bb-success", no: "text-bb-danger", insufficient_information: "text-bb-warning", not_applicable: "text-bb-muted" } as const;

/** F6: yes/no answers + Merkle root. Only answers leave; the entries stay with the owner. */
function BenchmarkSection({ b }: { b: S }) {
  const { t, lang, num, day } = useFmt();
  const [copied, setCopied] = useState(false);
  const root: string = b.commitment.merkle_root;
  return (
    <Section title={t("section.benchmark_proofs")} icon={ListChecks} tone="leaf">
      <ul className="flex flex-col gap-2 text-small">
        {b.answers.map((a: S) => {
          const key = a.answer as keyof typeof ANSWER_ICON;
          const Icon = ANSWER_ICON[key];
          return (
            <li key={a.kind} className="flex gap-2">
              <Icon aria-hidden className={`mt-0.5 size-5 shrink-0 ${ANSWER_TONE[key]}`} />
              <span>{benchmarkText(t, a as Benchmark, lang)}: <span className={`font-semibold ${ANSWER_TONE[key]}`}>{t(`benchmark.answer.${key}`)}</span></span>
            </li>
          );
        })}
      </ul>
      <p className="text-small text-bb-muted">{t("benchmark.sales_basis")}</p>
      <div className="flex flex-wrap items-center gap-2 text-small">
        <span className="text-bb-muted">{t("benchmark.root")}:</span>
        <code className="break-all">{root.slice(0, 16)}…</code>
        <Button variant="secondary" icon={<Copy aria-hidden className="size-4" />}
                onClick={() => void navigator.clipboard?.writeText(root).then(() => setCopied(true))}>
          {copied ? t("share.copied") : t("benchmark.copy_root")}
        </Button>
      </div>
      <p className="text-small text-bb-muted">{t("benchmark.entries", { n: num(b.commitment.leaf_count), from: day(b.period.from), to: day(b.period.to) })}</p>
      <p className="flex gap-2 rounded-lg bg-bb-bg p-2 text-small font-semibold"><Lock aria-hidden className="mt-0.5 size-4 shrink-0" />{t("benchmark.label")}</p>
    </Section>
  );
}

/** Cash on every payment date (shop) or after the harvest (farm), from the check's careful case. */
function CashSection({ fr }: { fr: S }) {
  const { t, tk, num, day } = useFmt();
  const a = fr.assessment as S;
  const b = (a.base_result ?? {}) as S;
  if (b.kind === "shop_due_dates" && b.checks?.length) return (
    <Section title={t("cash.title")} icon={Wallet} tone="teal">
      <p className="text-small text-bb-muted">{t("cash.careful")}</p>
      <CashLine startDate={a.as_of_date} startBalance={b.start_balance} reserve={b.reserve} checks={b.checks} />
      <KV rows={[[t("asm.dates_checked"), num(b.checks.length)], [t("asm.start_balance"), tk(b.start_balance)],
                 [t("asm.reserve"), tk(b.reserve)], [t("asm.lowest_balance"), tk(b.min_balance_after_payment)],
                 [t("lender.first_shortfall"), b.first_shortfall ? `${day(b.first_shortfall.date)} · ${tk(b.first_shortfall.shortfall_vs_reserve)}` : t("lender.none")]]} />
    </Section>
  );
  if (b.kind === "crop_harvest") return (
    <Section title={t("cash.harvest_title")} icon={Wallet} tone="teal">
      <p className="text-small text-bb-muted">{t("cash.careful")}</p>
      <PairBars rows={[{ label: t("asm.available_at_due"), value: b.available_at_due_date }, { label: t("lender.repayment"), value: b.repayment_due, tone: "brass" }]} />
      <KV rows={[[t("asm.income_low"), tk(b.income_low)], [t("season.break_even"), tk(b.break_even_price_per_unit)],
                 [t("season.loan_cover_title"), b.loan_cover_price_per_unit ? tk(b.loan_cover_price_per_unit) : t("season.no_crop_left")]]} />
    </Section>
  );
  return <Section title={t("cash.title")} icon={Wallet} tone="teal"><p className="text-small">{t("cash.none")}</p></Section>;
}

function WhatIfs({ a }: { a: S }) {
  const { t, lang } = useFmt();
  const rows = whatIfs(a, t, lang);
  if (!rows.length) return null;
  return (
    <Section title={t("case.whatifs")} icon={Umbrella} tone="plum">
      <p className="text-small text-bb-muted">{t("case.whatifs_note")}</p>
      <ul className="flex flex-col">
        {rows.map((w) => (
          <li key={w.text} className="flex gap-2.5 border-t border-bb-border py-2 first:border-0">
            {w.fits ? <CheckCircle2 aria-hidden className="mt-1 size-5 shrink-0 text-bb-success" /> : <AlertTriangle aria-hidden className="mt-1 size-5 shrink-0 text-bb-danger" />}
            <span>{w.text}</span>
          </li>
        ))}
      </ul>
    </Section>
  );
}

/** Five most useful headlines first: her own places, then several sources, then the newest. */
function NewsSection({ rows }: { rows: S[] }) {
  const { t, num, day } = useFmt();
  const [all, setAll] = useState(false);
  const near = (n: S) => (n.match_reasons ?? []).some((x: string) => x === "location" || x === "supplier_location");
  const sorted = [...rows].sort((a, b) => Number(near(b)) - Number(near(a)) || Number(b.source_count > 1) - Number(a.source_count > 1)
    || String(b.published_date).localeCompare(String(a.published_date)));
  return (
    <Section title={t("section.news_signals")} icon={Newspaper} tone="sky">
      {rows.length === 0 ? <p className="text-small">{t("news.none")}</p> : (all ? sorted : sorted.slice(0, 5)).map((n, i) => (
        <div key={i} className="flex flex-col gap-0.5 border-t border-bb-border py-2 first:border-0 first:pt-0">
          <p className="font-semibold" lang={n.headline_lang}>{n.is_demo ? <><DemoBadge />{" "}</> : null}
            {n.source_url ? <a href={n.source_url} target="_blank" rel="noopener noreferrer" className="decoration-bb-border underline hover:decoration-bb-wall">{n.headline}<ExternalLink aria-label={t("news.open_source")} className="ml-1 inline size-4 text-bb-primary" /></a> : n.headline}</p>
          <p className="text-small text-bb-muted">{t("news.reported_by", { source: n.source_name, date: day(n.published_date) })} · {t(n.corroboration === "corroborated" ? "news.corroborated" : "news.single")}{n.auto_collected ? ` · ${t("news.auto")}` : ""}{n.ai_classified ? ` · ${t("news.ai_classified")}` : ""}</p>
        </div>))}
      {rows.length > 5 ? (
        <Button variant="secondary" className="self-start" icon={<ChevronDown aria-hidden className={`size-4 ${all ? "rotate-180" : ""}`} />} aria-expanded={all}
                onClick={() => setAll((v) => !v)}>{t(all ? "case.news_less" : "case.news_all", { n: num(rows.length) })}</Button>
      ) : null}
    </Section>
  );
}

function FinancingSection({ fr }: { fr: S }) {
  const { t, tk, num, day } = useFmt();
  const a = fr.assessment as S;
  return (
    <Section title={t("section.financing_request")} icon={HandCoins} tone="chili">
      {fr.over_request_explanation ? <p className="text-small">“{fr.over_request_explanation}”</p> : null}
      {fr.items?.length ? (
        <div className="overflow-x-auto" role="region" aria-label={t("section.financing_request")} tabIndex={0}>
        <table className="w-full text-small">
          <thead className="text-bb-muted"><tr><th className="text-left font-normal">{t("lender.item")}</th>
            <th className="text-right font-normal">{t("lender.qty")}</th><th className="text-right font-normal">{t("lender.total")}</th>
            <th className="text-left font-normal pl-2">{t("lender.price_source")}</th></tr></thead>
          <tbody>{fr.items.map((i: S, n: number) => (
            <tr key={n} className="border-t border-bb-border">
              <td>{i.item_name}</td><td className="tabular text-right">{num(i.quantity)} {i.unit}</td>
              <td className="tabular text-right">{tk(i.line_total)}</td>
              <td className="pl-2">{t(i.price_source_type === "owner_estimate" ? "lender.price_owner" : `price_source.${i.price_source_type}`)}{i.price_date ? ` · ${day(i.price_date)}` : ""}</td>
            </tr>))}</tbody>
        </table>
        </div>
      ) : null}
      <div className="rounded-lg bg-bb-bg p-3 text-small">
        <p className="font-semibold">{t("lender.proposal_label")}</p>
        <p>{fr.proposal.schedule_type === "single_payment"
          ? t("asm.proposal_single", { amount: tk(fr.proposal.repayment_total), date: day(fr.proposal.first_due_date) })
          : t("asm.proposal_equal", { n: num(fr.proposal.installment_count), freq: t(`debt.freq.${fr.proposal.frequency}`),
                                      total: tk(fr.proposal.repayment_total) })}</p>
        {fr.proposal.interest_fees_unknown ? <p className="text-bb-warning">{t("flag.interest_fees_unknown")}</p> : null}
      </div>
      {a.missing_items?.length ? <p className="text-small">{t("asm.missing_title")}: {a.missing_items.map((m: string) => t(`missing.${m}`)).join("; ")}</p> : null}
      <p className="break-all text-caption text-bb-muted">{t("how.hash")}: {a.inputs_sha256}</p>
    </Section>
  );
}

/** Places in the file, in reading order; an empty one gets no tab. */
const PLACES = ["brief", "cash", "terms", "request", "money", "risks", "news", "papers"] as const;
type Place = (typeof PLACES)[number];

function Group({ id, two, children }: { id: Place; two?: boolean; children: ReactNode }) {
  const { t } = useTranslation();
  return (
    <section id={id} aria-label={t(`case.nav.${id}`)} className={`min-w-0 scroll-mt-20 ${two ? "gap-4 xl:columns-2 [&>*+*]:mt-4 xl:[&>*+*]:mt-0 xl:[&>*]:mb-4 xl:[&>*]:break-inside-avoid xl:[&>*:only-child]:mb-0 xl:[&>*:only-child]:[column-span:all]" : "grid gap-4"}`}>{children}</section>
  );
}

/** The index tabs of the file: stays at the top, marks where you are. */
function Index({ places }: { places: Place[] }) {
  const { t } = useTranslation();
  const [at, setAt] = useState<Place>("brief");
  const key = places.join();
  useEffect(() => {
    const seen = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) setAt(e.target.id as Place); }),
      { rootMargin: "-15% 0px -75% 0px" });
    key.split(",").forEach((p) => { const el = document.getElementById(p); if (el) seen.observe(el); });
    return () => seen.disconnect();
  }, [key]);
  return (
    <nav aria-label={t("case.nav")} className="bb-hard-sm sticky top-2 z-20 flex gap-1 overflow-x-auto rounded-xl bg-bb-surface p-1">
      {places.map((p) => (
        <a key={p} href={`#${p}`} aria-current={at === p ? "location" : undefined}
           className={`flex min-h-11 shrink-0 items-center rounded-lg px-4 font-semibold ${at === p ? "bg-bb-wall text-white" : "hover:bg-bb-primary-soft"}`}>{t(`case.nav.${p}`)}</a>
      ))}
      <a href="#review" className="flex min-h-11 shrink-0 items-center rounded-lg px-4 font-semibold text-bb-primary underline lg:hidden">{t("lender.review_panel")}</a>
    </nav>
  );
}

/** Own terms need a finished check in the shared copy. */
const canTry = (s: S) => ["shop_due_dates", "crop_harvest"].includes(s.financing_request?.assessment?.base_result?.kind);

function placesOf(s: S): Place[] {
  const has: Record<Place, boolean> = {
    brief: !!s.financing_request, cash: !!s.financing_request, terms: canTry(s), request: !!s.financing_request || !!s.season_summary,
    money: !!(s.money_summary || s.forecast || s.obligations), risks: !!(s.financing_request || s.supplier_risk), news: !!s.news_signals, papers: true,
  };
  return PLACES.filter((p) => has[p]);
}

function Sections({ c, onWrite }: { c: CaseFileT; onWrite: (text: string) => void }) {
  const { t, tk, num, day } = useFmt();
  const s = c.snapshot.sections as S;
  return (
    <>
      {s.financing_request ? <Group id="cash"><CashSection fr={s.financing_request} /></Group> : null}
      {canTry(s) ? <Group id="terms"><Section title={t("terms.title")} icon={SlidersHorizontal} tone="turmeric"><TermsTrial c={c} onWrite={onWrite} /></Section></Group> : null}
      <Group id="request">
      {s.financing_request ? <FinancingSection fr={s.financing_request} /> : null}
      {s.season_summary ? (
        <Section title={t("section.season_summary")} icon={Sprout} tone="leaf">
          <KV rows={[[t("lender.crop"), s.season_summary.season?.crop_name], [t("season.harvest"), day(s.season_summary.season?.expected_harvest_date)],
                     ...(s.season_summary.season?.actual_harvest_date ? [[t("season.actual_harvest"), `${num(s.season_summary.season.actual_output)} kg · ${day(s.season_summary.season.actual_harvest_date)}`] as [string, string]] : []),
                     [t("lender.income_range"), `${tk(s.season_summary.income_range?.low)} – ${tk(s.season_summary.income_range?.high)}`],
                     [t("lender.planned_cost"), tk(s.season_summary.planned_cost_total)], [t("lender.paid_cost"), tk(s.season_summary.paid_cost_total)],
                     [t("season.break_even"), tk(s.season_summary.break_even_price_per_kg)], [t("season.loan_cover_title"), tk(s.season_summary.loan_cover_price_per_kg)]]} />
          <p className="text-small text-bb-muted">{t("lender.owner_estimates")}</p>
        </Section>
      ) : null}
      </Group>
      <Group id="money" two>
      {s.money_summary ? (
        <Section title={t("section.money_summary")} icon={NotebookPen} tone="leaf">
          <p className="text-small text-bb-muted">{day(s.money_summary.period.from)} – {day(s.money_summary.period.to)}</p>
          <KV rows={[[t("summary.sales_recorded"), tk(s.money_summary.sales_recorded)],
                     [t("summary.net_operating_cash"), tk(s.money_summary.net_operating_cash)],
                     [t("summary.receivables_outstanding"), tk(s.money_summary.receivables_outstanding)],
                     [t("summary.payables_outstanding"), tk(s.money_summary.payables_outstanding)],
                     [t("lender.evidence_mix"), t("lender.evidence_value", { d: num(s.money_summary.evidence_mix?.declared_pct), a: num(s.money_summary.evidence_mix?.document_attached_pct) })],
                     [t("lender.coverage"), `${num(s.money_summary.record_coverage?.weeks_with_records)} / ${num(s.money_summary.record_coverage?.window_weeks)}`]]} />
        </Section>
      ) : null}
      {s.forecast ? (
        <Section title={t("section.forecast")} icon={TrendingUp} tone="turmeric">
          {s.forecast.weekly_net ? (
            <KV rows={[[t("lender.weekly_low"), tk(s.forecast.weekly_net.low)], [t("lender.weekly_expected"), tk(s.forecast.weekly_net.expected)],
                       [t("lender.weekly_high"), tk(s.forecast.weekly_net.high)], [t("lender.coverage"), `${num(s.forecast.weeks_with_records)} / ${num(s.forecast.window_weeks)}`]]} />
          ) : <p className="text-small">{t("forecast.insufficient", { required: num(4), have: num(s.forecast.weeks_with_records) })}</p>}
          <p className="text-small text-bb-muted">{t("forecast.estimate")}</p>
        </Section>
      ) : null}
      {s.obligations ? (
        <Section title={t("section.obligations")} icon={Landmark} tone="sky">
          {s.obligations.declared.length === 0
            ? <p className="text-small">{s.obligations.no_debt_declared ? t("lender.no_debt_declared") : t("lender.none")}</p>
            : s.obligations.declared.map((d: S, n: number) => (
              <p key={n} className="text-small">• {t(`lender_type.${d.lender_type}`)} — {d.lender_label}: {tk(d.outstanding_balance)}
                {d.installment_amount ? ` · ${tk(d.installment_amount)} ${t(`debt.freq.${d.installment_frequency}`)}` : ""}
                {d.next_due_date ? ` · ${day(d.next_due_date)}` : ""}{d.is_overdue ? ` · ${t("lender.overdue", { amount: tk(d.overdue_amount) })}` : ""}</p>))}
          <p className="text-small text-bb-muted">{t("lender.declared_by_owner")}</p>
          <p className="flex gap-2 rounded-lg bg-bb-bg p-2 text-small font-semibold"><ShieldCheck aria-hidden className="mt-0.5 size-4 shrink-0" />{t("debt.cib")}</p>
        </Section>
      ) : null}
      </Group>
      <Group id="risks">
      {s.financing_request ? <WhatIfs a={s.financing_request.assessment} /> : null}
      {s.supplier_risk ? (
        <Section title={t("section.supplier_risk")} icon={Truck} tone="turmeric">
          {s.supplier_risk.suppliers.map((x: S) => (
            <div key={x.label} className="flex flex-col gap-1 text-small">
              <div className="flex justify-between"><span>{x.label}</span><span className="tabular">{num(x.share_pct)}%</span></div>
              <div className="h-2 rounded-full bg-bb-bg" aria-hidden><div className="h-2 rounded-full bg-bb-primary" style={{ width: `${Math.min(100, Number(x.share_pct))}%` }} /></div>
            </div>))}
          {s.supplier_risk.high_dependency ? <p className="font-semibold text-bb-warning">{t("supplier.high_dep", { pct: num(s.supplier_risk.top_share_pct) })}</p> : null}
          <p className="text-small text-bb-muted">{t(`lender.basis.${s.supplier_risk.basis}`)} · {t("lender.names_hidden")}</p>
          {s.supplier_risk.graph && s.supplier_risk.suppliers.length ? (
            <div className="flex flex-col gap-1">
              <p className="font-semibold">{t("graph.title")}</p>
              <div className="overflow-x-auto rounded-xl border-2 border-bb-border p-2" tabIndex={0} role="region"
                   aria-label={t("graph.title")}>
                <GraphView g={s.supplier_risk.graph as SupplyGraphData} selected={null} />
              </div>
              <p className="text-caption text-bb-muted">{t("graph.legend")} · {t("graph.not_network")}</p>
            </div>
          ) : null}
        </Section>
      ) : null}
      </Group>
      <Group id="news">
      {s.news_signals ? <NewsSection rows={s.news_signals} /> : null}
      {c.economy_context ? <Section title={t("eco.title")} icon={Globe} tone="teal"><EconomyFigures ctx={c.economy_context} /></Section> : null}
      </Group>
      <Group id="papers" two>
      {s.profile_summary ? (
        <Section title={t("section.profile_summary")} icon={Store} tone="teal">
          <KV rows={[[t("lender.name"), s.profile_summary.display_name], [t("lender.type"), t(`profile.type.${s.profile_summary.activity_type}`)],
                     [t("profile.category"), s.profile_summary.business_category],
                     [t("lender.location"), [s.profile_summary.upazila, s.profile_summary.district].filter(Boolean).join(", ")]]} />
        </Section>
      ) : null}
      {s.applicant_details ? (
        <Section title={t("section.applicant_details")} icon={IdCard} tone="plum">
          <p className="text-small font-semibold">{t("applicant.declared")}</p>
          <dl className="flex flex-col gap-2 break-words text-small">
            {(["full_legal_name", "date_of_birth", "nid_number", "address", "nominee_name", "nominee_relation",
              "trade_licence", "years_in_business"] as const).map((key) => (
              <div key={key}>
                <dt className="text-bb-muted">{t(`applicant.${key}`)}</dt>
                <dd>{s.applicant_details[key] == null ? "—" : key === "date_of_birth"
                  ? day(s.applicant_details[key]) : key === "years_in_business" ? num(s.applicant_details[key]) : String(s.applicant_details[key])}</dd>
              </div>
            ))}
          </dl>
        </Section>
      ) : null}
      {s.benchmark_proofs ? <BenchmarkSection b={s.benchmark_proofs} /> : null}
      {s.transaction_list ? (
        <Section title={t("section.transaction_list")} icon={NotebookText} tone="leaf">
          <div className="max-h-80 overflow-y-auto">
            <table className="w-full text-small">
              <tbody>{s.transaction_list.map((x: S, i: number) => (
                <tr key={i} className="border-t border-bb-border">
                  <td className="py-1">{day(x.value_date)}</td><td>{t(`txn.${x.txn_type}`)}{x.supplier ? ` · ${x.supplier}` : ""}</td>
                  <td className="tabular text-right">{tk(x.amount)}</td></tr>))}</tbody>
            </table>
          </div>
        </Section>
      ) : null}
        <Fingerprint c={c} />
      </Group>
    </>
  );
}

/** What the SHA-256 proves, and what it does not. */
function Fingerprint({ c }: { c: CaseFileT }) {
  const { t, day, num } = useFmt();
  const ok = c.consent.hash_verified;
  return (
    <Section title={t("case.fingerprint")} icon={FingerprintIcon} tone="sky">
      <p className={`flex gap-2 font-semibold ${ok ? "text-bb-success" : "text-bb-danger"}`}>
        {ok ? <ShieldCheck aria-hidden className="mt-0.5 size-5 shrink-0" /> : <XCircle aria-hidden className="mt-0.5 size-5 shrink-0" />}
        <span>{t(ok ? "lender.hash_ok" : "lender.hash_bad")}</span>
      </p>
      <p className="text-small">{t("lender.version", { n: num(c.consent.version) })} · {t("lender.shared_on", { date: day(c.consent.shared_at) })}</p>
      <p className="break-all font-mono text-caption">SHA-256 {c.consent.snapshot_sha256}</p>
      <p className="text-small text-bb-muted">{t("lender.hash_meaning")}</p>
    </Section>
  );
}

function ReviewPanel({ c, draft, onSaved }: { c: CaseFileT; draft: { text: string; n: number }; onSaved: () => void }) {
  const { t, day } = useFmt();
  const [note, setNote] = useState("");
  const [decision, setDecision] = useState<Decision>("refer");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [fields, setFields] = useState<FieldErrors>({});
  const rv = c.review;
  const [act, setAct] = useState<"ask" | "check" | "note" | "decide">("ask");
  const [checks, setChecks] = useState(c.checks);
  useEffect(() => { if (draft.n) setAct("ask"); }, [draft.n]);
  const cib = checks.find((k) => k.item === "cib");

  async function send(kind: string, body: Record<string, unknown>, reset: () => void) {
    setBusy(kind);
    setError(null);
    setFields({});
    try {
      await api(`/lender/cases/${c.consent.id}/events`, { method: "POST", body });
      reset();
      onSaved();
    } catch (err) {
      if (err instanceof ApiError && Object.keys(err.fields).length) setFields(err.fields);
      else setError(err);
    } finally {
      setBusy(null);
    }
  }
  const area = (id: string, value: string, set: (v: string) => void, label: string, hint?: string) => (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="font-semibold">{label}</label>
      {hint ? <span className="text-small text-bb-muted">{hint}</span> : null}
      <textarea id={id} rows={3} maxLength={1000} value={value} onChange={(e) => set(e.target.value)}
                className="rounded-lg border border-bb-border p-2" />
    </div>
  );
  return (
    <Card className="flex flex-col gap-4">
      <h2 className="font-semibold">{t("lender.review_panel")}</h2>
      {c.banner_key && rv?.decision ? (
        <StatusBanner tone="info" title={t("lender.decision_recorded", { decision: t(`decision.${rv.decision}`) })}>
          <p>{rv.decision_reason}</p><p className="mt-1 font-semibold">{t(c.banner_key)}</p>
        </StatusBanner>
      ) : null}
      <ErrorBanner error={error} />
      <p className="text-small">{t("lender.review_status")}: <span className="font-semibold">{rv ? t(`review.${rv.status}`) : "—"}</span></p>
      {c.meeting ? (
        <MeetingCard key={c.meeting.id + c.meeting.status} m={c.meeting} side="lender" open
                     onCancel={() => api(`/lender/cases/${c.consent.id}/meetings/${c.meeting!.id}/cancel`, { method: "POST" }).then(onSaved)} />
      ) : null}
      {rv?.decision === "proceed" && (!c.meeting || c.meeting.is_past || c.meeting.status === "declined" || c.meeting.status === "cancelled") ? (
        <MeetingOffer lastDay={c.consent.valid_until}
                      onOffer={(body) => api(`/lender/cases/${c.consent.id}/meetings`, { method: "POST", body }).then(onSaved)} />
      ) : null}
      <div role="group" aria-label={t("lender.review_panel")} className="grid grid-cols-4 gap-1 rounded-xl border-2 border-bb-iron bg-bb-bg p-1">
        {([["ask", MessageSquare], ["check", ListChecks], ["note", Lock], ["decide", FileCheck2]] as const).map(([k, Icon]) => (
          <button key={k} type="button" aria-pressed={act === k} onClick={() => setAct(k)}
                  className={`flex min-h-14 flex-col items-center justify-center gap-0.5 rounded-lg px-0.5 text-small font-semibold ${act === k ? "bg-bb-wall text-white" : "hover:bg-bb-primary-soft"}`}>
            <Icon aria-hidden className="size-4 shrink-0" />{t(`review.act.${k}`)}
          </button>
        ))}
      </div>
      {act === "ask" ? (
        <Talk key={draft.n} draft={draft.text} items={c.thread} side="lender" them={t("talk.owner")} open
              onSend={(body) => api(`/lender/cases/${c.consent.id}/events`, { method: "POST", body: { event_type: "info_request", body } }).then(onSaved)} />
      ) : null}
      {act === "check" ? <Checklist cid={c.consent.id} checks={checks} onChange={setChecks} /> : null}
      {act === "note" ? (
        <div className="flex flex-col gap-3">
          {area("note", note, setNote, t("lender.note"), t("lender.note_hint"))}
          <Button busy={busy === "note"} disabled={!note.trim()} icon={<Lock aria-hidden className="size-4" />}
                  onClick={() => void send("note", { event_type: "note", body: note }, () => setNote(""))}>{t("lender.add_note")}</Button>
        </div>
      ) : null}
      {act === "decide" ? (
        <div className="flex flex-col gap-3">
          {cib?.state !== "ok" ? (
            <button type="button" onClick={() => setAct("check")} className="flex gap-2 rounded-lg bg-tile-turmeric p-2.5 text-left text-small font-semibold">
              <AlertTriangle aria-hidden className="mt-0.5 size-4 shrink-0" />{t(cib?.state === "problem" ? "check.cib_problem" : "check.cib_open")}</button>
          ) : null}
          <p className="font-semibold">{t("lender.decision")}</p>
          <Chips label={t("lender.decision")} value={decision} onChange={setDecision}
                 options={(["proceed", "refer", "decline"] as Decision[]).map((d) => ({ value: d, label: t(`decision.${d}`) }))} />
          {area("reason", reason, setReason, t("lender.reason"), t("lender.reason_hint"))}
          {fields.body ? <p className="text-small text-bb-danger">{t(fields.body)}</p> : null}
          <Button busy={busy === "decision"} icon={<FileCheck2 aria-hidden className="size-4" />}
                  onClick={() => void send("decision", { event_type: "decision", decision, body: reason }, () => setReason(""))}>
            {t("lender.record_decision")}
          </Button>
          <p className="text-caption text-bb-muted">{t("lender.decision_banner")}</p>
        </div>
      ) : null}
      {rv?.events.some((e) => e.event_type !== "info_request") ? (
        <div className="flex flex-col gap-2 border-t border-bb-border pt-3 text-small lg:max-h-72 lg:overflow-y-auto">
          <p className="font-semibold">{t("lender.history")}</p>
          {[...rv.events].filter((e) => e.event_type !== "info_request").reverse().map((e) => (
            <p key={e.id}>
              <span className="text-bb-muted">{day(e.at)} · {e.officer} · {t(`lender.event.${e.event_type}`)}{e.visible_to_owner ? "" : ` (${t("lender.private")})`}:</span>{" "}
              {e.event_type === "decision" ? e.body.replace(/^(proceed|decline|refer)(?=:)/, (d) => t(`decision.${d}`)) : e.body}
            </p>
          ))}
        </div>
      ) : null}
    </Card>
  );
}

/** SCR-L03 Case file + review panel (FR-LEN-03..06). Reads the stored snapshot
 *  only; every read is logged and visible to the owner. */
export function CaseFile() {
  const { t, day } = useFmt();
  const { cid } = useParams();
  const [c, setC] = useState<CaseFileT | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [draft, setDraft] = useState({ text: "", n: 0 });

  const load = useCallback(() => {
    api<CaseFileT>(`/lender/cases/${cid}`).then(setC).catch(setError);
  }, [cid]);
  useEffect(load, [load]);

  const { me } = useAuth();
  const [printing, setPrinting] = useState(false);
  /** Reads the case again first: the newest checks, a logged read, and no paper once the owner has stopped sharing. */
  async function print() {
    try {
      const fresh = await api<CaseFileT>(`/lender/cases/${cid}`);
      flushSync(() => { setC(fresh); setPrinting(true); });
      window.addEventListener("afterprint", () => setPrinting(false), { once: true });
      window.print();
    } catch (err) {
      setC(null);
      setError(err);
    }
  }

  const blocked = error instanceof ApiError && error.status === 403;
  return (
    <LenderShell title={c?.snapshot.sections.profile_summary ? (c.snapshot.sections.profile_summary as S).display_name : t("lender.case_file")}
                 kind={(c?.snapshot.sections.profile_summary as S | undefined)?.activity_type}
                 line={c ? <>{c.snapshot.is_demo ? <><DemoBadge />{" "}</> : null}{t("case.line", { date: day(c.consent.shared_at), until: day(c.consent.valid_until) })}</> : undefined}>
      {blocked ? (
        <StatusBanner tone="danger" title={t((error as ApiError).messageKey)}>{t("lender.access_ended")}</StatusBanner>
      ) : <ErrorBanner error={error} />}
      {!c && !error ? <Loading /> : null}
      {c ? (
        <>
          {printing ? <CasePrint c={c} officer={me?.full_name ?? ""} /> : null}
          <Button variant="secondary" className="self-end" icon={<Printer aria-hidden className="size-5" />} onClick={() => void print()}>{t("print.button")}</Button>
          <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] gap-5 lg:grid-cols-[minmax(0,1fr)_350px]">
            <div className="flex min-w-0 flex-col gap-5">
              <Index places={placesOf(c.snapshot.sections as S)} />
              <CaseBrief c={c} />
              <Sections c={c} onWrite={(text) => {
                setDraft((d) => ({ text, n: d.n + 1 }));
                document.getElementById("review")?.scrollIntoView({ block: "start" });
              }} />
            </div>
            <div id="review" className="scroll-mt-20 lg:sticky lg:top-2 lg:max-h-[calc(100dvh-1rem)] lg:self-start lg:overflow-y-auto lg:pb-1 lg:pr-1"><ReviewPanel c={c} draft={draft} onSaved={load} /></div>
          </div>
        </>
      ) : null}
    </LenderShell>
  );
}
