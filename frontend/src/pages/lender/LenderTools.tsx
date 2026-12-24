/* eslint-disable @typescript-eslint/no-explicit-any -- the snapshot is a stored JSON document (bb-report-v1) */
import { AlertTriangle, Check, CheckCircle2, CircleHelp, MessageSquare, RotateCcw } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { api, ApiError, type FieldErrors } from "../../api/client";
import type { CaseCheck, CaseFile } from "../../api/types";
import { CashLine, PairBars, type CashCheck } from "../../components/CashLine";
import { Button } from "../../components/Button";
import { Chips } from "../../components/Chips";
import { ErrorBanner } from "../../components/PageShell";
import type { Lang } from "../../i18n";
import { formatDate } from "../../lib/dates";
import { formatNumber, formatTaka, normalizeDigits } from "../../lib/format";

type S = Record<string, any>;
type Freq = "weekly" | "monthly";
type Result = {
  kind: "shop_due_dates" | "crop_harvest"; fits: boolean | null; total: string; installments: { due_date: string; amount: string }[];
  checks?: CashCheck[]; first_shortfall?: { date: string; shortfall_vs_reserve: string } | null; start_balance?: string; reserve?: string;
  min_balance_after_payment?: string; beyond_window?: number; window_end?: string;
  available_at_due_date?: string; repayment_due?: string; surplus_or_shortfall?: string; loan_cover_price_per_unit?: string | null; due_date?: string;
};
const plain = (v: string | null | undefined) => (v ?? "0").replace(/\.00$/, "");
const field = "min-h-12 w-full rounded-lg border-2 border-bb-border bg-bb-surface px-3 tabular focus:border-bb-wall";

/** "On my terms": the lender changes amount, cost, number, rhythm and first date, and sees the owner's cash on those
 *  terms. The server works it out from the shared copy; nothing is saved and the owner's check stays as it was. */
