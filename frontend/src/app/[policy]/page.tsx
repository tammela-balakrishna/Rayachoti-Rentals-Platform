import {notFound} from "next/navigation";
import {policyArchive,POLICY_VERSION} from "@/lib/legal-archive";
import LegalPolicy from "@/components/LegalPolicy";
const policies=policyArchive[POLICY_VERSION].en;
type Slug=keyof typeof policies;
export function generateStaticParams(){return Object.keys(policies).map(policy=>({policy}));}
export async function generateMetadata({params}:{params:Promise<{policy:string}>}){const {policy}=await params;return {title:policies[policy as Slug]?.[0]??"Legal"};}
export default async function Page({params}:{params:Promise<{policy:string}>}){const {policy}=await params;if(!Object.prototype.hasOwnProperty.call(policies,policy))notFound();return <LegalPolicy slug={policy as Slug}/>;}
