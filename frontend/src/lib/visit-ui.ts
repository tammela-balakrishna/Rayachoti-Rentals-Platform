export type Slot = { id: string; property_id: string; starts_at: string; is_open: boolean; reserved: boolean };
export type Booking = { id: string; property_id: string; title: string | null; slug: string | null; starts_at: string; status: string; stored_status: string; tenant_name: string | null; ended: boolean };
export const visitButton = "inline-flex min-h-11 items-center justify-center rounded-xl bg-emerald-700 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-800 disabled:opacity-50 focus-visible:ring-2 focus-visible:ring-emerald-600";
export const visitOutline = "inline-flex min-h-11 items-center justify-center rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800 disabled:opacity-50 focus-visible:ring-2 focus-visible:ring-emerald-600";
export const visitInput = "min-h-11 w-full min-w-0 rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm";
export function indiaDate() { return new Date(Date.now()+19800000).toISOString().slice(0,10); }
const dateOptions: Intl.DateTimeFormatOptions = { timeZone:"Asia/Kolkata", weekday:"short", day:"numeric", month:"short", year:"numeric", hour:"numeric", minute:"2-digit" };
const dateFormatters = {
  en: new Intl.DateTimeFormat("en-IN", dateOptions),
  te: new Intl.DateTimeFormat("te-IN", dateOptions),
};
export function visitTime(value: string, lang: string) {
  return dateFormatters[lang === "te" ? "te" : "en"].format(new Date(value)) + " IST";
}

