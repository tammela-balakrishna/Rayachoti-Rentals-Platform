import Link from "next/link";
import { notFound } from "next/navigation";
import type { Metadata } from "next";
const policies: Record<string, [string, ...[string,string][]]> = {
  "terms-and-conditions": [
    "Terms and Conditions",
    [
      "Eligibility and accounts",
      "Users must be at least 18 and legally competent to contract. Provide accurate information, protect credentials and report unauthorized access."
    ],
    [
      "Platform role",
      "BALA TECH IT SOLUTIONS operates Rayachoti Rentals as a digital property advertising and discovery platform. We publish listings and facilitate direct owner-to-tenant contact. We do not act on behalf of either party in negotiating or concluding rental agreements, manage properties, collect rent or security deposits, or charge brokerage or rental commissions. Owners and prospective tenants independently arrange inspections, documents, agreements, payments and possession. Optional paid advertising and listing assistance do not guarantee a tenant or rental agreement."
    ],
    [
      "Acceptable use",
      "Do not publish fraudulent listings, impersonate others, scrape personal information, harass users or upload unlawful content. We may restrict abusive accounts or listings, subject to applicable law."
    ],
    [
      "Payments and disputes",
      "Tenants may browse and contact owners without a platform fee. Owners may use the Free plan or purchase optional Boost or Assisted advertising services through Razorpay. Fees support hosting, domains, servers, databases, media storage, maintenance and platform development, and may include a commercial margin. They are not linked to the rental amount or completion of a rental transaction. Paid plans are governed by the service and refund policies. Indian law applies; competent courts and statutory consumer remedies remain available. Nothing excludes non-waivable rights."
    ]
  ],
  "privacy-policy": [
    "Privacy Policy",
    [
      "Information collected",
      "We process account names, phone numbers, optional email addresses, language preferences, authentication information, property details, uploaded media, inquiries, verification records and payment references. Technical logs may include IP addresses and request information."
    ],
    [
      "Purposes and sharing",
      "Information is used to operate accounts, property advertising, discovery, direct contact requests, listing verification, optional advertising fee payments, security and support. We do not process rent or rental deposits or administer tenancy agreements. Published property information and authorized owner contact details may be visible to prospective tenants. Service providers include Supabase, Cloudinary and Razorpay, and hosting providers used by the platform."
    ],
    [
      "Payments and security",
      "Razorpay processes checkout payment details for optional paid listing services only; the platform receives payment references and verification information. Do not send card numbers, PINs or OTPs to support. Access controls and encrypted connections are used where configured; no system is completely secure."
    ],
    [
      "Retention and rights",
      "Information is retained as needed for services, disputes, security and legal obligations. Request access, correction, erasure, withdrawal of consent or grievance resolution through the contact page, subject to applicable law. Withdrawal may affect services requiring the information."
    ]
  ],
  "refund-policy": [
    "Refund and Cancellation Policy",
    [
      "Paid listing services",
      "The Free plan has no listing fee. Boost (₹299) and Assisted (₹999) purchases are optional advertising and listing assistance fees, not brokerage, rental commissions, rent or security deposits. This refund policy applies only to fees paid to the platform; rental payments made directly between owners and tenants must be resolved between those parties, without limiting applicable statutory remedies. Contact support for cancellation before service delivery or if a service is not delivered as described."
    ],
    [
      "Refund requests",
      "Duplicate charges, successful debits without activation and undelivered services may qualify for refunds after verification. Completed services and change-of-mind requests are assessed according to the circumstances and applicable consumer rights."
    ],
    [
      "Processing",
      "Provide the order or payment reference and reason through the contact channel. Approved refunds are initiated through the original payment provider; bank processing times vary. Never share OTPs or card credentials."
    ]
  ],
  "service-policy": [
    "Pricing and Service Delivery Policy",
    [
      "Listing plans",
      "Free: ₹0 for 30 days, one active free listing and up to five photos. Boost: ₹299 for 30 days, priority advertising, up to 12 photos and one walkthrough video. Assisted: ₹999 for 45 days, enhanced advertising, up to 20 photos, one walkthrough video and listing assistance including field verification and photography. Browsing and direct owner contact are free. Paid fees support infrastructure, operations and development and may include profit; no rental commission is charged. Confirm current price, applicable taxes, features and duration at checkout."
    ],
    [
      "Digital delivery",
      "Paid listing benefits activate after server-side payment verification. Assisted field visits and photography are arranged separately subject to access and scheduling, solely to support listing accuracy and advertising. They do not constitute property management, title certification or negotiation of a rental transaction. No physical goods are shipped."
    ],
    [
      "Renewal and availability",
      "Plans are fixed-duration purchases, not automatic recurring subscriptions. Priority placement does not guarantee inquiries, occupancy or a particular search position. Report activation or delivery issues through support."
    ]
  ],
  "listing-policy": [
    "Property Listing Policy",
    [
      "Owner responsibilities",
      "The platform provides advertising space, not rental representation. List only properties you own or are authorized to advertise. Provide accurate rent, deposit, location, availability and photographs. Update unavailable properties promptly."
    ],
    [
      "Prohibited content",
      "No fraudulent, misleading, unlawful or discriminatory listings, unauthorized personal information or copyrighted media. Obtain permission before publishing identifiable people or private interiors."
    ],
    [
      "Verification and moderation",
      "Verification is limited to listing-related checks performed and is not certification of title, structural safety or legal compliance. Owners and tenants remain responsible for independent due diligence and rental arrangements. Listings may be reviewed, corrected or removed for violations."
    ]
  ],
  "disclaimer": [
    "Disclaimer",
    [
      "Independent transactions",
      "Rayachoti Rentals provides property advertising and discovery only. It is not a party to rental agreements and does not collect rent, deposits or rental brokerage. Inspect properties and verify ownership, authority, documents and rental terms before paying or signing. Do not transfer deposits solely on the basis of an online listing."
    ],
    [
      "Information and verification",
      "Listings are supplied by users and may change. Verification badges and paid promotion do not guarantee title, safety, availability or suitability."
    ],
    [
      "Legal rights",
      "The platform is not a substitute for independent legal or property advice. Nothing in this disclaimer limits liability or remedies that cannot lawfully be excluded."
    ]
  ],
  "cookie-policy": [
    "Cookie and Local Storage Policy",
    [
      "Essential browser storage",
      "The website uses browser local storage for language preferences and authentication session information, including rr_lang, rr_user, rr_access_token and rr_refresh_token."
    ],
    [
      "Third-party services",
      "Razorpay checkout for optional listing advertising fees and other embedded services may use their own cookies or storage. Their respective privacy notices explain those practices."
    ],
    [
      "Your choices",
      "Clear browser storage or sign out to remove local session information. Blocking essential storage may prevent account features from working."
    ]
  ],
  "contact": [
    "Contact and Grievance Redressal",
    [
      "Business operator",
      "Rayachoti Rentals, a property advertising and discovery platform operated by BALA TECH IT SOLUTIONS — Rayachoti, Annamayya District, Andhra Pradesh, India."
    ],
    [
      "Support and grievances",
      "Use the business contact details published on the official company website linked below. Include your account or listing reference, issue and requested resolution. Do not include passwords, OTPs or full payment credentials."
    ],
    [
      "Privacy and consumer requests",
      "Use the same channel for privacy requests, fraudulent or misleading listing reports, advertising fee payment disputes and escalation. Rental agreement, rent and deposit disputes between owners and tenants are not administered by the platform. Statutory complaint and consumer remedies remain available."
    ]
  ]
};
export function generateStaticParams(){return Object.keys(policies).map(policy=>({policy}));}
export async function generateMetadata({params}:{params:Promise<{policy:string}>}):Promise<Metadata>{const {policy}=await params;return {title:policies[policy]?.[0] ?? "Legal"};}
export default async function LegalPage({params}:{params:Promise<{policy:string}>}){const {policy}=await params;const entry=policies[policy];if(!entry)notFound();const [title,...sections]=entry;return <div className="mx-auto grid max-w-6xl gap-6 lg:grid-cols-[250px_1fr]"><aside className="self-start rounded-2xl border border-slate-200 bg-white p-5 lg:sticky lg:top-28"><p className="mb-4 font-bold text-brand-700">Legal & support</p><nav className="grid gap-1">{Object.entries(policies).map(([slug,[name]])=><Link key={slug} href={`/${slug}`} aria-current={slug===policy?"page":undefined} className={`rounded-lg px-3 py-2 text-sm ${slug===policy?"bg-brand-50 font-bold text-brand-700":"text-slate-600 hover:bg-slate-50"}`}>{name}</Link>)}</nav></aside><article className="overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-card"><header className="bg-brand-900 p-7 text-white sm:p-10"><p className="text-xs font-semibold uppercase tracking-widest text-brand-200">Rayachoti Rentals</p><h1 className="mt-3 text-3xl font-extrabold sm:text-4xl">{title}</h1><p className="mt-3 text-sm text-brand-100">BALA TECH IT SOLUTIONS</p></header><div className="space-y-7 p-7 sm:p-10">{sections.map(([heading,body])=><section key={heading}><h2 className="text-lg font-bold text-slate-900">{heading}</h2><p className="mt-2 text-sm leading-7 text-slate-700">{body}</p></section>)}<div className="border-t border-slate-200 pt-5 text-sm"><Link href="/contact" className="font-semibold text-brand-700 underline">Contact and grievances</Link><span className="mx-2">·</span><a href="https://balatech.tech" className="font-semibold text-brand-700 underline">Official company website</a></div></div></article></div>}
