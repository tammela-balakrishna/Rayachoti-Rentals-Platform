"use client";
import Link from "next/link";
import {useAppContext} from "./LanguageProvider";
import LegalActions from "./LegalActions";
import {policyArchive,POLICY_VERSION} from "@/lib/legal-archive";
export default function LegalPolicy({slug}:{slug:keyof typeof policyArchive[typeof POLICY_VERSION]["en"]}){
const {lang}=useAppContext();const policies=policyArchive[POLICY_VERSION][lang];const [title,...sections]=policies[slug];
return <div className="mx-auto grid max-w-6xl gap-6 lg:grid-cols-[250px_1fr]"><nav className="grid grid-cols-2 self-start gap-1 rounded-2xl border bg-white p-3 lg:grid-cols-1 lg:p-5">{Object.entries(policies).map(([key,value])=><Link key={key} href={"/"+key} aria-current={key===slug?"page":undefined} className="flex min-h-11 items-center rounded-lg p-2 text-sm hover:bg-brand-50">{value[0]}</Link>)}</nav><article className="rounded-3xl border bg-white min-w-0 p-4 sm:p-10 [overflow-wrap:anywhere]"><h1 className="text-2xl sm:text-3xl font-bold text-brand-900">{title}</h1><p className="my-3 text-sm text-slate-500">BALA TECH IT SOLUTIONS · {POLICY_VERSION} · 2026-12-17</p>{sections.map(([heading,body])=><section key={heading} className="my-6"><h2 className="font-bold">{heading}</h2><p className="mt-2 leading-7">{body}</p></section>)}<a className="underline" href="https://balatech.tech">BALA TECH IT SOLUTIONS</a><div className="mt-6"><LegalActions grievances={slug==="contact"}/></div></article></div>}
