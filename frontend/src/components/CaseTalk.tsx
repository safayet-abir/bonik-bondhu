import { Building2, CalendarCheck2, CalendarClock, CalendarX2, Plus, Send, Store, Video, X, type LucideIcon } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { ApiError, type FieldErrors } from "../api/client";
import type { Meeting, TalkMessage } from "../api/types";
import type { Lang } from "../i18n";
import { addDays, formatWhen, todayDhaka } from "../lib/dates";
import { IconTile, type Tone } from "./Brand";
import { Button } from "./Button";
import { ErrorBanner } from "./PageShell";

type Side = "owner" | "lender";
const MODE: Record<Meeting["mode"], LucideIcon> = { branch: Building2, business: Store, online: Video };
const box = "w-full rounded-lg border-2 border-bb-border bg-bb-surface p-2.5 focus:border-bb-wall";

/** Runs one request; keeps its field errors or its general error. */
function useSend() {
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [fields, setFields] = useState<FieldErrors>({});
  async function run(key: string, job: () => Promise<unknown>): Promise<boolean> {
    setBusy(key);
    setError(null);
    setFields({});
    try {
      await job();
      return true;
    } catch (err) {
      if (err instanceof ApiError && Object.keys(err.fields).length) setFields(err.fields);
      else setError(err);
      return false;
    } finally {
      setBusy(null);
    }
  }
  return { busy, error, fields, run };
}

/** The talk on one shared case. `them` = how the other side is called here. It ends when sharing ends. */
export function Talk({ items, side, them, open, draft = "", onSend }: {
  items: TalkMessage[]; side: Side; them: string; open: boolean; draft?: string; onSend: (body: string) => Promise<unknown>;
}) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language as Lang;
  const [body, setBody] = useState(draft);
  const list = useRef<HTMLOListElement>(null);
  useEffect(() => { list.current?.scrollTo(0, list.current.scrollHeight); }, [items.length]);  // the newest message is the one to read
  const { busy, error, fields, run } = useSend();
  return (
    <div className="flex flex-col gap-3">
      {items.length ? (
        <ol ref={list} aria-label={t("talk.title")} className="flex max-h-80 flex-col gap-2.5 overflow-y-auto pr-1" tabIndex={0}>
          {items.map((m, i) => {
            const mine = m.from === side;
            return (
              <li key={m.at + i} className={`flex max-w-[88%] flex-col ${mine ? "items-end self-end" : "self-start"}`}>
                <p className={`whitespace-pre-wrap break-words rounded-2xl px-3.5 py-2 ${mine ? "rounded-br-sm bg-bb-wall text-white" : "rounded-bl-sm bg-tile-turmeric text-bb-iron"}`}>{m.body}</p>
                <span className="mt-0.5 text-caption text-bb-muted">{mine ? t("talk.you") : m.name ?? them} · {formatWhen(m.at, lang)}</span>
              </li>
            );
          })}
        </ol>
      ) : <p className="text-small text-bb-muted">{t(`talk.empty_${side}`)}</p>}
      {open ? (
        <form className="flex flex-col gap-2" onSubmit={(e) => {
          e.preventDefault();
          void run("send", () => onSend(body)).then((ok) => { if (ok) setBody(""); });
        }}>
          <ErrorBanner error={error} />
          <label className="flex flex-col gap-1"><span className="font-semibold">{t(`talk.write_${side}`)}</span>
            <textarea rows={body.length > 80 ? 5 : 2} maxLength={1000} value={body} onChange={(e) => setBody(e.target.value)} className={box} /></label>
          {fields.body ? <p role="alert" className="text-small text-bb-danger">{t(fields.body)}</p> : null}
          <Button type="submit" busy={busy === "send"} disabled={!body.trim()} icon={<Send aria-hidden className="size-4" />}>{t(`talk.send_${side}`)}</Button>
        </form>
      ) : <p className="text-small text-bb-muted">{t("talk.closed")}</p>}
    </div>
  );
}

