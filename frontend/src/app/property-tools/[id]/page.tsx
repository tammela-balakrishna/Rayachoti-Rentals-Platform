"use client";
import {useParams} from "next/navigation";
import Link from "next/link";
import {useAppContext} from "@/components/LanguageProvider";
import {PropertyPassport} from "@/components/PropertyPassport";
import {PropertyQR} from "@/components/PropertyQR";
export default function PropertyTools(){const {id}=useParams<{id:string}>();const {user,lang}=useAppContext();const t=(a:string,b:string)=>lang==="te"?b:a;if(!user||!["landlord","admin"].includes(user.role))return <p>{t("Owner sign-in required.","యజమాని లాగిన్ అవసరం.")} <Link href={"/login?next="+encodeURIComponent("/property-tools/"+id)} className="underline">Login</Link></p>;return <div className="mx-auto max-w-3xl space-y-4"><Link href="/dashboard" className="underline">{t("Back to dashboard","డాష్‌బోర్డ్")}</Link><h1 className="text-2xl font-extrabold">{t("Property tools","ఆస్తి సాధనాలు")}</h1><PropertyQR id={id}/><PropertyPassport id={id} manage/></div>;}
