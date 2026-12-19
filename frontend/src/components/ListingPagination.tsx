"use client";
import Link from "next/link";
import { useAppContext } from "./LanguageProvider";
export function ListingPagination({ page, totalPages, path, query }: { page: number; totalPages: number; path: string; query: Record<string,string|string[]|undefined> }) {
  const {lang} = useAppContext();
  if (totalPages <= 1 && page <= 1) return null;
  function href(next: number) {
    const params = new URLSearchParams();
    for (const [key,value] of Object.entries(query)) {
      if (key !== "page" && value) for (const entry of Array.isArray(value) ? value : [value]) params.append(key, entry);
    }
    params.set("page", String(next));
    return path + "?" + params.toString() + "#listings-grid";
  }
  const label = lang === "te" ? "పేజీలు" : "Listing pages";
  return <nav aria-label={label} className="mt-5 flex flex-wrap items-center justify-center gap-3 text-sm">
    {page > 1 && <Link className="rounded-xl border bg-white px-4 py-3" href={href(Math.min(page-1,Math.max(1,totalPages)))}>{lang === "te" ? "మునుపటి" : "Previous"}</Link>}
    <span>{lang === "te" ? "పేజీ" : "Page"} {page} / {Math.max(totalPages,1)}</span>
    {page < totalPages && <Link className="rounded-xl border bg-white px-4 py-3" href={href(page+1)}>{lang === "te" ? "తదుపరి" : "Next"}</Link>}
  </nav>;
}
