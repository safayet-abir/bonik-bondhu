import { CheckCircle2, KeyRound, MessageSquare, Send, ShieldCheck } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";

import { api, ApiError, type FieldErrors } from "../../api/client";
import type { Benchmark, SectionKey } from "../../api/types";
import { IconTile } from "../../components/Brand";
import { Button } from "../../components/Button";
import { Card } from "../../components/Card";
import { Field } from "../../components/Field";
import { ErrorBanner } from "../../components/PageShell";
import { StatusBanner } from "../../components/StatusBanner";
import { normalizeDigits } from "../../lib/format";
import { SECTION_ORDER } from "../../lib/sharing";
import { LenderShell } from "./LenderShell";

const DEFAULT: SectionKey[] = ["profile_summary", "money_summary", "financing_request", "obligations", "supplier_risk"];

/** SCR-L02 Request access (FR-CON-01). The reply is the same whether or not
 *  the code exists, so codes cannot be probed. */
export function RequestAccess() {
  const { t } = useTranslation();
  const [code, setCode] = useState("");
  const [sections, setSections] = useState<SectionKey[]>(DEFAULT);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  const [fields, setFields] = useState<FieldErrors>({});
  const [error, setError] = useState<unknown>(null);

  const [sales, setSales] = useState("");
  const [weeks, setWeeks] = useState("");
  const [overdue, setOverdue] = useState(false);

  const toggle = (s: SectionKey) =>
    setSections((cur) => (cur.includes(s) ? cur.filter((x) => x !== s) : SECTION_ORDER.filter((k) => [...cur, s].includes(k))));
  // F6: the questions travel with the request; the benchmark section is added only when there are questions.
  const benchmarks: Benchmark[] = [
    ...(sales.trim() ? [{ kind: "avg_weekly_sales_at_least" as const, value: normalizeDigits(sales) }] : []),
    ...(weeks.trim() ? [{ kind: "weeks_recorded_at_least" as const, value: normalizeDigits(weeks) }] : []),
    ...(overdue ? [{ kind: "no_overdue_debt" as const, value: null }] : []),
  ];
  const benchError = Object.entries(fields).find(([k]) => k.startsWith("benchmarks"))?.[1];

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setFields({});
    try {
      await api("/lender/access-requests", {
        method: "POST", body: {
          share_code: code, message: message || null, benchmarks,
          requested_sections: benchmarks.length ? [...sections, "benchmark_proofs"] : sections,
        },
      });
      setSent(true);
      setCode("");
    } catch (err) {
      if (err instanceof ApiError && Object.keys(err.fields).length) setFields(err.fields);
      else setError(err);
    } finally {
      setBusy(false);
    }
  }

  return (
    <LenderShell title={t("lender.request_access")} line={t("ask.line")}>
      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_340px]">
      <ol aria-label={t("ask.steps")} className="flex flex-col gap-4 lg:order-last">
        {([[KeyRound, "turmeric"], [ShieldCheck, "leaf"], [MessageSquare, "sky"]] as const).map(([icon, tone], i) => (
          <li key={tone} className="flex gap-3"><IconTile icon={icon} tone={tone} />
            <span><span className="block font-display text-card font-semibold leading-snug">{t(`ask.step${i + 1}`)}</span>
              <span className="text-small text-bb-muted">{t(`ask.step${i + 1}_line`)}</span></span></li>
        ))}
      </ol>
      <Card className="flex flex-col gap-4">
        {sent ? (
          <StatusBanner tone="info" title={t("lender.request_sent_if_valid")}>
            <CheckCircle2 aria-hidden className="inline size-4" /> {t("lender.request_next")}
          </StatusBanner>
        ) : null}
        <ErrorBanner error={error} />
        <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
          <Field label={t("lender.share_code")} value={code} maxLength={20} hint={t("lender.share_code_hint")}
                 onChange={(e) => { setCode(e.target.value); setSent(false); }} errorKey={fields.share_code} />
          <fieldset className="flex flex-col gap-1">
            <legend className="mb-1 font-semibold">{t("lender.sections")}</legend>
            {SECTION_ORDER.filter((s) => s !== "benchmark_proofs").map((s) => (
              <label key={s} className="flex min-h-12 items-center gap-3">
                <input type="checkbox" className="size-5 accent-bb-primary" checked={sections.includes(s)} onChange={() => toggle(s)} />
                <span>{t(`section.${s}`)}</span>
              </label>
            ))}
            {fields.requested_sections ? <p className="text-small text-bb-danger">{t(fields.requested_sections)}</p> : null}
          </fieldset>
          <fieldset className="flex flex-col gap-3 rounded-lg border border-bb-border p-3">
            <legend className="px-1 font-semibold">{t("benchmark.ask_title")}</legend>
            <p className="text-small text-bb-muted">{t("benchmark.ask_hint")}</p>
            <Field label={t("benchmark.q_sales")} value={sales} inputMode="decimal" maxLength={18}
                   hint={t("benchmark.sales_basis")} onChange={(e) => setSales(e.target.value)} />
            <Field label={t("benchmark.q_weeks")} value={weeks} inputMode="numeric" maxLength={2}
                   onChange={(e) => setWeeks(e.target.value)} />
            <label className="flex min-h-12 items-center gap-3">
              <input type="checkbox" className="size-5 accent-bb-primary" checked={overdue} onChange={(e) => setOverdue(e.target.checked)} />
              <span>{t("benchmark.q_overdue")}</span>
            </label>
            {benchError ? <p role="alert" className="text-small text-bb-danger">{t(benchError)}</p> : null}
          </fieldset>
          <div className="flex flex-col gap-1">
            <label htmlFor="msg" className="font-semibold">{t("lender.message")}</label>
            <textarea id="msg" value={message} maxLength={500} rows={3} onChange={(e) => setMessage(e.target.value)}
                      className="rounded-lg border border-bb-border p-3" />
          </div>
          <Button type="submit" busy={busy} disabled={!code.trim() || sections.length === 0}
                  icon={<Send aria-hidden className="size-5" />}>{t("lender.send_request")}</Button>
        </form>
      </Card>
      </div>
    </LenderShell>
  );
}
