import type { MetadataRoute } from "next";
import { SITE_URL } from "@/lib/site";
export default function robots():MetadataRoute.Robots {
 return {rules:{userAgent:"*",allow:["/","/properties/","/rentals/rayachoti/","/affordability"],disallow:["/admin","/dashboard","/account","/auth/","/login","/signup","/forgot-password","/reset-password","/verify-email","/complete-profile","/migrate-account","/my-rentals","/saved","/compare","/notifications","/requirements","/reports","/visits","/visit-plan","/digest","/assistant","/property-tools","/market-intelligence","/p/","/offline.html"]},sitemap:SITE_URL+"/sitemap.xml"};
}