export function TermsTrial({ c, onWrite }: { c: CaseFile; onWrite: (text: string) => void }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language as Lang;
  const fr = c.snapshot.sections.financing_request as S;
  const prop = fr.proposal as S, a = fr.assessment as S, base = (a.base_result ?? {}) as S;
  const farm = base.kind === "crop_harvest";
  const own = {
    amount: plain(fr.requested_amount), interest: plain(prop.total_interest_fees), n: Number(prop.installment_count ?? 1),
    freq: (prop.frequency ?? "weekly") as Freq, first: String(prop.first_due_date ?? ""),
  };
  const [v, setV] = useState(own);
  const [res, setRes] = useState<Result | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [fields, setFields] = useState<FieldErrors>({});
  const turn = useRef(0);
  const same = JSON.stringify(v) === JSON.stringify(own);
  const body = JSON.stringify({
    amount: normalizeDigits(v.amount), interest_fees: normalizeDigits(v.interest) || "0", installments: v.n, frequency: v.freq, first_due_date: farm ? null : v.first || null,
  });
  useEffect(() => {
    const mine = ++turn.current; // a slow early answer never replaces a later one
    const wait = setTimeout(() => {
      api<Result>(`/lender/cases/${c.consent.id}/try-terms`, { method: "POST", body: JSON.parse(body) })
        .then((r) => { if (mine === turn.current) { setRes(r); setFields({}); setError(null); } })
        .catch((err) => {
          if (mine !== turn.current) return;
          setRes(null);
          if (err instanceof ApiError && Object.keys(err.fields).length) { setFields(err.fields); setError(null); } else setError(err);
        });
    }, 300);
    return () => clearTimeout(wait);
  }, [body, c.consent.id]);

  const tk = (x: string) => formatTaka(x, lang), day = (x: string) => formatDate(x.slice(0, 10), lang), num = (x: number) => formatNumber(String(x), lang);
  const max = v.freq === "weekly" ? 26 : 12;
  const look = res === null ? null
    : res.fits === false ? { Icon: AlertTriangle, cls: "text-bb-danger", text: farm
      ? t("terms.farm_short", { amount: tk(String(res.surplus_or_shortfall).replace("-", "")) })
      : t("terms.short", { date: day(res.first_shortfall!.date), amount: tk(res.first_shortfall!.shortfall_vs_reserve) }) }
    : res.fits === null ? { Icon: CircleHelp, cls: "text-bb-warning", text: t("terms.unknown", { n: num(res.beyond_window ?? 0), date: day(res.window_end!) }) }
    : { Icon: CheckCircle2, cls: "text-bb-success", text: farm ? t("terms.farm_ok", { amount: tk(res.surplus_or_shortfall!) }) : t("terms.ok", { amount: tk(res.min_balance_after_payment!) }) };
  const each = res?.installments[0]?.amount;

  return (
    <div className="grid gap-5 xl:grid-cols-[260px_minmax(0,1fr)]">
      <div className="flex flex-col gap-3">
        <label className="flex flex-col gap-1"><span className="font-semibold">{t("terms.amount")}</span>
          <input className={field} inputMode="decimal" value={v.amount} maxLength={18} onChange={(e) => setV({ ...v, amount: e.target.value })} />
          {fields.amount ? <span role="alert" className="text-small text-bb-danger">{t(fields.amount)}</span> : null}</label>
        <label className="flex flex-col gap-1"><span className="font-semibold">{t("terms.interest")}</span>
          <input className={field} inputMode="decimal" value={v.interest} maxLength={18} onChange={(e) => setV({ ...v, interest: e.target.value })} />
          {fields.interest_fees ? <span role="alert" className="text-small text-bb-danger">{t(fields.interest_fees)}</span> : null}</label>
        {farm ? <p className="text-small text-bb-muted">{t("terms.farm_date", { date: day(base.due_date) })}</p> : (
          <>
            <label className="flex flex-col"><span className="flex justify-between font-semibold"><span>{t("terms.count")}</span><span className="tabular">{num(v.n)}</span></span>
              <input type="range" className="bb-range" min={1} max={Math.max(max, v.n)} value={v.n} onChange={(e) => setV({ ...v, n: Number(e.target.value) })} /></label>
            <Chips label={t("terms.rhythm")} value={v.freq} onChange={(freq: Freq) => setV({ ...v, freq, n: freq === "monthly" ? Math.min(v.n, 3) : v.n })}
                   options={(["weekly", "monthly"] as Freq[]).map((f) => ({ value: f, label: t(`debt.freq.${f}`) }))} />
            <label className="flex flex-col gap-1"><span className="font-semibold">{t("terms.first")}</span>
              <input type="date" className={field} value={v.first} min={a.as_of_date} max={base.horizon_end} onChange={(e) => setV({ ...v, first: e.target.value })} />
              {fields.first_due_date ? <span role="alert" className="text-small text-bb-danger">{t(fields.first_due_date)}</span> : null}</label>
          </>
        )}
        <Button variant="secondary" disabled={same} icon={<RotateCcw aria-hidden className="size-4" />} onClick={() => setV(own)}>{t("terms.reset")}</Button>
      </div>
      <div className="flex min-w-0 flex-col gap-3" aria-live="polite">
        <ErrorBanner error={error} />
        {look ? <p className="flex gap-2.5 font-display text-card font-semibold leading-snug"><look.Icon aria-hidden className={`mt-0.5 size-6 shrink-0 ${look.cls}`} /><span>{look.text}</span></p> : null}
        {res && res.kind === "shop_due_dates" ? (
          <>
            <p className="text-small text-bb-muted">{t("terms.each", { n: num(v.n), freq: t(`debt.freq.${v.freq}`), each: tk(each ?? "0"), total: tk(res.total) })}</p>
            {res.checks?.length ? <CashLine startDate={a.as_of_date} startBalance={res.start_balance!} reserve={res.reserve!} checks={res.checks} /> : null}
            <p className="text-small">{t("terms.compare", { own: tk(base.min_balance_after_payment), mine: tk(res.min_balance_after_payment!) })}</p>
          </>
        ) : null}
        {res && res.kind === "crop_harvest" ? (
          <>
            <PairBars rows={[{ label: t("asm.available_at_due"), value: res.available_at_due_date! }, { label: t("lender.repayment"), value: res.repayment_due!, tone: "brass" }]} />
            {res.loan_cover_price_per_unit ? <p className="text-small">{t("terms.farm_price", { own: tk(base.loan_cover_price_per_unit), mine: tk(res.loan_cover_price_per_unit) })}</p> : null}
          </>
        ) : null}
        <p className="text-small text-bb-muted">{t("terms.note")}</p>
        {res && !same ? (
          <Button variant="secondary" className="self-start" icon={<MessageSquare aria-hidden className="size-4" />}
                  onClick={() => onWrite(farm ? t("terms.message_farm", { total: tk(res.total), date: day(res.due_date!) })
                    : t("terms.message", { n: num(v.n), freq: t(`debt.freq.${v.freq}`), each: tk(each ?? "0"), date: day(v.first) }))}>{t("terms.write")}</Button>
        ) : null}
      </div>
    </div>
  );
}

