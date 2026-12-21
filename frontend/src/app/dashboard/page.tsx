"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  BadgeCheck,
  Building2,
  Eye,
  EyeOff,
  Home,
  MessageSquare,
  Pencil,
  PlusCircle,
  Sparkles,
  Trash2,
  Upload,
} from "lucide-react";
import { VoiceListing } from "@/components/VoiceListing";
import { PropertyHistory } from "@/components/PropertyLifecycle";
import { RentalAvailabilityControl } from "@/components/VisitScheduling";
import { indiaDate } from "@/lib/visit-ui";
import { AvailabilityLabel } from "@/components/AvailabilityLabel";
import { RentalLocationPicker, type Point } from "@/components/LocalRentalMap";
import { EditPropertyModal } from "@/components/EditPropertyModal";
import { useAppContext } from "@/components/LanguageProvider";
import { OwnerPlansSection } from "@/components/OwnerPlansSection";
import { clientApiFetch, uploadMediaFile } from "@/lib/api";
import {
  AMENITY_KEYS,
  BHK_OPTIONS,
  rentalTypeLabel,
  FURNISHING_OPTIONS,
  RAYACHOTI_NEIGHBORHOODS,
  TARGET_TENANT_OPTIONS,
  formatINR,
} from "@/lib/rayachoti";
import type {
  BHKType,
  FurnishingType,
  OwnerPlan,
  OwnerPropertyStats,
  PropertyDetail,
  TargetTenant,
} from "@/lib/types";

declare global {
  interface Window {
    Razorpay?: new (options: Record<string, unknown>) => { open: () => void };
  }
}

