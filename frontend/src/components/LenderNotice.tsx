import { CalendarCheck2, CalendarClock, ChevronRight, Landmark, MessageSquare, type LucideIcon } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { api } from "../api/client";
import type { ConsentList } from "../api/types";
import type { Lang } from "../i18n";
import { formatWhen } from "../lib/dates";
import { useActiveProfile } from "../state/ActiveProfile";
import { IconTile, type Tone } from "./Brand";

/** Owner's home: what a lender is waiting for, one line each. Nothing waiting (or no answer) → nothing shown. */
export function LenderNotice() {
  const { t, i18n } = useTranslation();
  const p = useActiveProfile();
  const [list, setList] = useState<ConsentList | null>(null);
  useEffect(() => {
    api<ConsentList>(`/profiles/${p.id}/consents`).then(setList).catch(() => setList(null));
  }, [p.id]);
  const rows = (list?.items ?? []).flatMap((c): { id: string; icon: LucideIcon; tone: Tone; text: string }[] => {
    const org = c.lender_organization.name;
    if (c.status === "requested") return [{ id: c.id, icon: Landmark, tone: "sky", text: t("notice.request", { org }) }];
    if (c.status !== "approved" || c.is_expired) return [];
    if (c.meeting?.status === "proposed") return [{ id: c.id, icon: CalendarClock, tone: "turmeric", text: t("notice.meeting", { org }) }];
    if (c.open_info_requests) return [{ id: c.id, icon: MessageSquare, tone: "turmeric", text: t("notice.asked", { org }) }];
    if (c.meeting?.status === "confirmed" && !c.meeting.is_past && c.meeting.at)
      return [{ id: c.id, icon: CalendarCheck2, tone: "leaf", text: t("notice.fixed", { org, when: formatWhen(c.meeting.at, i18n.language as Lang) }) }];
    return [];
  });
  if (!rows.length) return null;
  return (
    <ul aria-label={t("notice.title")} className="flex flex-col gap-2">
      {rows.map((r) => (
        <li key={r.id}>
          <Link to={`/p/${p.id}/sharing`} className="bb-hard-sm flex min-h-14 items-center gap-3 rounded-xl bg-bb-surface p-3 font-semibold active:translate-x-px active:translate-y-px">
            <IconTile icon={r.icon} tone={r.tone} size="sm" /><span className="min-w-0 flex-1">{r.text}</span><ChevronRight aria-hidden className="size-5 shrink-0 text-bb-muted" />
          </Link>
        </li>
      ))}
    </ul>
  );
}
