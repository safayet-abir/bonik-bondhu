import { AlertTriangle } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import type { Lang } from "../i18n";
import { formatDate } from "../lib/dates";
import { formatTaka } from "../lib/format";

export type CashCheck = { date: string; balance_after: string; paid: string; shortfall_vs_reserve: string | null };

const H = 240;
const PAD = { top: 28, right: 16, bottom: 30, left: 76 };

/** 1 / 2 / 5 × 10ⁿ steps, three or four of them. */
function ticks(lo: number, hi: number): number[] {
  const raw = (hi - lo || 1) / 3;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? raw;
  const out: number[] = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + 1; v += step) out.push(v);
  return out;
}

/** Cash left after each payment date in the careful case, against the minimum to keep. Every figure comes from the
 *  shared snapshot; a date below the line is red, carries an icon and is listed in the table underneath. */
export function CashLine({ startDate, startBalance, reserve, checks }: {
  startDate: string; startBalance: string; reserve: string; checks: CashCheck[];
}) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language as Lang;
  const box = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(640);
  const [hover, setHover] = useState<number | null>(null);
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(280, e.contentRect.width)));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const keep = Number(reserve);
  const pts = [{ date: startDate, v: Number(startBalance), raw: startBalance, paid: null as string | null },
               ...checks.map((c) => ({ date: c.date, v: Number(c.balance_after), raw: c.balance_after, paid: c.paid as string | null }))];
  const t0 = Date.parse(pts[0].date), t1 = Date.parse(pts[pts.length - 1].date);
  const lo = Math.min(0, keep, ...pts.map((p) => p.v)), hi = Math.max(keep, ...pts.map((p) => p.v)) * 1.08;
  const x = (d: string) => PAD.left + ((Date.parse(d) - t0) / (t1 - t0 || 1)) * (w - PAD.left - PAD.right);
  const y = (v: number) => PAD.top + ((hi - v) / (hi - lo || 1)) * (H - PAD.top - PAD.bottom);
  const tk = (v: string | number) => formatTaka(typeof v === "number" ? v.toFixed(2) : v, lang);
  const low = pts.reduce((m, p, i) => (i > 0 && p.v < pts[m].v ? i : m), 1);
  const short = (i: number) => i > 0 && pts[i].v < keep;
  const shown = hover ?? low;
  const p = pts[shown];
  const left = x(p.date) > w / 2;

  return (
    <div className="flex flex-col gap-2">
      <div ref={box} className="relative" onPointerLeave={() => setHover(null)}
           onPointerMove={(e) => {
             const px = e.clientX - e.currentTarget.getBoundingClientRect().left;
             setHover(pts.reduce((m, q, i) => (Math.abs(x(q.date) - px) < Math.abs(x(pts[m].date) - px) ? i : m), 0));
           }}>
        <svg width={w} height={H} role="img" aria-label={t("cash.aria", { n: checks.length, low: tk(pts[low].raw), date: formatDate(pts[low].date, lang) })}>
          {ticks(lo, hi).map((v) => (
            <g key={v}>
              <line x1={PAD.left} x2={w - PAD.right} y1={y(v)} y2={y(v)} stroke="var(--color-bb-border)" />
              <text x={PAD.left - 8} y={y(v) + 4} textAnchor="end" fontSize="12" fill="var(--color-bb-muted)" className="tabular">{tk(v)}</text>
            </g>
          ))}
          {/* below the minimum to keep */}
          <rect x={PAD.left} y={y(keep)} width={w - PAD.left - PAD.right} height={Math.max(0, y(lo) - y(keep))} fill="var(--color-bb-danger)" opacity="0.07" />
          <line x1={PAD.left} x2={w - PAD.right} y1={y(keep)} y2={y(keep)} stroke="var(--color-bb-danger)" strokeWidth="1.5" strokeDasharray="5 4" />
          <polyline fill="none" stroke="var(--color-bb-wall)" strokeWidth="2" strokeLinejoin="round"
                    points={pts.map((q) => `${x(q.date)},${y(q.v)}`).join(" ")} />
          <line x1={x(p.date)} x2={x(p.date)} y1={PAD.top - 6} y2={H - PAD.bottom} stroke="var(--color-bb-iron)" opacity="0.25" />
          {pts.map((q, i) => (
            <circle key={q.date + i} cx={x(q.date)} cy={y(q.v)} r={i === shown ? 6 : 4.5} stroke="var(--color-bb-surface)" strokeWidth="2"
                    fill={short(i) ? "var(--color-bb-danger)" : "var(--color-bb-wall)"} />
          ))}
          <text x={PAD.left} y={H - 8} fontSize="12" fill="var(--color-bb-muted)">{formatDate(pts[0].date, lang)}</text>
          <text x={w - PAD.right} y={H - 8} textAnchor="end" fontSize="12" fill="var(--color-bb-muted)">{formatDate(pts[pts.length - 1].date, lang)}</text>
        </svg>
        <div aria-hidden className="pointer-events-none absolute rounded-lg bg-bb-iron px-3 py-1.5 text-small text-white"
             style={{ top: 0, ...(left ? { right: w - x(p.date) + 10 } : { left: x(p.date) + 10 }) }}>
          <p className="tabular font-semibold">{tk(p.raw)}</p>
          <p className="text-caption text-[#d6ece8]">
            {formatDate(p.date, lang)} · {p.paid ? t("cash.after_paying", { amount: tk(p.paid) }) : t("cash.start")}
          </p>
        </div>
      </div>
      <p className="flex flex-wrap items-center gap-x-5 gap-y-1 text-small text-bb-muted">
        <span className="flex items-center gap-2"><span aria-hidden className="h-0.5 w-6 bg-bb-wall" />{t("cash.line")}</span>
        <span className="flex items-center gap-2">
          <span aria-hidden className="w-6 border-t-2 border-dashed border-bb-danger" />{t("cash.keep", { amount: tk(reserve) })}
        </span>
      </p>
      <details className="text-small">
        <summary className="inline-flex min-h-11 cursor-pointer items-center font-semibold text-bb-primary underline">{t("cash.table")}</summary>
        <table className="w-full">
          <thead className="text-left text-bb-muted"><tr>
            <th className="font-normal">{t("cash.date")}</th><th className="text-right font-normal">{t("cash.paid")}</th>
            <th className="text-right font-normal">{t("cash.left")}</th>
          </tr></thead>
          <tbody>
            {pts.slice(1).map((q, i) => (
              <tr key={q.date + i} className="border-t border-bb-border">
                <td className="py-1.5">{formatDate(q.date, lang)}</td>
                <td className="tabular text-right">{tk(q.paid ?? "0")}</td>
                <td className={`tabular text-right ${short(i + 1) ? "font-semibold text-bb-danger" : ""}`}>
                  {short(i + 1) ? <AlertTriangle aria-label={t("cash.below")} className="mr-1 inline size-4" /> : null}{tk(q.raw)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </div>
  );
}

/** Two amounts on one scale (asked / needed, cash after harvest / repayment): thin bars, the figure in words beside. */
export function PairBars({ rows }: { rows: { label: string; value: string; tone?: "wall" | "brass" }[] }) {
  const { i18n } = useTranslation();
  const max = Math.max(1, ...rows.map((r) => Number(r.value)));
  return (
    <dl className="flex flex-col gap-3">
      {rows.map((r) => (
        <div key={r.label}>
          <div className="flex items-baseline justify-between gap-4">
            <dt className="text-small text-bb-muted">{r.label}</dt>
            <dd className="tabular font-display text-card font-semibold">{formatTaka(r.value, i18n.language as Lang)}</dd>
          </div>
          <div aria-hidden className="mt-1 h-3 rounded-r bg-bb-bg">
            <div className={`h-3 rounded-r ${r.tone === "brass" ? "bg-bb-brass" : "bg-bb-wall"}`}
                 style={{ width: `${Math.max(0, (Number(r.value) / max) * 100)}%` }} />
          </div>
        </div>
      ))}
    </dl>
  );
}
