import type { MetadataRoute } from "next";
import {RAYACHOTI_NEIGHBORHOODS} from "@/lib/rayachoti";
import {SITE_URL} from "@/lib/site";
import {fetchPropertiesSSR} from "@/lib/api";
export const dynamic="force-dynamic";
export default async function sitemap():Promise<MetadataRoute.Sitemap>{
 const entries:MetadataRoute.Sitemap=[{url:SITE_URL,changeFrequency:"daily"},{url:SITE_URL+"/affordability",changeFrequency:"monthly"},...RAYACHOTI_NEIGHBORHOODS.map(area=>({url:SITE_URL+"/rentals/rayachoti/"+area.slug,changeFrequency:"daily" as const}))];
 // Bounded public inventory discovery; never index private, inactive or unconfirmed listings.
 const first=await fetchPropertiesSSR({page:"1"});
 if(first.apiOffline||first.invalidFilters)return entries;
 const more=await Promise.all(Array.from({length:Math.max(0,Math.min(first.data.total_pages||1,5)-1)},(_,i)=>fetchPropertiesSSR({page:String(i+2)})));
 const seen=new Set<string>();for(const result of [first,...more]){
  if(result.apiOffline||result.invalidFilters)continue;
  for(const p of result.data.items||[])if(p.is_active&&(!p.availability_state||p.availability_state==="available_now")&&typeof p.slug==="string"&&p.slug&&!seen.has(p.slug)){seen.add(p.slug);entries.push({url:SITE_URL+"/properties/"+encodeURIComponent(p.slug),changeFrequency:"daily"});}
 }
 return entries;
}
