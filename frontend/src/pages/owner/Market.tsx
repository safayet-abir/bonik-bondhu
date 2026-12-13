import { ArrowDown, ArrowUp, ExternalLink, Search, Store } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { api } from "../../api/client";
import type { MarketCrop, MarketItem, MarketPage, MarketPrice } from "../../api/types";
import { Card } from "../../components/Card";
import { EmptyState } from "../../components/EmptyState";
import { Field } from "../../components/Field";
import { ErrorBanner, Loading, PageShell } from "../../components/PageShell";
import { SelectField } from "../../components/SelectField";
import { StatusBanner } from "../../components/StatusBanner";
import type { Lang } from "../../i18n";
import { formatDate, todayDhaka } from "../../lib/dates";
import { formatAmount, formatNumber, formatTaka } from "../../lib/format";
import { useActiveProfile } from "../../state/ActiveProfile";
import { seasonTitle } from "./AddEntry";

const VEGETABLE = "43";
const FOODGRAINS = "26";
const name = (x: { name_bn: string; name_en: string }, lang: Lang) => (lang === "bn" ? x.name_bn : x.name_en);

function PriceCell({ kind, price }: { kind: "wholesale" | "retail"; price: MarketPrice | null }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language as Lang;
  const change = Number(price?.change_pct ?? 0);
  const Arrow = change > 0 ? ArrowUp : ArrowDown;
  return (
    <div className="flex flex-col">
      <span className="text-caption text-bb-muted">{t(`market.${kind}`)}</span>
      {price ? (
        <>
          <span className="tabular font-semibold">
            {formatTaka(price.low, lang)}{price.low === price.high ? "" : `–${formatAmount(price.high, lang)}`}
          </span>
          <span className="text-caption text-bb-muted">
            {t("market.per", { unit: lang === "bn" ? price.unit_bn : price.unit_en })}
          </span>
          {change !== 0 ? (
            <span className="flex items-center gap-1 text-caption">
              <Arrow aria-hidden className="size-4" />
              {t(change > 0 ? "market.up" : "market.down", { n: formatNumber(String(Math.abs(change)), lang) })}
            </span>
          ) : null}
        </>
      ) : <span className="text-small text-bb-muted">{t("market.none")}</span>}
    </div>
  );
}

function Row({ item }: { item: MarketItem }) {
  const { i18n } = useTranslation();
  return (
    <li className="flex flex-col gap-1 p-3">
      <span className="font-semibold">{name(item, i18n.language as Lang)}</span>
      <div className="grid grid-cols-2 gap-3">
        <PriceCell kind="wholesale" price={item.wholesale} />
        <PriceCell kind="retail" price={item.retail} />
      </div>
    </li>
  );
}

const List = ({ items }: { items: MarketItem[] }) => (
  <ul className="divide-y divide-bb-border rounded-xl bb-hard-sm bg-bb-surface">{items.map((i) => <Row key={i.id} item={i} />)}</ul>
);

/** The owner's own crop: its prices, and the plan's price next to them. Words only; no result changes. */
function Crop({ crop }: { crop: MarketCrop }) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language as Lang;
  const national = crop.items[0]?.scope === "national";
  return (
    <section className="flex flex-col gap-2">
      <h2 className="font-semibold">{t("market.my_crop", { crop: seasonTitle(crop, t) })}</h2>
      {crop.items.length === 0 ? <Card><p className="text-small">{t("market.crop_missing")}</p></Card> : null}
      {crop.plan ? (
        <StatusBanner tone={crop.plan.position === "above" ? "warning" : "info"} title={t(`market.plan.${crop.plan.position}`)}>
          {t("market.plan.detail", {
            mine: formatTaka(crop.plan.expected, lang),
            range: `${formatTaka(crop.plan.market_low, lang)}–${formatAmount(crop.plan.market_high, lang)}`,
          })}
        </StatusBanner>
      ) : null}
      {national ? <p className="text-small text-bb-muted">{t("market.crop_national")}</p> : null}
      {crop.items.length ? <List items={crop.items} /> : null}
    </section>
  );
}

/** Government market prices (SUG-77): the Department of Agricultural Marketing's list with its own date and place. */
export function Market() {
  const { t, i18n } = useTranslation();
  const lang = i18n.language as Lang;
  const p = useActiveProfile();
  const farm = p.activity_type === "crop_farm";
  const [district, setDistrict] = useState<string | null>(null); // null = the profile's own
  const [data, setData] = useState<MarketPage | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(true);
  const [group, setGroup] = useState(farm ? VEGETABLE : FOODGRAINS);
  const [find, setFind] = useState("");

  useEffect(() => {
    let live = true;
    setBusy(true);
    setError(null);
    api<MarketPage>(`/profiles/${p.id}/market-prices${district === null ? "" : `?district_id=${district}`}`)
      .then((d) => { if (live) setData(d); })
      .catch((e: unknown) => { if (live) { setData(null); setError(e); } })
      .finally(() => { if (live) setBusy(false); });
    return () => { live = false; };
  }, [p.id, district]);

  const words = find.normalize("NFC").trim().toLowerCase();
  const items = data?.items.filter((i) => (words
    ? `${i.name_bn} ${i.name_en}`.normalize("NFC").toLowerCase().includes(words)
    : group === "" || String(i.group_id) === group)) ?? [];
  const place = data?.districts.find((d) => d.id === data.district_id);

  return (
    <PageShell title={t("market.title")} back={`/p/${p.id}/${farm ? "home" : "more"}`}>
      <p className="text-small text-bb-muted">{t(farm ? "market.intro_farm" : "market.intro_shop")}</p>
      <ErrorBanner error={error} />
      {busy ? <Loading /> : null}
      {data && !busy ? (
        <>
          <SelectField label={t("market.district")} value={String(data.district_id)} onChange={setDistrict}
                       options={[{ value: "0", label: t("market.country") },
                                 ...data.districts.map((d) => ({ value: String(d.id), label: name(d, lang) }))]} />
          <StatusBanner tone="info" title={t("market.date", {
            date: formatDate(data.price_date, lang),
            place: data.scope === "district" && place ? name(place, lang) : t("market.country"),
          })}>
            {data.scope === "national" && place ? <p>{t("market.no_district_list", { place: name(place, lang) })}</p> : null}
            {data.price_date !== todayDhaka() ? <p>{t("market.not_today")}</p> : null}
            <p>{t("market.honest")}</p>
            <a href={data.source_url} target="_blank" rel="noreferrer"
               className="inline-flex min-h-12 items-center gap-1 text-bb-primary underline">
              {t("market.source")}<ExternalLink aria-hidden className="size-4" />
            </a>
          </StatusBanner>
          {data.crops.map((c) => <Crop key={c.season_id} crop={c} />)}
          <section className="flex flex-col gap-3">
            <h2 className="flex items-center gap-2 font-semibold"><Search aria-hidden className="size-5" />{t("market.all")}</h2>
            <Field label={t("market.find")} value={find} maxLength={40} hint={t("market.find_hint")}
                   onChange={(e) => setFind(e.target.value)} />
            {!words ? (
              <SelectField label={t("market.group")} value={group} onChange={setGroup}
                           options={[{ value: "", label: t("market.group_all") },
                                     ...data.groups.map((g) => ({ value: String(g.id), label: name(g, lang) }))]} />
            ) : null}
            {items.length ? <List items={items} />
              : <EmptyState icon={<Store className="size-10" />} message={t("market.empty")} />}
          </section>
        </>
      ) : null}
    </PageShell>
  );
}
