import { CheckCheck, Hourglass, Inbox, KeyRound, ListChecks, Store, type LucideIcon } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { IconTile, Logo, Photo, PhotoCredit, TONES, type Tone } from "../../components/Brand";
import { PAIR } from "../../components/Frame";
import { LanguageSwitch } from "../../components/LanguageSwitch";
import { LoginForm } from "../auth/Login";

/** Sign-in for a bank, MFI or samity officer. The wall shows the desk that waits behind it: the same three trays,
 *  names only, no numbers that could look like data. Accounts are opened by the team (DEC-24), so there is no sign-up. */
export function LenderLogin() {
  const { t } = useTranslation();
  const trays: [LucideIcon, Tone, string][] = [
    [Inbox, "turmeric", t("desk.tray.you")], [Hourglass, "sky", t("desk.tray.owner")], [CheckCheck, "leaf", t("desk.tray.done")],
  ];
  const ways: [LucideIcon, Tone, string][] = [
    [KeyRound, "turmeric", t("logbank.way1")], [ListChecks, "leaf", t("logbank.way2")], [Store, "teal", t("logbank.way3")],
  ];
  return (
    <div className="flex min-h-dvh flex-col bg-bb-bg lg:grid lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
      <section aria-label={t("logbank.title")} className="relative isolate overflow-hidden bg-bb-wall text-white lg:sticky lg:top-0 lg:h-dvh">
        <span className="absolute inset-0 -z-10 flex">
          {PAIR.map((p) => <span key={p.photo} className="h-full flex-1"><Photo slug={p.photo} decorative drift /></span>)}
          <span className="absolute inset-0 bg-gradient-to-br from-bb-wall from-35% via-bb-wall/92 to-bb-wall-deep/75" />
        </span>
        <div className="mx-auto flex h-full max-w-2xl flex-col gap-6 px-5 py-5 lg:justify-between lg:p-10">
          <div className="flex items-center justify-between gap-3"><Logo to="/" /><span className="lg:hidden"><LanguageSwitch tone="wall" /></span></div>
          <div>
            <h1 className="max-w-[17ch] font-display text-[1.9rem] font-semibold leading-tight lg:text-[2.9rem]">{t("logbank.title")}</h1>
            <p className="mt-3 max-w-[46ch] text-[#e6efec]">{t("logbank.sub")}</p>
            {/* the desk behind the door: trays stacked like paper trays */}
            <ul aria-label={t("desk.title")} className="mt-7 hidden max-w-md flex-col sm:flex">
              {trays.map(([icon, tone, label], i) => (
                <li key={label} style={{ marginInlineStart: `${i * 1.75}rem` }}
                    className={`bb-hard flex items-center gap-3 rounded-xl px-4 py-3 ${i ? "-mt-1" : ""} ${TONES[tone]}`}>
                  <IconTile icon={icon} tone={tone} size="sm" /><span className="font-display text-card font-semibold">{label}</span>
                </li>
              ))}
            </ul>
          </div>
          <span className="hidden flex-col gap-0.5 text-[#c9d6d2] lg:flex">{PAIR.map((p) => <PhotoCredit key={p.photo} slug={p.photo} />)}</span>
        </div>
      </section>
      <main className="flex flex-col justify-center px-4 py-7 lg:px-10">
        <div className="mx-auto flex w-full max-w-md flex-col gap-5">
          <div className="hidden justify-end lg:flex"><LanguageSwitch /></div>
          <div className="bb-hard flex flex-col gap-4 rounded-2xl bg-bb-surface p-5 sm:p-6">
            <h2 className="font-display text-title font-semibold">{t("logbank.form")}</h2>
            <LoginForm />
          </div>
          <ul className="flex flex-col gap-3">
            {ways.map(([icon, tone, text]) => <li key={text} className="flex items-center gap-3"><IconTile icon={icon} tone={tone} size="sm" /><span>{text}</span></li>)}
          </ul>
          <p className="border-t border-bb-border pt-4 text-small text-bb-muted">{t("logbank.no_account")}</p>
          <p className="text-small"><Link to="/login" className="inline-flex min-h-11 items-center font-semibold text-bb-primary underline">{t("logbank.to_owner")}</Link></p>
        </div>
      </main>
    </div>
  );
}
