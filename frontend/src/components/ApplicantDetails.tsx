import { Check, IdCard, Minus } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { api, ApiError, type FieldErrors } from "../api/client";
import type { ApplicantDetailsOut } from "../api/types";
import { toBanglaDigits } from "../lib/format";
import { useActiveProfile } from "../state/ActiveProfile";
import { IconTile } from "./Brand";
import { Button } from "./Button";
import { Card } from "./Card";
import { Field } from "./Field";
import { ErrorBanner, Loading } from "./PageShell";

type Draft = {
  full_legal_name: string; date_of_birth: string; nid_number: string; address: string;
  nominee_name: string; nominee_relation: string; trade_licence: string; years_in_business: string;
};
const empty: Draft = { full_legal_name: "", date_of_birth: "", nid_number: "", address: "",
  nominee_name: "", nominee_relation: "", trade_licence: "", years_in_business: "" };
const groups: (keyof Draft)[][] = [["full_legal_name", "date_of_birth", "nid_number"],
  ["address", "nominee_name", "nominee_relation"], ["trade_licence", "years_in_business"]];

/** Private fields are replacement-only: GET never returns their stored raw values. */
export function ApplicantDetails() {
  const p = useActiveProfile();
  const { t, i18n } = useTranslation();
  const [saved, setSaved] = useState<ApplicantDetailsOut | null>(null);
  const [draft, setDraft] = useState<Draft>(empty);
  const [step, setStep] = useState<number | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [fields, setFields] = useState<FieldErrors>({});
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState(false);

  useEffect(() => {
    let active = true;
    api<ApplicantDetailsOut>(`/profiles/${p.id}/applicant-details`)
      .then((data) => { if (active) setSaved(data); })
      .catch((err) => { if (active) setError(err); });
    return () => { active = false; };
  }, [p.id]);

  function edit() {
    const d = { ...empty };
    if (saved) {
      for (const key of ["full_legal_name", "address", "nominee_name", "nominee_relation", "trade_licence"] as const)
        d[key] = saved[key] ?? "";
      d.years_in_business = saved.years_in_business == null ? "" : String(saved.years_in_business);
    }
    setDraft(d); setStep(0); setFields({}); setNotice(false);
  }

  async function save() {
    setBusy(true); setError(null); setFields({});
    const body: Record<string, unknown> = {};
    for (const key of ["full_legal_name", "address", "nominee_name", "nominee_relation", "trade_licence"] as const)
      body[key] = draft[key].trim() || null;
    body.years_in_business = draft.years_in_business === "" ? null : Number(draft.years_in_business);
    if (draft.nid_number.trim()) body.nid_number = draft.nid_number.trim();
    if (draft.date_of_birth) body.date_of_birth = draft.date_of_birth;
    try {
      const data = await api<ApplicantDetailsOut>(`/profiles/${p.id}/applicant-details`, { method: "PUT", body });
      setSaved(data); setDraft({ ...empty }); setStep(null); setNotice(true);
    } catch (err) {
      if (err instanceof ApiError) {
        setFields(err.fields);
        const first = groups.findIndex((g) => g.some((key) => key in err.fields));
        if (first >= 0) setStep(first);
      }
      setError(err);
    } finally { setBusy(false); }
  }

  const n = (v: number) => (i18n.language === "bn" ? toBanglaDigits(String(v)) : String(v));
  const done = saved ? saved.completeness.completed : 0;
  const total = saved ? saved.completeness.total : 7;
  return (
    <Card className="flex flex-col gap-3">
      <div className="flex items-center gap-3">
        <IconTile icon={IdCard} tone="plum" />
        <h2 className="font-display text-card font-semibold">{t("applicant.title")}</h2>
      </div>
      {/* the owner reads this about themselves; the lender's case file says "declared by the owner" */}
      <p className="self-start rounded-lg bg-tile-turmeric px-2.5 py-1 text-small font-semibold text-tile-turmeric-ink">
        {t("applicant.declared_you")}
      </p>
      <p className="text-caption text-bb-muted">{t("applicant.privacy")}</p>
      <ErrorBanner error={error} />
      {!saved && !error ? <Loading /> : null}
      {saved ? <>
        <p id="applicant-completeness" className="text-small font-semibold">{t("applicant.completeness", {
          completed: n(saved.completeness.completed), total: n(saved.completeness.total),
        })}</p>
        <div role="progressbar" aria-labelledby="applicant-completeness" aria-valuemin={0} aria-valuemax={total}
             aria-valuenow={done} className="bb-hard-sm h-3.5 overflow-hidden rounded-full bg-bb-bg">
          <div className="h-full bg-bb-brass transition-[width] duration-300" style={{ width: `${(done * 100) / total}%` }} />
        </div>
        <ul className="grid gap-2 sm:grid-cols-2">
          {[{ label: t("applicant.nid_number"), value: saved.nid_masked },
            { label: t("applicant.date_of_birth"), value: saved.has_date_of_birth ? t("applicant.hidden") : null }].map((r) => (
            <li key={r.label} className="flex items-center gap-2.5 rounded-xl border-2 border-bb-border p-2.5 text-small">
              <span aria-hidden className={`flex size-7 shrink-0 items-center justify-center rounded-full ${
                r.value ? "bg-tile-leaf text-tile-leaf-ink" : "bg-bb-bg text-bb-muted"}`}>
                {r.value ? <Check className="size-4" strokeWidth={3} /> : <Minus className="size-4" />}
              </span>
              <span className="flex min-w-0 flex-col">
                <span className="text-bb-muted">{r.label}</span>
                <span className="tabular font-semibold">{r.value ?? t("applicant.not_added")}</span>
              </span>
            </li>
          ))}
        </ul>
        {notice ? <p role="status" className="text-small font-semibold text-bb-success">{t("applicant.saved")}</p> : null}
        {step == null ? <Button variant="secondary" onClick={edit}>{t("applicant.edit")}</Button> : <>
          {/* three small steps, drawn like the financing wizard's: done = tick, open = brass */}
          <ol aria-hidden className="flex items-center">
            {[0, 1, 2].map((i) => (
              <li key={i} className={`flex items-center ${i < 2 ? "flex-1" : ""}`}>
                <span className={`flex shrink-0 items-center justify-center rounded-full font-display font-semibold ${
                  i < step ? "bb-hard-sm size-8 bg-tile-leaf text-tile-leaf-ink"
                  : i === step ? "bb-hard-sm size-10 bg-bb-brass text-bb-iron"
                  : "size-8 border-2 border-bb-border bg-bb-surface text-bb-muted"}`}>
                  {i < step ? <Check className="size-4" strokeWidth={3} /> : n(i + 1)}
                </span>
                {i < 2 ? <span className={`mx-1 h-1 flex-1 rounded-full ${i < step ? "bg-tile-leaf-ink" : "bg-bb-border"}`} /> : null}
              </li>
            ))}
          </ol>
          <p className="font-semibold">{t("applicant.step", { n: step + 1 })}</p>
          <form autoComplete="off" onSubmit={(e) => { e.preventDefault(); void save(); }} className="flex flex-col gap-3" noValidate>
            {groups[step].map((key) => <Field key={key} label={t(`applicant.${key}`)}
              type={key === "date_of_birth" ? "date" : key === "nid_number" ? "password" : key === "years_in_business" ? "number" : "text"}
              inputMode={key === "nid_number" || key === "years_in_business" ? "numeric" : undefined}
              autoComplete="off" value={draft[key]} errorKey={fields[key]} min={key === "years_in_business" ? 0 : undefined}
              max={key === "years_in_business" ? 80 : undefined}
              maxLength={key === "address" ? 300 : key === "nid_number" ? 17 : key === "nominee_relation" ? 80 : key === "trade_licence" ? 100 : 120}
              hint={key === "nid_number" || key === "date_of_birth" ? t("applicant.keep_private") : key === "trade_licence" ? t("applicant.optional") : undefined}
              onChange={(e) => setDraft((d) => ({ ...d, [key]: e.target.value }))} />)}
            <div className="flex flex-wrap gap-3">
              {step > 0 ? <Button type="button" variant="secondary" onClick={() => setStep(step - 1)}>{t("applicant.back")}</Button> : null}
              {step < 2 ? <Button type="button" variant="secondary" onClick={() => setStep(step + 1)}>{t("applicant.continue")}</Button> : null}
              <Button type="submit" busy={busy}>{t("applicant.save")}</Button>
              <Button type="button" variant="secondary" disabled={busy} onClick={() => { setStep(null); setDraft({ ...empty }); setError(null); }}>{t("common.cancel")}</Button>
            </div>
          </form>
        </>}
      </> : null}
    </Card>
  );
}