/** One meeting: the offer, the agreed time, or why it fell through. The owner answers; both can cancel. */
export function MeetingCard({ m, side, open, onAnswer, onCancel }: {
  m: Meeting; side: Side; open: boolean; onAnswer?: (slot: string | null, note: string) => Promise<unknown>; onCancel: () => Promise<unknown>;
}) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language as Lang;
  const [slot, setSlot] = useState<string | null>(null);
  const [other, setOther] = useState(false);
  const [note, setNote] = useState("");
  const { busy, error, fields, run } = useSend();
  const choosing = side === "owner" && open && m.status === "proposed" && onAnswer;
  const head: Record<Meeting["status"], { icon: LucideIcon; tone: Tone; text: string }> = {
    proposed: { icon: CalendarClock, tone: "turmeric", text: t(side === "owner" ? "meeting.offer_owner" : "meeting.offer_lender") },
    confirmed: { icon: CalendarCheck2, tone: "leaf", text: t(m.is_past ? "meeting.past" : "meeting.fixed") },
    declined: { icon: CalendarX2, tone: "chili", text: t(side === "owner" ? "meeting.declined_owner" : "meeting.declined_lender") },
    cancelled: { icon: CalendarX2, tone: "chili", text: t("meeting.cancelled") },
  };
  const h = head[m.status];
  const Mode = MODE[m.mode];
  const when = (iso: string) => formatWhen(iso, lang);
  return (
    <section aria-label={t("meeting.title")} className="flex flex-col gap-3 rounded-xl border-2 border-bb-iron p-3.5">
      <div className="flex items-center gap-3">
        <IconTile icon={h.icon} tone={h.tone} />
        <div className="min-w-0"><p className="font-display text-card font-semibold leading-snug">{h.text}</p>
          {m.chosen_slot && m.status === "confirmed" ? <p className="tabular font-semibold text-bb-success">{when(m.chosen_slot)}</p> : null}</div>
      </div>
      <p className="flex gap-2 text-small"><Mode aria-hidden className="mt-0.5 size-4 shrink-0" />
        <span className="min-w-0 break-words">{t(`meeting.mode.${m.mode}`)}
          {m.mode === "online" && m.place?.startsWith("https://") && m.status !== "cancelled"
            ? <>: <a href={m.place} target="_blank" rel="noopener noreferrer" className="break-all text-bb-primary underline">{m.place}</a></>
            : m.place ? `: ${m.place}` : ""}</span></p>
      {m.note ? <p className="text-small">{t("meeting.from_lender")}: {m.note}</p> : null}
      {m.owner_note ? <p className="text-small">{t("meeting.from_owner")}: {m.owner_note}</p> : null}
      <ErrorBanner error={error} />
      {m.status === "proposed" && !choosing ? (
        <ul className="flex flex-col gap-1 text-small">{m.slots.map((s) => <li key={s} className="tabular rounded-lg bg-bb-bg px-3 py-2">{when(s)}</li>)}</ul>
      ) : null}
      {choosing ? (
        <div className="flex flex-col gap-2">
          <div role="group" aria-label={t("meeting.pick")} className="flex flex-col gap-2">
            {m.slots.map((s) => (
              <button key={s} type="button" aria-pressed={!other && slot === s} disabled={new Date(s) < new Date()}
                      onClick={() => { setSlot(s); setOther(false); }}
                      className={`tabular min-h-12 rounded-lg border-2 px-3 text-left font-semibold disabled:opacity-50 ${!other && slot === s ? "border-bb-iron bg-bb-wall text-white" : "border-bb-border hover:border-bb-wall"}`}>{when(s)}</button>
            ))}
            <button type="button" aria-pressed={other} onClick={() => { setOther(true); setSlot(null); }}
                    className={`min-h-12 rounded-lg border-2 px-3 text-left ${other ? "border-bb-iron bg-tile-chili" : "border-bb-border hover:border-bb-wall"}`}>{t("meeting.none_suits")}</button>
          </div>
          {slot || other ? (
            <label className="flex flex-col gap-1 text-small"><span className="font-semibold">{t(other ? "meeting.when_can" : m.mode === "business" ? "meeting.your_address" : "meeting.say_more")}</span>
              <textarea rows={2} maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} className={box} /></label>
          ) : null}
          {Object.values(fields).map((k) => <p key={k} role="alert" className="text-small text-bb-danger">{t(k)}</p>)}
          <Button busy={busy === "answer"} disabled={!slot && !other} icon={<CalendarCheck2 aria-hidden className="size-4" />}
                  onClick={() => void run("answer", () => onAnswer(other ? null : slot, note))}>{t(other ? "meeting.ask_other" : "meeting.confirm")}</Button>
        </div>
      ) : null}
      {open && !choosing && (m.status === "proposed" || (m.status === "confirmed" && !m.is_past)) ? (
        <Button variant="secondary" busy={busy === "cancel"} icon={<X aria-hidden className="size-4" />} onClick={() => void run("cancel", onCancel)}>{t("meeting.cancel")}</Button>
      ) : null}
    </section>
  );
}