/** The lender's private checklist: what a person must look at outside the app. Only this organisation sees it. */
export function Checklist({ cid, checks, onChange }: { cid: string; checks: CaseCheck[]; onChange: (c: CaseCheck[]) => void }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language as Lang;
  const [busy, setBusy] = useState<string | null>(null);
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [error, setError] = useState<unknown>(null);
  const last = useRef<Promise<void>>(Promise.resolve());
  const done = checks.filter((k) => k.state).length;
  /** One save after the other: every answer is the whole list, so a late one would undo a newer tick. */
  function put(item: string, state: CaseCheck["state"], note: string | null) {
    last.current = last.current.then(() => save(item, state, note));
  }
  async function save(item: string, state: CaseCheck["state"], note: string | null) {
    setBusy(item);
    setError(null);
    try {
      onChange(await api<CaseCheck[]>(`/lender/cases/${cid}/checks/${item}`, { method: "PUT", body: { state, note } }));
    } catch (err) {
      setError(err);
    } finally {
      setBusy(null);
    }
  }
  return (
    <div className="flex flex-col gap-2">
      <p className="text-small text-bb-muted">{t("check.private")} · <span className="font-semibold text-bb-text">{t("check.count", { done: formatNumber(String(done), lang), all: formatNumber(String(checks.length), lang) })}</span></p>
      <ErrorBanner error={error} />
      <ul className="flex flex-col">
        {checks.map((k) => {
          const note = notes[k.item] ?? k.note ?? "";
          return (
            <li key={k.item} className="flex flex-col gap-1.5 border-t border-bb-border py-2.5 first:border-0">
              <span className="font-semibold">{t(`check.${k.item}`)}</span>
              <span role="group" aria-label={t(`check.${k.item}`)} className="grid grid-cols-2 gap-2">
                {([["ok", Check, "bg-bb-success"], ["problem", AlertTriangle, "bg-bb-danger"]] as const).map(([s, Icon, on]) => (
                  <button key={s} type="button" aria-pressed={k.state === s} aria-busy={busy === k.item}
                          onClick={() => put(k.item, k.state === s ? null : s, note || null)}
                          className={`flex min-h-11 items-center justify-center gap-1.5 rounded-lg border-2 text-small font-semibold aria-busy:opacity-60 ${k.state === s ? `border-bb-iron text-white ${on}` : "border-bb-border hover:border-bb-wall"}`}>
                    <Icon aria-hidden className="size-4" />{t(`check.state.${s}`)}</button>
                ))}
              </span>
              {k.state ? (
                <>
                  <input aria-label={t("check.note", { item: t(`check.${k.item}`) })} placeholder={t("check.note_hint")} value={note} maxLength={300}
                         onChange={(e) => setNotes({ ...notes, [k.item]: e.target.value })}
                         onBlur={() => { if ((note.trim() || null) !== k.note) put(k.item, k.state, note || null); }}
                         className="min-h-11 rounded-lg border border-bb-border px-2.5 text-small" />
                  <span className="text-caption text-bb-muted">{k.officer} · {k.at ? formatDate(k.at.slice(0, 10), lang) : ""}</span>
                </>
              ) : null}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