export default function LandlordDashboardPage() {
  const { user, lang } = useAppContext();
  const tr = (en:string,te:string) => lang==="te"?te:en;
  const [listings, setListings] = useState<OwnerPropertyStats[]>([]);
  const [plans, setPlans] = useState<OwnerPlan[]>([]);
  const [loading, setLoading] = useState(false);
  const checkoutLock = useRef<symbol | null>(null);
  const [checkoutBusy, setCheckoutBusy] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [editingProperty, setEditingProperty] =
    useState<OwnerPropertyStats | null>(null);

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [expectedDate,setExpectedDate]=useState("");
  const [rentAmount, setRentAmount] = useState("");
  const [securityDeposit, setSecurityDeposit] = useState("");
  const [bhkType, setBhkType] = useState<BHKType | "">("");
  const [targetTenant, setTargetTenant] = useState<TargetTenant | "">("");
  const [furnishing, setFurnishing] =
    useState<FurnishingType | "">("");
  const [neighborhood, setNeighborhood] = useState("");
  const [landmark, setLandmark] = useState("");
  const [fullAddress, setFullAddress] = useState("");
  const [mapPoint,setMapPoint]=useState<Point|null>(null);
  const [amenities, setAmenities] = useState<Record<string, boolean>>({});
  const [uploadedImages, setUploadedImages] = useState<string[]>([]);
  const [uploadingMedia, setUploadingMedia] = useState(false);

  useEffect(()=>{
    const params=new URLSearchParams(window.location.search);
    if(params.has("report")){
      const locality=RAYACHOTI_NEIGHBORHOODS.find(a=>a.slug===params.get("neighborhood"));
      const type=params.get("kind") as BHKType;
      if(locality)setNeighborhood(locality.nameEn);
      if(BHK_OPTIONS.includes(type))setBhkType(type);
      setLandmark((params.get("landmark")||"").slice(0,160));
      setTitle("");setRentAmount("");setSecurityDeposit("");
    }
  },[]);
  const loadListings = useCallback(async () => {
    if (!user || (user.role !== "landlord" && user.role !== "admin")) return;
    setLoading(true);
    try {
      const [data, planData] = await Promise.all([
        clientApiFetch<OwnerPropertyStats[]>("/api/v1/properties/me/listings"),
        clientApiFetch<OwnerPlan[]>("/api/v1/payments/plans"),
      ]);
      setListings(data);
      setPlans(planData);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load listings.");
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    loadListings();
  }, [loadListings]);

  const handleImageUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    if (files.length === 0) return;
    if (uploadedImages.length + files.length > 5) {setError(tr("Free plan allows 5 photos.","ఉచిత ప్లాన్‌లో 5 ఫోటోలు మాత్రమే.")); e.target.value=""; return;}
    setUploadingMedia(true);
    setError(null);
    try {
      const urls: string[] = [];
      for (const file of files) {
        const publicUrl = await uploadMediaFile(file, "image");
        urls.push(publicUrl);
      }
      setUploadedImages((prev) => [...prev, ...urls]);
      setFeedback(`${urls.length} photo(s) uploaded.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Photo upload failed.");
    } finally {
      setUploadingMedia(false);
      e.target.value = "";
    }
  };

  const handleCreateProperty = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setFeedback(null);
    try {
      await clientApiFetch("/api/v1/properties", {
        method: "POST",
        body: JSON.stringify({
          title,
          description: description || null,
          available_from: expectedDate || null,
          rent_amount: Number(rentAmount),
          security_deposit: Number(securityDeposit),
          bhk_type: bhkType,
          target_tenant: targetTenant,
          furnishing,
          neighborhood,
          landmark: landmark || null,
          full_address: fullAddress,
          latitude: mapPoint?.lat ?? null, longitude: mapPoint?.lon ?? null,
          images: uploadedImages,
          amenities,
        }),
      });
      setTitle("");
      setDescription("");
      setRentAmount("");setSecurityDeposit("");setBhkType("");setTargetTenant("");setFurnishing("");setNeighborhood("");setAmenities({});
      setExpectedDate("");
      setLandmark("");
      setMapPoint(null);
      setFullAddress("");
      setUploadedImages([]);
      setFeedback(
        "Property published! You can edit it anytime or upgrade to Boost/Assisted."
      );
      await loadListings();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not publish listing."
      );
    }
  };

  const handleToggleActive = async (item: OwnerPropertyStats) => {
    setError(null);
    setFeedback(null);
    try {
      const updated = await clientApiFetch<PropertyDetail>(
        `/api/v1/properties/${item.id}`,
        {
          method: "PATCH",
          body: JSON.stringify({ is_active: !item.is_active }),
        }
      );
      setListings((prev) =>
        prev.map((row) =>
          row.id === updated.id
            ? { ...updated, inquiry_count: row.inquiry_count }
            : row
        )
      );
      setFeedback(
        updated.is_active
          ? `"${updated.title}" is now visible to tenants.`
          : `"${updated.title}" has been paused.`
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not update listing status."
      );
    }
  };

  const confirmAvailable = async (item: OwnerPropertyStats, renewFree = false) => {
    setError(null);
    try {
      await clientApiFetch(`/api/v1/properties/${item.id}/confirm-availability?renew_free=${renewFree}`,{method:"POST"});
      setFeedback(tr("Availability confirmed.", "అందుబాటు ధృవీకరించబడింది."));
      await loadListings();
    } catch(err) {setError(err instanceof Error ? err.message : "Unable to confirm availability.");}
  };
  const handlePropertySaved = (updated: PropertyDetail) => {
    setListings((prev) =>
      prev.map((row) =>
        row.id === updated.id
          ? { ...updated, inquiry_count: row.inquiry_count }
          : row
      )
    );
    setEditingProperty(null);
    setFeedback(`Saved changes for "${updated.title}".`);
  };

  const handleUpgradePlan = async (
    propertyId: string,
    plan: "Boost" | "Assisted"
  ) => {
    if (checkoutLock.current) return;
    const checkoutId = Symbol();
    checkoutLock.current = checkoutId;
    setCheckoutBusy(true);
    let checkoutOpened = false;
    let verifying = false;
    const release = () => {
      if (checkoutLock.current !== checkoutId) return;
      checkoutLock.current = null;
      setCheckoutBusy(false);
    };
    setError(null);
    setFeedback(null);
    try {
      const order = await clientApiFetch<{
        razorpay_order_id: string;
        razorpay_key_id: string | null;
        amount_paise: number;
        currency: string;
        mock_mode: boolean;
      }>("/api/v1/payments/create-order", {
        method: "POST",
        body: JSON.stringify({ property_id: propertyId, plan_purchased: plan }),
      });

      if (order.mock_mode) {
        await clientApiFetch("/api/v1/payments/verify", {
          method: "POST",
          body: JSON.stringify({
            razorpay_order_id: order.razorpay_order_id,
            razorpay_payment_id: `pay_mock_${Date.now()}`,
            razorpay_signature: "mock_signature_dev",
          }),
        });
        setFeedback(`Upgraded listing to ${plan} Plan (Dev Mock Mode).`);
        await loadListings();
        return;
      }

      if (!order.razorpay_key_id) {
        throw new Error("Razorpay is not configured on the server.");
      }
      if (!window.Razorpay) {
        await new Promise<void>((resolve, reject) => {
          const script = document.createElement("script");
          script.src = "https://checkout.razorpay.com/v1/checkout.js";
          script.async = true;
          const timer = window.setTimeout(() => {
            script.remove();
            reject(new Error("Razorpay Checkout timed out. Please try again."));
          }, 15000);
          script.onload = () => { window.clearTimeout(timer); resolve(); };
          script.onerror = () => {
            window.clearTimeout(timer);
            script.remove();
            reject(new Error("Unable to load Razorpay Checkout. Check your connection and try again."));
          };
          document.head.appendChild(script);
        });
      }
      if (!window.Razorpay) {
        throw new Error("Razorpay Checkout is unavailable. Please try again.");
      }

      const rzp = new window.Razorpay({
        key: order.razorpay_key_id,
        amount: order.amount_paise,
        currency: order.currency,
        name: "Bala Tech IT Solution",
        description: `Rayachoti Rentals — ${plan} Plan`,
        order_id: order.razorpay_order_id,
        modal: { ondismiss: () => { if (!verifying) release(); } },
        handler: async (resp: {
          razorpay_order_id: string;
          razorpay_payment_id: string;
          razorpay_signature: string;
        }) => {
          verifying = true;
          try {
            await clientApiFetch("/api/v1/payments/verify", {
              method: "POST",
              body: JSON.stringify(resp),
            });
            setFeedback(`Payment verified! ${plan} Plan is now active.`);
            await loadListings();
          } catch {
            setError(tr("Payment verification pending. Check your listing status or contact support before retrying.", "చెల్లింపు ధృవీకరణ పెండింగ్‌లో ఉంది. మళ్లీ ప్రయత్నించే ముందు మీ లిస్టింగ్ స్థితిని చూడండి లేదా సపోర్ట్‌ను సంప్రదించండి."));
          } finally {
            release();
          }
        },
      });
      rzp.open();
      checkoutOpened = true;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Plan upgrade failed.");
    } finally {
      if (!checkoutOpened) release();
    }
  };

  if (!user) {
    return (
      <div className="mx-auto max-w-lg rounded-3xl border border-slate-200 bg-white p-8 text-center shadow-card">
        <Building2 className="mx-auto h-10 w-10 text-brand-700" />
        <h1 className="mt-3 text-xl font-extrabold text-slate-900">
          {tr("Owner Dashboard","యజమాని డాష్‌బోర్డ్")}
        </h1>
        <p className="mt-2 text-sm text-slate-600">
          Sign in with a Property Owner account to publish or edit Rayachoti
          rentals, upload photos, and track tenant leads.
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-3">
          <Link
            href="/login"
            className="rounded-xl bg-brand-700 px-6 py-2.5 text-sm font-bold text-white hover:bg-brand-600"
          >
            {tr("Sign In","లాగిన్")}
          </Link>
          <Link
            href="/signup"
            className="rounded-full border border-slate-200 px-6 py-2.5 text-sm font-bold text-slate-700 hover:bg-stone-50"
          >
            {tr("Register as Owner","యజమానిగా నమోదు")}
          </Link>
        </div>
      </div>
    );
  }

  if (user.role !== "landlord" && user.role !== "admin") {
    return (
      <div className="mx-auto max-w-lg rounded-3xl border border-slate-200 bg-white p-8 text-center shadow-card">
        <h1 className="text-xl font-extrabold text-slate-900">
          {tr("Tenant View Active","అద్దెదారు వీక్షణ")}
        </h1>
        <p className="mt-2 text-sm text-slate-600">
          Property management and owner tools are only shown to Property Owner
          accounts.
        </p>
        <Link
          href="/"
          className="mt-6 inline-flex items-center justify-center rounded-xl bg-brand-700 px-6 py-2.5 text-sm font-bold text-white hover:bg-brand-600"
        >
          {tr("Browse Rayachoti Homes","రాయచోటి ఇళ్లు చూడండి")}
        </Link>
      </div>
    );
  }

  const totalViews = listings.reduce((acc, item) => acc + item.view_count, 0);
  const totalLeads = listings.reduce((acc, item) => acc + item.inquiry_count, 0);
  const verifiedCount = listings.filter((item) => item.is_verified).length;

  return (
    <div className="space-y-5 sm:space-y-8">
      <div className="rounded-3xl bg-gradient-to-r from-brand-900 via-brand-700 to-slate-900 p-4 text-white shadow-lg sm:p-8">
        <p className="text-xs font-bold uppercase tracking-wider text-brand-200">
          {user.role === "admin"
            ? "Bala Tech Admin Property Console"
            : "Bala Tech Owner Console"}
        </p>
        <h1 className="mt-1 break-words text-2xl font-extrabold tracking-tight sm:text-4xl">
          {tr("Welcome","స్వాగతం")}, {user.name}
        </h1>
        <p className="mt-1 text-sm text-brand-100">
          Publish properties, edit details and photos, monitor tenant leads, and
          upgrade visibility with Razorpay.
        </p>

        <div className="mt-5 grid grid-cols-2 gap-2 sm:gap-3 lg:grid-cols-4">
          <div className="rounded-2xl border border-white/15 bg-white/10 p-3 sm:p-4 backdrop-blur">
            <p className="text-xs text-brand-100">{tr("Managed Listings","నిర్వహించే లిస్టింగ్స్")}</p>
            <p className="mt-1 text-2xl font-extrabold">{listings.length}</p>
          </div>
          <div className="rounded-2xl border border-white/15 bg-white/10 p-3 sm:p-4 backdrop-blur">
            <p className="text-xs text-brand-100">{tr("Total Property Views","ప్రాపర్టీ వీక్షణలు")}</p>
            <p className="mt-1 text-2xl font-extrabold">{totalViews}</p>
          </div>
          <div className="rounded-2xl border border-white/15 bg-white/10 p-3 sm:p-4 backdrop-blur">
            <p className="text-xs text-brand-100">{tr("Tenant Leads","అద్దెదారుల విచారణలు")}</p>
            <p className="mt-1 text-2xl font-extrabold text-saffron-400">
              {totalLeads}
            </p>
          </div>
          <div className="rounded-2xl border border-white/15 bg-white/10 p-3 sm:p-4 backdrop-blur">
            <p className="text-xs text-brand-100">{tr("Field Verified","ఫీల్డ్ ధృవీకరణ")}</p>
            <p className="mt-1 text-2xl font-extrabold text-emerald-300">
              {verifiedCount}
            </p>
          </div>
        </div>
      </div>

      {feedback && (
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm font-medium text-emerald-800">
          {feedback}
        </div>
      )}
      {error && (
        <div className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm font-medium text-red-700">
          {error}
        </div>
      )}

      <nav aria-label="Owner tools" className="grid grid-cols-2 gap-2 lg:grid-cols-4">
        <a href="#my-listings" className="flex min-h-11 items-center justify-center rounded-xl border border-brand-700 bg-white px-2 text-center text-sm font-bold text-brand-700">{tr("My listings","నా లిస్టింగ్స్")}</a>
        <Link href="/market-intelligence" className="flex min-h-11 items-center justify-center rounded-xl border px-2 text-center text-sm font-bold text-emerald-800">{tr("Demand analytics","డిమాండ్ విశ్లేషణ")}</Link><Link href="/reports" className="flex min-h-11 items-center justify-center rounded-xl border px-2 text-center text-sm font-bold text-emerald-800">{tr("Community reports","సమాజ నివేదికలు")}</Link><a href="#post-property" className="flex min-h-11 items-center justify-center rounded-xl bg-brand-700 px-2 text-center text-sm font-bold text-white">{tr("Post property","ఇల్లు పోస్ట్ చేయండి")}</a>
      </nav>
      <div className="grid min-w-0 gap-5 lg:grid-cols-5 lg:gap-8">
        <form
          id="post-property"
          onSubmit={handleCreateProperty}
          className="min-w-0 scroll-mt-24 space-y-4 rounded-3xl border border-slate-200 bg-white p-4 sm:p-6 shadow-card lg:col-span-2"
        >
          <h2 className="flex items-center gap-2 text-base font-extrabold text-slate-900">
            <PlusCircle className="h-4 w-4 text-brand-600" />
            {tr("Post a New Property","కొత్త ఇల్లు పోస్ట్ చేయండి")}
          </h2>

          {user.role==="landlord"&&<VoiceListing onApply={d=>{
            if(d.title)setTitle(d.title);if(d.description)setDescription(d.description);if(d.rent_amount!==undefined)setRentAmount(String(d.rent_amount));if(d.security_deposit!==undefined)setSecurityDeposit(String(d.security_deposit));
            if(d.bhk_type)setBhkType(d.bhk_type);const area=RAYACHOTI_NEIGHBORHOODS.find(a=>a.slug===d.neighborhood_slug);if(area)setNeighborhood(area.nameEn);
            if(d.target_tenant)setTargetTenant(d.target_tenant);if(d.furnishing)setFurnishing(d.furnishing);if(d.amenities)setAmenities(old=>({...old,...d.amenities}));if(d.available_from&&d.available_from>=indiaDate())setExpectedDate(d.available_from);
            setFeedback(tr("Draft copied. Review, select missing details, and publish manually.","డ్రాఫ్ట్ కాపీ అయింది. వివరాలు తనిఖీ చేసి ప్రచురించండి."));
          }}/>}
          <label className="block text-sm font-semibold text-slate-700">{tr("Expected vacancy date (optional if available now)","ఇప్పుడే అందుబాటులో ఉంటే తేదీ అవసరం లేదు")}<input className="mt-1 block w-full min-w-0 rounded-xl border p-3" type="date" min={indiaDate()} value={expectedDate} onChange={e=>setExpectedDate(e.target.value)}/></label>
          <input
            type="text"
            required
            aria-label={tr("Property title","ఆస్తి శీర్షిక")}
              value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder={tr("Title (e.g. Spacious 2BHK near S.N. Colony Park)","శీర్షిక (ఉదా: ఎస్.ఎన్ కాలనీలో 2BHK)")}
            className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm focus:border-brand-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-brand-200"
          />

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <select
              required
              aria-label={tr("Locality","ప్రాంతం")}
              value={neighborhood}
              onChange={(e) => setNeighborhood(e.target.value)}
              className="w-full min-w-0 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm"
            >
              <option value="" disabled>{tr("Choose locality","ప్రాంతం ఎంచుకోండి")}</option>
              {RAYACHOTI_NEIGHBORHOODS.map((n) => (
                <option key={n.slug} value={n.nameEn}>
                  {lang === "te" ? n.nameTe : n.nameEn}
                </option>
              ))}
            </select>
            <select
              required
              aria-label={tr("Rental type","ఆస్తి రకం")}
              value={bhkType}
              onChange={(e) => setBhkType(e.target.value as BHKType)}
              className="w-full min-w-0 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm"
            >
              <option value="" disabled>{tr("Choose rental type","ఆస్తి రకం ఎంచుకోండి")}</option>
              {BHK_OPTIONS.map((b) => (
                <option key={b} value={b}>
                  {rentalTypeLabel(b, lang)}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <input
              type="number"
              required
              min={1}
              max={500000}
              aria-label={tr("Monthly rent","నెల అద్దె")}
              value={rentAmount}
              onChange={(e) => setRentAmount(e.target.value)}
              placeholder={tr("Monthly Rent (₹)","నెల అద్దె (₹)")}
              className="w-full min-w-0 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm"
            />
            <input
              type="number"
              required
              min={0}
              max={2000000}
              aria-label={tr("Security deposit","డిపాజిట్")}
              value={securityDeposit}
              onChange={(e) => setSecurityDeposit(e.target.value)}
              placeholder={tr("Deposit (₹)","డిపాజిట్ (₹)")}
              className="w-full min-w-0 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm"
            />
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <select
              required
              aria-label={tr("Tenant preference","అద్దెదారు ప్రాధాన్యత")}
              value={targetTenant}
              onChange={(e) => setTargetTenant(e.target.value as TargetTenant)}
              className="w-full min-w-0 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm"
            >
              <option value="" disabled>{tr("Choose tenant preference","అద్దెదారు ప్రాధాన్యత ఎంచుకోండి")}</option>
              {TARGET_TENANT_OPTIONS.map((tt) => (
                <option key={tt} value={tt}>
                  {tt}
                </option>
              ))}
            </select>
            <select
              required
              aria-label={tr("Furnishing","ఫర్నిషింగ్")}
              value={furnishing}
              onChange={(e) => setFurnishing(e.target.value as FurnishingType)}
              className="w-full min-w-0 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm"
            >
              <option value="" disabled>{tr("Choose furnishing","ఫర్నిషింగ్ ఎంచుకోండి")}</option>
              {FURNISHING_OPTIONS.map((f) => (
                <option key={f} value={f}>
                  {f}
                </option>
              ))}
            </select>
          </div>

          <input
            type="text"
            aria-label={tr("Nearby landmark","దగ్గరలోని గుర్తు")}
              value={landmark}
            onChange={(e) => setLandmark(e.target.value)}
            placeholder={tr("Nearby Landmark (e.g. Opp. Govt Hospital)","దగ్గరలోని గుర్తు (ఉదా: ప్రభుత్వ ఆసుపత్రి)")}
            className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
          />

          <textarea
            required
            rows={2}
            aria-label={tr("Private full address","పూర్తి ప్రైవేట్ చిరునామా")}
              value={fullAddress}
            onChange={(e) => setFullAddress(e.target.value)}
            placeholder={tr("Door No, Street, Colony, Rayachoti","ఇంటి నంబర్, వీధి, కాలనీ, రాయచోటి")}
            className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
          />
          <RentalLocationPicker point={mapPoint} onChange={setMapPoint}/>

          <textarea
            rows={2}
            aria-label={tr("Additional details","అదనపు వివరాలు")}
              value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder={tr("Additional details (floor, water timings, rules...)","అదనపు వివరాలు (అంతస్తు, నీటి సమయాలు, నియమాలు...)")}
            className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
          />

          <div className="space-y-1.5 rounded-2xl bg-canvas p-3.5">
            <p className="text-xs font-bold text-slate-700">{tr("Amenities","సౌకర్యాలు")}</p>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              {AMENITY_KEYS.map((item) => (
                <label
                  key={item.key}
                  className="inline-flex cursor-pointer items-center gap-2 text-xs text-slate-700"
                >
                  <input
                    type="checkbox"
                    checked={Boolean(amenities[item.key])}
                    onChange={(e) =>
                      setAmenities((prev) => ({
                        ...prev,
                        [item.key]: e.target.checked,
                      }))
                    }
                  />
                  {lang === "te" ? item.labelTe : item.labelEn}
                </label>
              ))}
            </div>
          </div>

          <div className="rounded-2xl border border-dashed border-stone-300 bg-canvas p-3.5">
            <label className="flex cursor-pointer items-center justify-center gap-2 text-xs font-bold text-brand-700">
              <Upload className="h-4 w-4" />
              {uploadingMedia
                ? "Uploading Photos..."
                : "Upload Property Photos"}
              <input
                type="file"
                multiple
                accept="image/jpeg,image/png,image/webp"
                onChange={handleImageUpload}
                className="hidden"
              />
            </label>
            {uploadedImages.length > 0 && (
              <div className="mt-3 grid grid-cols-3 gap-2">
                {uploadedImages.map((url) => (
                  <div key={url} className="relative overflow-hidden rounded-xl">
                    <img
                      src={url}
                      alt="Uploaded preview"
                      className="h-16 w-full object-cover"
                    />
                    <button
                      type="button"
                      onClick={() =>
                        setUploadedImages((prev) =>
                          prev.filter((item) => item !== url)
                        )
                      }
                      className="absolute right-1 top-1 rounded-full bg-slate-950/75 p-1 text-white"
                      title="Remove"
                    >
                      <Trash2 className="h-3 w-3" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          <button
            type="submit"
            className="w-full rounded-xl bg-brand-700 py-3 text-sm font-bold text-white shadow-sm transition hover:bg-brand-600"
          >
            Publish Free Listing
          </button>
        </form>

        <div id="my-listings" className="min-w-0 scroll-mt-24 space-y-4 lg:col-span-3">
          <h2 className="text-lg font-extrabold text-slate-900">
            {tr("Your Listings","మీ లిస్టింగ్స్")} ({listings.length})
          </h2>

          {loading ? (
            <div className="h-32 animate-pulse rounded-3xl bg-stone-200" />
          ) : listings.length === 0 ? (
            <div className="rounded-3xl border border-dashed border-stone-300 bg-white p-10 text-center text-sm text-slate-500">
              No properties posted yet. Use the listing form to publish your
              first listing.
            </div>
          ) : (
            listings.map((item) => {
              const planExpired = Boolean(item.plan_expires_at && Date.parse(item.plan_expires_at) <= Date.now());
              const stale = Boolean(item.availability_expires_at && Date.parse(item.availability_expires_at) <= Date.now());
              return (
              <div
                key={item.id}
                className={`min-w-0 rounded-3xl border bg-white p-4 sm:p-5 shadow-card transition ${
                  item.is_active
                    ? "border-slate-200"
                    : "border-slate-200 opacity-75"
                }`}
              >
                <div className="flex min-w-0 flex-col gap-3 xl:flex-row xl:items-start xl:justify-between">
                  <div className="flex min-w-0 gap-3">
                    <div className="relative h-20 w-20 sm:h-24 sm:w-28 shrink-0 overflow-hidden rounded-2xl bg-stone-100">
                      {item.images[0] ? (
                        <img
                          src={item.images[0]}
                          alt={item.title}
                          className="h-full w-full object-cover"
                        />
                      ) : (
                        <div className="flex h-full w-full items-center justify-center text-slate-400">
                          <Home className="h-6 w-6" />
                        </div>
                      )}
                      <span className="absolute bottom-1.5 right-1.5 rounded-full bg-slate-950/75 px-2 py-0.5 text-[10px] font-bold text-white">
                        {item.images.length} photos
                      </span>
                    </div>

                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                            item.plan_tier === "Assisted"
                              ? "bg-saffron-100 text-saffron-700"
                              : item.plan_tier === "Boost"
                                ? "bg-brand-50 text-brand-700"
                                : "bg-stone-100 text-slate-700"
                          }`}
                        >
                          {item.plan_tier} {planExpired ? tr("expired","గడువు ముగిసింది") : tr("Plan","ప్లాన్")}
                        </span>
                        {item.is_verified && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-bold text-emerald-700">
                            <BadgeCheck className="h-3.5 w-3.5" /> Verified
                          </span>
                        )}
                        {stale && <span className="rounded-full bg-amber-100 px-2 text-xs">{tr("Availability expired","అందుబాటు గడువు ముగిసింది")}</span>}
                        {!item.is_active && (
                          <span className="rounded-full bg-slate-200 px-2.5 py-0.5 text-[11px] font-bold text-slate-700">
                            {tr("Paused","ఆపబడింది")}
                          </span>
                        )}
                      </div>
                      <h3 className="mt-1.5 break-words [overflow-wrap:anywhere] text-base font-extrabold text-slate-900">
                        <Link
                          href={`/properties/${item.slug}`}
                          className="hover:text-brand-700"
                        >
                          {item.title}
                        </Link>
                      </h3>
                      <p className="mt-0.5 break-words [overflow-wrap:anywhere] text-xs font-medium text-slate-500">
                        {item.neighborhood} • {item.bhk_type} •{" "}
                        {formatINR(item.rent_amount)}/mo
                      </p>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 text-xs font-semibold text-slate-600">
                    <span className="inline-flex items-center gap-1 rounded-full bg-stone-100 px-3 py-1">
                      <Eye className="h-3.5 w-3.5" /> {item.view_count}
                    </span>
                    <span className="inline-flex items-center gap-1 rounded-full bg-brand-50 px-3 py-1 text-brand-700">
                      <MessageSquare className="h-3.5 w-3.5" />{" "}
                      {item.inquiry_count} leads
                    </span>
                  </div>
                </div>

                <div className="mt-3"><AvailabilityLabel property={item}/></div>
                <Link className="inline-flex min-h-11 items-center rounded-xl border px-3 text-sm font-semibold text-emerald-800" href={"/property-tools/"+item.id}>{tr("Property QR & tools","QR మరియు ఆస్తి సాధనాలు")}</Link><RentalAvailabilityControl key={item.id+":"+item.updated_at} property={item} onUpdated={()=>void loadListings()}/>
                <PropertyHistory key={"history:"+item.id+":"+item.updated_at} id={item.id}/>
                {user?.role==="landlord"&&<Link href="/visits" className="mt-3 inline-flex min-h-11 items-center rounded-xl bg-emerald-700 px-4 text-sm font-semibold text-white">{tr("Manage visits","సందర్శనలు నిర్వహించండి")}</Link>}
                <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-stone-100 pt-3.5">
                  <button
                    type="button"
                    onClick={() => setEditingProperty(item)}
                    className="inline-flex min-h-11 items-center gap-1.5 rounded-full border border-stone-300 bg-canvas px-4 py-2 text-xs font-bold text-slate-800 transition hover:border-brand-600 hover:bg-brand-50 hover:text-brand-700"
                  >
                    <Pencil className="h-3.5 w-3.5" />
                    {tr("Edit Details & Images","వివరాలు మరియు ఫోటోలు మార్చండి")}
                  </button>

                  <button
                    type="button"
                    disabled={!item.is_active && item.rental_status !== undefined && item.rental_status !== "available"}
                    onClick={() => handleToggleActive(item)}
                    className="inline-flex min-h-11 items-center gap-1.5 rounded-full border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-600 transition hover:bg-stone-100"
                  >
                    {item.is_active ? (
                      <>
                        <EyeOff className="h-3.5 w-3.5" /> {tr("Pause","తాత్కాలికంగా ఆపండి")}
                      </>
                    ) : (
                      <>
                        <Eye className="h-3.5 w-3.5" /> {tr("Reactivate","పునరుద్ధరించండి")}
                      </>
                    )}
                  </button>

                  <button type="button" className="rounded-xl border px-3 py-2 text-xs font-bold" disabled={Boolean(item.rental_status && item.rental_status !== "available")||item.availability_state==="upcoming"||Boolean(item.availability_state==="confirmation_pending"&&item.available_from)} onClick={() => confirmAvailable(item, planExpired && item.plan_tier !== "Free")}>{planExpired ? tr("Renew as Free","ఉచితంగా పునరుద్ధరించండి") : tr("Confirm available","అందుబాటులో ఉంది")}</button>
                  {(item.plan_tier === "Free" || planExpired) && (
                    <button
                      type="button"
                      onClick={() => handleUpgradePlan(item.id, "Boost")}
                      disabled={checkoutBusy}
                      className="disabled:opacity-50 inline-flex min-h-11 items-center gap-1.5 rounded-xl bg-brand-700 px-4 py-2 text-xs font-bold text-white transition hover:bg-brand-600"
                    >
                      <Sparkles className="h-3.5 w-3.5" />
                      Upgrade to Boost (₹299)
                    </button>
                  )}

                  {(item.plan_tier !== "Assisted" || planExpired) && (
                    <button
                      type="button"
                      onClick={() => handleUpgradePlan(item.id, "Assisted")}
                      disabled={checkoutBusy}
                      className="disabled:opacity-50 inline-flex min-h-11 items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-bold text-white transition hover:bg-emerald-700"
                    >
                      <BadgeCheck className="h-3.5 w-3.5" />
                      Upgrade to Assisted (₹999)
                    </button>
                  )}
                </div>
              </div>
            );})
          )}
        </div>
      </div>

      <OwnerPlansSection plans={plans} inDashboard />

      {editingProperty && (
        <EditPropertyModal
          property={editingProperty}
          onClose={() => setEditingProperty(null)}
          onSaved={handlePropertySaved}
        />
      )}
    </div>
  );
}
