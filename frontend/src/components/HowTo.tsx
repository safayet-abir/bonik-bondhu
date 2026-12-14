import { ChevronDown, Play } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { IconTile } from "./Brand";

/** Clips for each owner page, most useful first (SUG-85). Made by e2e/make-howto.mjs; titles are howto.<clip>. */
const SHOP: Record<string, string[]> = {
  home: ["sale", "baki", "summary"],
  entries: ["sale", "baki", "photo", "fix"],
  photo: ["photo"],
  summary: ["summary"],
  suppliers: ["supplier"],
  "supply-graph": ["supplier"],
  debts: ["debt"],
  forecast: ["forecast"],
  financing: ["loan", "result"],
  assessment: ["result", "share"],
  sharing: ["share"],
  market: ["market"],
  advisor: ["ask"],
  more: ["sale", "baki", "photo", "fix", "summary", "forecast", "supplier", "debt", "loan", "result", "share", "market", "ask"],
};
const FARM: Record<string, string[]> = {
  ...SHOP,
  home: ["season", "cost", "harvest", "market"],
  seasons: ["season", "cost", "harvest"],
  entries: ["cost", "harvest", "photo", "fix"],
  financing: ["loan_farm", "result"],
  advisor: ["ask_farm"],
  more: ["season", "cost", "harvest", "market", "photo", "fix", "supplier", "debt", "loan_farm", "result", "share", "ask_farm"],
};

/** The clips for an owner page address such as /p/<id>/entries/new. */
export function clipsFor(pathname: string, farm: boolean): string[] {
  return (farm ? FARM : SHOP)[pathname.split("/")[3] ?? ""] ?? [];
}

/** Short silent clips at the bottom of a page: tap a title, the clip opens and plays. Nothing is downloaded before. */
export function HowTo({ clips }: { clips: string[] }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState<string | null>(null);
  if (clips.length === 0) return null;
  return (
    <section aria-labelledby="howto-title" className="flex flex-col gap-2">
      <h2 id="howto-title" className="font-display text-card font-semibold">{t("howto.title")}</h2>
      <ul className="divide-y divide-bb-border rounded-xl bb-hard-sm bg-bb-surface">
        {clips.map((c) => (
          <li key={c}>
            <button type="button" aria-expanded={open === c} onClick={() => setOpen(open === c ? null : c)}
                    className="flex min-h-16 w-full items-center gap-3 px-4 text-left font-semibold">
              <IconTile icon={Play} tone="chili" size="sm" />
              <span className="flex-1">{t(`howto.${c}`)}</span>
              <ChevronDown aria-hidden className={`size-5 shrink-0 text-bb-muted ${open === c ? "rotate-180" : ""}`} />
            </button>
            {open === c ? (
              <video src={`/howto/${c}.mp4`} poster={`/howto/${c}.webp`} aria-label={t(`howto.${c}`)}
                     autoPlay muted playsInline controls
                     onLoadStart={(e) => e.currentTarget.scrollIntoView({ block: "center" })}
                     className="mx-auto mb-4 block aspect-[9/16] h-[clamp(360px,calc(100dvh-160px),600px)] rounded-xl bb-hard-sm bg-bb-wall" />
            ) : null}
          </li>
        ))}
      </ul>
    </section>
  );
}