/** Lender: offer one to three times. Times are Bangladesh time; the server checks them. */
export function MeetingOffer({ lastDay, onOffer }: {
  lastDay: string; onOffer: (body: { mode: Meeting["mode"]; place: string | null; note: string | null; slots: string[] }) => Promise<unknown>;
}) {
  const { t } = useTranslation();
  const [mode, setMode] = useState<Meeting["mode"]>("branch");
  const [place, setPlace] = useState("");
  const [note, setNote] = useState("");
  const tomorrow = addDays(todayDhaka(), 1);
  const [slots, setSlots] = useState<string[]>([`${tomorrow}T11:00`]);
  const { busy, error, fields, run } = useSend();
  const err = (k: string) => Object.entries(fields).find(([f]) => f === k || f.startsWith(`${k}.`))?.[1];
  return (
    <form className="flex flex-col gap-3 rounded-xl border-2 border-bb-iron p-3.5" onSubmit={(e) => {
      e.preventDefault();
      void run("offer", () => onOffer({ mode, place: mode === "business" ? null : place, note: note || null, slots: slots.filter(Boolean) }));
    }}>
      <div className="flex items-center gap-3"><IconTile icon={CalendarClock} tone="turmeric" />
        <div><p className="font-display text-card font-semibold leading-snug">{t("meeting.arrange")}</p><p className="text-small text-bb-muted">{t("meeting.arrange_hint")}</p></div></div>
      <ErrorBanner error={error} />
      <div role="group" aria-label={t("meeting.where")} className="grid grid-cols-3 gap-1 rounded-xl border-2 border-bb-border p-1">
        {(Object.keys(MODE) as Meeting["mode"][]).map((k) => {
          const Icon = MODE[k];
          return (
            <button key={k} type="button" aria-pressed={mode === k} onClick={() => { setMode(k); setPlace(""); }}
                    className={`flex min-h-14 flex-col items-center justify-center gap-0.5 rounded-lg px-1 text-small font-semibold ${mode === k ? "bg-bb-wall text-white" : "hover:bg-bb-primary-soft"}`}>
              <Icon aria-hidden className="size-5" />{t(`meeting.short.${k}`)}</button>
          );
        })}
      </div>
      {mode !== "business" ? (
        <label className="flex flex-col gap-1"><span className="font-semibold">{t(mode === "online" ? "meeting.link" : "meeting.address")}</span>
          <input value={place} maxLength={300} inputMode={mode === "online" ? "url" : "text"} placeholder={mode === "online" ? "https://meet.google.com/…" : ""}
                 onChange={(e) => setPlace(e.target.value)} className={`${box} min-h-12`} />
          {err("place") ? <span role="alert" className="text-small text-bb-danger">{t(err("place")!)}</span> : null}</label>
      ) : <p className="text-small text-bb-muted">{t("meeting.business_hint")}</p>}
      <fieldset className="flex flex-col gap-2"><legend className="mb-1 font-semibold">{t("meeting.times")}</legend>
        {slots.map((s, i) => (
          <span key={i} className="flex items-center gap-2">
            <input type="datetime-local" aria-label={t("meeting.time_n", { n: i + 1 })} value={s} min={`${todayDhaka()}T00:00`} max={`${lastDay.slice(0, 10)}T23:59`}
                   onChange={(e) => setSlots(slots.map((x, n) => (n === i ? e.target.value : x)))} className={`${box} min-h-12 min-w-0 flex-1`} />
            {slots.length > 1 ? <button type="button" aria-label={t("meeting.remove_time")} onClick={() => setSlots(slots.filter((_, n) => n !== i))}
                                        className="flex size-12 shrink-0 items-center justify-center rounded-lg hover:bg-bb-bg"><X aria-hidden className="size-5" /></button> : null}
          </span>
        ))}
        {slots.length < 3 ? (
          <button type="button" onClick={() => setSlots([...slots, `${addDays(slots[slots.length - 1].slice(0, 10) || tomorrow, 1)}T11:00`])}
                  className="flex min-h-11 items-center gap-2 self-start font-semibold text-bb-primary underline"><Plus aria-hidden className="size-4" />{t("meeting.add_time")}</button>
        ) : null}
        {err("slots") ? <p role="alert" className="text-small text-bb-danger">{t(err("slots")!)}</p> : null}
      </fieldset>
      <label className="flex flex-col gap-1"><span className="font-semibold">{t("meeting.note")}</span>
        <input value={note} maxLength={300} onChange={(e) => setNote(e.target.value)} className={`${box} min-h-12`} /></label>
      <Button type="submit" busy={busy === "offer"} icon={<Send aria-hidden className="size-4" />}>{t("meeting.send_offer")}</Button>
    </form>
  );
}
