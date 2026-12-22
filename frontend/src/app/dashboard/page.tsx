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
  ArrowLeft, ArrowRight, CalendarDays, Wallet, Mic, QrCode, RefreshCw,
} from "lucide-react";
import { clearListingDraft, readListingDraft, saveListingDraft } from "@/lib/listing-draft";
import { listingCompleteness } from "@/lib/rental-estimate";
import { RentalImage } from "@/components/RentalImage";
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
  const {user}=useAppContext();
  return <OwnerDashboard key={user?.id || "guest"}/>;
}
function OwnerDashboard() {
  const { user, lang } = useAppContext();
  const tr = useCallback((en:string,te:string) => lang==="te"?te:en,[lang]);
  const [listings, setListings] = useState<OwnerPropertyStats[]>([]);
  const [plans, setPlans] = useState<OwnerPlan[]>([]);
  const [loading, setLoading] = useState(false);
  const [listingsReady, setListingsReady] = useState(false);
  const [publishing, setPublishing] = useState(false);
  const [listingStep,setListingStep]=useState(0);
  const [section,setSection]=useState<"home"|"create"|"properties"|"plans">("home");
  const listingForm=useRef<HTMLFormElement>(null);
  const [listingQuery,setListingQuery]=useState("");
  const [listingStatus,setListingStatus]=useState("all");
  const publishLock = useRef(false);
  const freePlan = plans.find(plan=>plan.tier==="Free");
  const boostPlan = plans.find(plan=>plan.tier==="Boost");
  const assistedPlan = plans.find(plan=>plan.tier==="Assisted");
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

  const [draftReady,setDraftReady]=useState(false);
  const [draftSaved,setDraftSaved]=useState(false);
  const [restoredDraft,setRestoredDraft]=useState(false);
  const [uploadProgress,setUploadProgress]=useState({done:0,total:0});
  const draftUser=user&&(user.role==="landlord"||user.role==="admin")?user.id:null;
  function resetDraft(){
    if(draftUser)clearListingDraft(draftUser);
    setTitle("");setDescription("");setExpectedDate("");setRentAmount("");setSecurityDeposit("");setBhkType("");setTargetTenant("");setFurnishing("");setNeighborhood("");setLandmark("");setFullAddress("");setMapPoint(null);setAmenities({});setUploadedImages([]);setListingStep(0);setRestoredDraft(false);
  }
  function moveImage(index:number,direction:number){
    setUploadedImages(old=>{const copy=[...old],next=index+direction;if(next<0||next>=old.length)return old;[copy[index],copy[next]]=[copy[next],copy[index]];return copy;});
  }
  useEffect(()=>{
    if(!draftUser)return;
    const draft=readListingDraft(draftUser);
    if(draft){
      setTitle(draft.title);setDescription(draft.description);setExpectedDate(draft.expectedDate>=indiaDate()?draft.expectedDate:"");setRentAmount(draft.rentAmount);setSecurityDeposit(draft.securityDeposit);setBhkType(draft.bhkType);setTargetTenant(draft.targetTenant);setFurnishing(draft.furnishing);setNeighborhood(draft.neighborhood);setLandmark(draft.landmark);setAmenities(draft.amenities);setUploadedImages(draft.uploadedImages);setListingStep(draft.listingStep);setRestoredDraft(true);setDraftReady(true);if(new URLSearchParams(window.location.search).has("report"))setSection("create");return;
    }
    setDraftReady(true);
    const params=new URLSearchParams(window.location.search);
    if(params.has("report")){
      setSection("create");
      const locality=RAYACHOTI_NEIGHBORHOODS.find(a=>a.slug===params.get("neighborhood"));
      const type=params.get("kind") as BHKType;
      if(locality)setNeighborhood(locality.nameEn);
      if(BHK_OPTIONS.includes(type))setBhkType(type);
      setLandmark((params.get("landmark")||"").slice(0,160));
      setTitle("");setRentAmount("");setSecurityDeposit("");
    }
  },[draftUser]);
  useEffect(()=>{
    if(!draftReady||!draftUser)return;
    setDraftSaved(saveListingDraft(draftUser,{title,description,expectedDate,rentAmount,securityDeposit,bhkType,targetTenant,furnishing,neighborhood,landmark,amenities,uploadedImages,listingStep}));
  },[draftReady,draftUser,title,description,expectedDate,rentAmount,securityDeposit,bhkType,targetTenant,furnishing,neighborhood,landmark,amenities,uploadedImages,listingStep]);
  useEffect(()=>{
    if(!fullAddress&&!mapPoint&&!uploadingMedia&&!publishing)return;
    const warn=(e:BeforeUnloadEvent)=>{e.preventDefault();e.returnValue="";};
    window.addEventListener("beforeunload",warn);return()=>window.removeEventListener("beforeunload",warn);
  },[fullAddress,mapPoint,uploadingMedia,publishing]);
  const loadListings = useCallback(async () => {
    if (!user || (user.role !== "landlord" && user.role !== "admin")) return;
    setLoading(true);
    try {
      const [data, planData] = await Promise.allSettled([
        clientApiFetch<OwnerPropertyStats[]>("/api/v1/properties/me/listings"),
        clientApiFetch<OwnerPlan[]>("/api/v1/payments/plans"),
      ]);
      if(data.status==="fulfilled"){setListings(Array.isArray(data.value)?data.value:[]);setListingsReady(Array.isArray(data.value))}else{setListingsReady(false);setError(tr("Listings could not be loaded. Try again.","లిస్టింగ్స్ లోడ్ కాలేదు. మళ్లీ ప్రయత్నించండి."));}
      setPlans(planData.status==="fulfilled"&&Array.isArray(planData.value)?planData.value:[]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load listings.");
    } finally {
      setLoading(false);
    }
  }, [user,tr]);

  useEffect(() => {
    loadListings();
  }, [loadListings]);

  const handleImageUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    if (files.length === 0 || uploadingMedia || publishing) return;
    if (!freePlan || uploadedImages.length + files.length > freePlan.max_photos) {setError(freePlan?tr(`Free plan allows ${freePlan.max_photos} photos.`,`ఉచిత ప్లాన్‌లో ${freePlan.max_photos} ఫోటోలు మాత్రమే.`):tr("Current plan limits are unavailable.","ప్లాన్ పరిమితులు అందుబాటులో లేవు.")); e.target.value=""; return;}
    setUploadingMedia(true);
    setUploadProgress({done:0,total:files.length});
    setError(null);
    try {
      const urls: string[] = [];
      for (const file of files) {
        const publicUrl = await uploadMediaFile(file, "image");
        urls.push(publicUrl);
        setUploadedImages(prev=>prev.includes(publicUrl)?prev:[...prev,publicUrl]);
        setUploadProgress({done:urls.length,total:files.length});
      }

      setFeedback(`${urls.length} photo(s) uploaded.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Photo upload failed.");
    } finally {
      setUploadingMedia(false);
      e.target.value = "";
    }
  };

  function advanceListing() {
    const invalid=listingForm.current?.querySelector<HTMLInputElement|HTMLSelectElement|HTMLTextAreaElement>(`[data-step="${listingStep}"] :invalid:is(input,select,textarea)`);
    if(invalid){invalid.reportValidity();return;}
    setListingStep(step=>Math.min(5,step+1));
  }
  const handleCreateProperty = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if(listingStep!==5){advanceListing();return;}
    // Validate every section, including hidden controls after back navigation.
    const invalid=e.currentTarget.querySelector<HTMLInputElement|HTMLSelectElement|HTMLTextAreaElement>("input:invalid,select:invalid,textarea:invalid");
    if(invalid){setListingStep(Number(invalid.closest("[data-step]")?.getAttribute("data-step")||0));requestAnimationFrame(()=>{invalid.focus();invalid.reportValidity()});return;}
    if(publishLock.current || uploadingMedia || !freePlan) return;
    if(uploadedImages.length>freePlan.max_photos){setError(tr("Remove extra photos before publishing.","ప్రచురించే ముందు అదనపు ఫోటోలు తొలగించండి."));setListingStep(4);return;}
    publishLock.current=true;setPublishing(true);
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
      resetDraft();
      setSection("properties");
      setFeedback(
        "Property published! You can edit it anytime or upgrade to Boost/Assisted."
      );
      await loadListings();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not publish listing."
      );
    } finally {publishLock.current=false;setPublishing(false)}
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
        modal: { ondismiss: () => { if (!verifying) { release(); setFeedback(tr("Checkout closed. Check payment history before trying again.","చెక్‌అవుట్ మూసివేయబడింది. మళ్లీ ప్రయత్నించే ముందు చెల్లింపు చరిత్ర చూడండి.")); } } },
        handler: async (resp: {
          razorpay_order_id: string;
          razorpay_payment_id: string;
          razorpay_signature: string;
        }) => {
          verifying = true;
          try {
            const result=await clientApiFetch<{status:string}>("/api/v1/payments/verify", {
              method: "POST",
              body: JSON.stringify(resp),
            });
            if(result.status!=="Completed")throw new Error("Verification pending");
            setFeedback(tr("Payment verified. Listing status refreshed.","చెల్లింపు ధృవీకరించబడింది. లిస్టింగ్ స్థితి నవీకరించబడింది."));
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
          {tr("Sign in with a Property Owner account to publish or edit Rayachoti rentals, upload photos, and track tenant leads.","ఆస్తులు ప్రచురించడానికి, ఫోటోలు జోడించడానికి, అద్దెదారుల విచారణలు చూడడానికి యజమాని ఖాతాతో లాగిన్ చేయండి.")}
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
          {tr("Property management and owner tools are only shown to Property Owner accounts.","ఆస్తి నిర్వహణ సాధనాలు యజమాని ఖాతాలకు మాత్రమే.")}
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

  const completeness=listingCompleteness({title,description,neighborhood,landmark,rentAmount,securityDeposit,photos:uploadedImages.length,amenities});
  const qualityLabels:Record<string,[string,string]>={title:["Add a clear title","స్పష్టమైన శీర్షిక జోడించండి"],description:["Add a useful description","వివరణ జోడించండి"],location:["Add a locality and landmark","ప్రాంతం మరియు గుర్తు జోడించండి"],price:["Enter rent and deposit","అద్దె మరియు డిపాజిట్ నమోదు చేయండి"],photos:["Add property photos","ఆస్తి ఫోటోలు జోడించండి"],amenities:["Select known amenities","సౌకర్యాలు ఎంచుకోండి"]};
  const totalViews = listings.reduce((acc, item) => acc + item.view_count, 0);
  const totalLeads = listings.reduce((acc, item) => acc + item.inquiry_count, 0);
  const verifiedCount = listings.filter((item) => item.is_verified).length;
  const filteredListings=listings.filter(item=>(listingStatus==="all"||(listingStatus==="active"?item.is_active:listingStatus==="upcoming"?item.availability_state==="upcoming":listingStatus==="rented"?item.rental_status==="rented":listingStatus==="expired"?Boolean(item.plan_expires_at&&Date.parse(item.plan_expires_at)<=Date.now()):!item.is_active))&&[item.title,item.neighborhood,item.bhk_type].join(" ").toLowerCase().includes(listingQuery.trim().toLowerCase()));

  return (
    <div className="space-y-5 sm:space-y-8">
      <div className="rounded-2xl bg-brand-900 p-4 text-white sm:p-6">
        <p className="text-xs font-bold uppercase tracking-wider text-brand-200">
          {user.role === "admin"
            ? "Bala Tech Admin Property Console"
            : "Bala Tech Owner Console"}
        </p>
        <h1 className="mt-1 break-words text-2xl font-extrabold tracking-tight sm:text-4xl">
          {tr("Welcome","స్వాగతం")}, {user.name}
        </h1>
        <p className="mt-1 text-sm text-brand-100">
          {tr("Manage your rental homes easily.","మీ అద్దె ఇళ్లను సులభంగా నిర్వహించండి.")}
        </p>

        <div className="mt-5 grid grid-cols-2 gap-2 sm:gap-3 lg:grid-cols-4">
          <div className="rounded-2xl border border-white/15 bg-white/10 p-3 sm:p-4 backdrop-blur">
            <p className="text-xs text-brand-100">{tr("Managed Listings","నిర్వహించే లిస్టింగ్స్")}</p>
            <p className="mt-1 text-2xl font-extrabold">{listingsReady?listings.length:"—"}</p>
          </div>
          <div className="rounded-2xl border border-white/15 bg-white/10 p-3 sm:p-4 backdrop-blur">
            <p className="text-xs text-brand-100">{tr("Total Property Views","ప్రాపర్టీ వీక్షణలు")}</p>
            <p className="mt-1 text-2xl font-extrabold">{listingsReady?totalViews:"—"}</p>
          </div>
          <div className="rounded-2xl border border-white/15 bg-white/10 p-3 sm:p-4 backdrop-blur">
            <p className="text-xs text-brand-100">{tr("Tenant Leads","అద్దెదారుల విచారణలు")}</p>
            <p className="mt-1 text-2xl font-extrabold text-saffron-400">
              {listingsReady?totalLeads:"—"}
            </p>
          </div>
          <div className="rounded-2xl border border-white/15 bg-white/10 p-3 sm:p-4 backdrop-blur">
            <p className="text-xs text-brand-100">{tr("Field Verified","ఫీల్డ్ ధృవీకరణ")}</p>
            <p className="mt-1 text-2xl font-extrabold text-emerald-300">
              {listingsReady?verifiedCount:"—"}
            </p>
          </div>
        </div>
      </div>

      {feedback && (
        <div role="status" className="rr-status">
          {feedback}
        </div>
      )}
      {error && (
        <div role="alert" className="rr-error">
          {error}
        </div>
      )}

      <nav aria-label={tr("Owner tools","యజమాని సాధనాలు")} className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {([["home",tr("Home","హోమ్")],["properties",tr("My properties","నా ఇళ్లు")],["create",tr("Add property","ఇల్లు నమోదు చేయండి")],["plans",tr("Plans & payments","ప్లాన్లు మరియు చెల్లింపులు")]] as const).map(([key,label])=><button key={key} type="button" aria-pressed={section===key} onClick={()=>setSection(key)} className={`rr-button ${section===key?"rr-primary":"rr-outline"}`}>{label}</button>)}
      </nav>
      {section==="home"&&<section className="space-y-4">
        <Link href="/rental-workspace?tab=leads" className="rr-button rr-outline w-full">{tr("Manage enquiries & tenancies","విచారణలు మరియు అద్దెలు నిర్వహించండి")}</Link>
        <button type="button" onClick={()=>setSection("create")} className="rr-button rr-primary min-h-14 w-full"><PlusCircle size={22}/>{restoredDraft?tr("Resume unfinished property","డ్రాఫ్ట్ కొనసాగించండి"):tr("Add new property","కొత్త ఇల్లు నమోదు చేయండి")}</button>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-3">
          {([{label:tr("My properties","నా ఇళ్లు"),icon:Building2,section:"properties"},{label:tr("Update availability","ఇల్లు ఖాళీగా ఉందా?"),icon:RefreshCw,section:"properties"},{label:tr("QR & property tools","QR మరియు ఇంటి సాధనాలు"),icon:QrCode,section:"properties"},{label:tr("Plans & payments","ప్లాన్లు మరియు చెల్లింపులు"),icon:Wallet,section:"plans"}] as const).map(({label,icon:Icon,section:target})=><button key={label} type="button" onClick={()=>{setListingStatus("all");setSection(target)}} className="rr-surface flex flex-col items-center gap-2 p-4 text-center font-semibold"><Icon className="text-brand-700"/>{label}</button>)}
          <Link href="/requirements" className="rr-surface flex flex-col items-center gap-2 p-4 text-center font-semibold"><MessageSquare className="text-brand-700"/>{tr("Rental requests","అద్దె అభ్యర్థనలు")}</Link>
          <Link href="/visits" className="rr-surface flex flex-col items-center gap-2 p-4 text-center font-semibold"><CalendarDays className="text-brand-700"/>{tr("Property visits","ఇంటి సందర్శనలు")}</Link>
        </div>
        {user.role==="landlord"&&<button type="button" onClick={()=>setSection("create")} className="rr-surface flex w-full items-center gap-3 p-4 text-left"><Mic className="shrink-0 text-brand-700"/><span><strong className="block">{tr("Add property using voice","మాట్లాడి ఇల్లు నమోదు చేయండి")}</strong><span className="text-sm text-slate-600">{tr("Speak in Telugu or English","తెలుగు లేదా ఇంగ్లీషులో మాట్లాడండి")}</span></span></button>}
        <button type="button" onClick={()=>setSection("plans")} className="rr-surface w-full p-4 text-left"><strong className="block">{tr("Need help adding a property?","ఇల్లు నమోదు చేయడానికి సహాయం కావాలా?")}</strong><span className="text-sm text-slate-600">{tr("Explore the Assisted plan","అసిస్టెడ్ ప్లాన్ చూడండి")}</span></button>
        <details className="rr-surface p-4"><summary className="cursor-pointer font-semibold">{tr("More owner tools","మరిన్ని యజమాని సాధనాలు")}</summary><div className="mt-3 flex flex-wrap gap-2"><Link href="/market-intelligence" className="rr-button rr-outline">{tr("Demand analytics","డిమాండ్ విశ్లేషణ")}</Link><Link href="/reports" className="rr-button rr-outline">{tr("Community reports","సమాజ నివేదికలు")}</Link></div></details>
      </section>}
      {section==="properties"&&<>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {[[tr("Active","యాక్టివ్"),listings.filter(p=>p.is_active).length],[tr("Upcoming","రాబోయేవి"),listings.filter(p=>p.availability_state==="upcoming").length],[tr("Rented","అద్దెకు ఇచ్చినవి"),listings.filter(p=>p.rental_status==="rented").length],[tr("Inactive","నిష్క్రియ"),listings.filter(p=>!p.is_active).length]].map(([label,value])=><div key={label} className="rr-surface p-3"><p className="text-sm">{label}</p><p className="text-xl font-bold">{listingsReady?value:"—"}</p></div>)}
      </div>
      </>}
      <div className="min-w-0">
        <form
          id="post-property"
          ref={listingForm}
          noValidate
          onSubmit={handleCreateProperty}
          className={section==="create"?"rr-surface mx-auto max-w-3xl scroll-mt-24 space-y-4 p-4 sm:p-6":"hidden"}
        >
          <h2 className="flex items-center gap-2 text-base font-extrabold text-slate-900">
            <PlusCircle className="h-4 w-4 text-brand-600" />
            {tr("Post a New Property","కొత్త ఇల్లు పోస్ట్ చేయండి")}
          </h2>

          <div className="rounded-xl border bg-brand-50 p-3 text-sm space-y-2">
            <p role="status">{restoredDraft?tr("Draft restored. Re-enter your private address and map location.","డ్రాఫ్ట్ తిరిగి వచ్చింది. ప్రైవేట్ చిరునామా మరియు లొకేషన్ మళ్లీ నమోదు చేయండి."):draftSaved?tr("Draft is saved in this tab for up to 24 hours.","ఈ ట్యాబ్‌లో డ్రాఫ్ట్ 24 గంటల వరకు సేవ్ అవుతుంది."):tr("Draft storage unavailable. Keep this tab open.","డ్రాఫ్ట్ సేవ్ చేయడం సాధ్యం కాలేదు. ఈ ట్యాబ్ తెరిచి ఉంచండి.")}</p>
            <p className="text-xs text-slate-600">{tr("Exact address and map pin are never saved to the draft. Signing out clears the draft.","ఖచ్చితమైన చిరునామా, మ్యాప్ పిన్ సేవ్ చేయబడవు. లాగౌట్ చేస్తే డ్రాఫ్ట్ తొలగుతుంది.")}</p>
            {user?.role==="landlord"&&<div className="flex flex-wrap gap-2">
            <button type="button" className="rr-button rr-outline" disabled={publishing||uploadingMedia} onClick={async()=>{try{await clientApiFetch("/api/v1/rental-operations/draft",{method:"PUT",body:JSON.stringify({title,description,neighborhood,bhk_type:bhkType,furnishing,target_tenant:targetTenant,available_from:expectedDate||null,rent_amount:rentAmount?Number(rentAmount):null,security_deposit:securityDeposit?Number(securityDeposit):null})});setFeedback(tr("Basic listing details synced to your account.","ప్రాథమిక వివరాలు మీ ఖాతాలో సేవ్ అయ్యాయి."))}catch(e){setError(e instanceof Error?e.message:"Sync failed")}}}>{tr("Save to account","ఖాతాలో సేవ్ చేయండి")}</button>
            <button type="button" className="rr-button rr-outline" disabled={publishing||uploadingMedia} onClick={async()=>{if(!window.confirm(tr("Replace current basic details with the account draft?","ఖాతా డ్రాఫ్ట్‌తో వివరాలు మార్చాలా?")))return;try{const d=await clientApiFetch<{title:string;description:string;neighborhood:string;bhk_type:BHKType|"";furnishing:FurnishingType|"";target_tenant:TargetTenant|"";available_from:string|null;rent_amount:number|null;security_deposit:number|null}|null>("/api/v1/rental-operations/draft");if(!d){setFeedback("No account draft.");return}setTitle(d.title);setDescription(d.description);setNeighborhood(d.neighborhood);setBhkType(d.bhk_type);setFurnishing(d.furnishing||"");setTargetTenant(d.target_tenant||"");setExpectedDate(d.available_from&&d.available_from>=indiaDate()?d.available_from:"");setRentAmount(d.rent_amount===null?"":String(d.rent_amount));setSecurityDeposit(d.security_deposit===null?"":String(d.security_deposit));setFeedback(tr("Account draft restored. Review all other fields.","ఖాతా డ్రాఫ్ట్ తిరిగి వచ్చింది."))}catch(e){setError(e instanceof Error?e.message:"Restore failed")}}}>{tr("Restore account draft","ఖాతా డ్రాఫ్ట్ తీసుకోండి")}</button>
            <button type="button" className="rr-button rr-outline" onClick={async()=>{if(!window.confirm("Delete the account draft?"))return;try{await clientApiFetch("/api/v1/rental-operations/draft",{method:"DELETE"});setFeedback("Account draft deleted.")}catch(e){setError(e instanceof Error?e.message:"Delete failed")}}}>{tr("Delete account draft","ఖాతా డ్రాఫ్ట్ తొలగించండి")}</button>
            </div>}
            <button type="button" className="rr-button rr-outline" disabled={publishing||uploadingMedia} onClick={()=>{if(window.confirm(tr("Discard this unfinished listing?","ఈ డ్రాఫ్ట్‌ను తొలగించాలా?")))resetDraft();}}>{tr("Discard draft","డ్రాఫ్ట్ తొలగించండి")}</button>
          </div>
          {user.role==="landlord"&&<VoiceListing onApply={d=>{
            if(d.title)setTitle(d.title);if(d.description)setDescription(d.description);if(d.rent_amount!==undefined)setRentAmount(String(d.rent_amount));if(d.security_deposit!==undefined)setSecurityDeposit(String(d.security_deposit));
            if(d.bhk_type)setBhkType(d.bhk_type);const area=RAYACHOTI_NEIGHBORHOODS.find(a=>a.slug===d.neighborhood_slug);if(area)setNeighborhood(area.nameEn);
            if(d.target_tenant)setTargetTenant(d.target_tenant);if(d.furnishing)setFurnishing(d.furnishing);if(d.amenities)setAmenities(old=>({...old,...d.amenities}));if(d.available_from&&d.available_from>=indiaDate())setExpectedDate(d.available_from);
            setListingStep(0);setFeedback(tr("Draft copied. Review, select missing details, and publish manually.","డ్రాఫ్ట్ కాపీ అయింది. వివరాలు తనిఖీ చేసి ప్రచురించండి."));
          }}/>}
          <div aria-label={tr("Listing progress","లిస్టింగ్ పురోగతి")}>
            <p role="status" className="text-sm font-semibold text-brand-900">{tr("Step","దశ")} {listingStep+1} / 6</p>
            <progress aria-label={tr("Listing progress","లిస్టింగ్ పురోగతి")} className="mt-1 h-2 w-full accent-emerald-700" value={listingStep+1} max={6}/>
            <p className="mt-1 text-xs text-slate-600">{tr("Your details stay in the form as you move between steps.","దశల మధ్య మారినప్పుడు వివరాలు ఫారమ్‌లో ఉంటాయి.")}</p>
          </div>
          <fieldset data-step="0" hidden={listingStep!==0} className={listingStep===0?'min-w-0 space-y-3':'hidden'}><legend className="mb-3 font-bold text-slate-900">{tr("Property basics","ఆస్తి వివరాలు")}</legend>
          <label className="block min-w-0 text-sm font-semibold text-slate-700"><span className="mb-1 block">{tr("Property title","ఆస్తి శీర్షిక")}</span><input
            type="text"
            required
            aria-label={tr("Property title","ఆస్తి శీర్షిక")}
              value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder={tr("Title (e.g. Spacious 2BHK near S.N. Colony Park)","శీర్షిక (ఉదా: ఎస్.ఎన్ కాలనీలో 2BHK)")}
            className="rr-input"
          /></label>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label className="block min-w-0 text-sm font-semibold text-slate-700"><span className="mb-1 block">{tr("Rental type","ఆస్తి రకం")}</span><select
              required
              aria-label={tr("Rental type","ఆస్తి రకం")}
              value={bhkType}
              onChange={(e) => setBhkType(e.target.value as BHKType)}
              className="rr-input"
            >
              <option value="" disabled>{tr("Choose rental type","ఆస్తి రకం ఎంచుకోండి")}</option>
              {BHK_OPTIONS.map((b) => (
                <option key={b} value={b}>
                  {rentalTypeLabel(b, lang)}
                </option>
              ))}
            </select></label>
          </div>          </fieldset>
          <fieldset data-step="1" hidden={listingStep!==1} className={listingStep===1?'min-w-0 space-y-3':'hidden'}><legend className="mb-3 font-bold text-slate-900">{tr("Location and landmark","ప్రాంతం మరియు గుర్తు")}</legend>
            <label className="block min-w-0 text-sm font-semibold text-slate-700"><span className="mb-1 block">{tr("Locality","ప్రాంతం")}</span><select
              required
              aria-label={tr("Locality","ప్రాంతం")}
              value={neighborhood}
              onChange={(e) => setNeighborhood(e.target.value)}
              className="rr-input"
            >
              <option value="" disabled>{tr("Choose locality","ప్రాంతం ఎంచుకోండి")}</option>
              {RAYACHOTI_NEIGHBORHOODS.map((n) => (
                <option key={n.slug} value={n.nameEn}>
                  {lang === "te" ? n.nameTe : n.nameEn}
                </option>
              ))}
            </select></label>
          <label className="block min-w-0 text-sm font-semibold text-slate-700"><span className="mb-1 block">{tr("Nearby landmark","దగ్గరలోని గుర్తు")}</span><input
            type="text"
            aria-label={tr("Nearby landmark","దగ్గరలోని గుర్తు")}
              value={landmark}
            onChange={(e) => setLandmark(e.target.value)}
            placeholder={tr("Nearby Landmark (e.g. Opp. Govt Hospital)","దగ్గరలోని గుర్తు (ఉదా: ప్రభుత్వ ఆసుపత్రి)")}
            className="rr-input"
          /></label>

          <label className="block min-w-0 text-sm font-semibold text-slate-700"><span className="mb-1 block">{tr("Private full address","పూర్తి ప్రైవేట్ చిరునామా")}</span><textarea
            required
            rows={2}
            aria-label={tr("Private full address","పూర్తి ప్రైవేట్ చిరునామా")}
              value={fullAddress}
            onChange={(e) => setFullAddress(e.target.value)}
            placeholder={tr("Door No, Street, Colony, Rayachoti","ఇంటి నంబర్, వీధి, కాలనీ, రాయచోటి")}
            className="rr-input"
          /></label>
          <RentalLocationPicker point={mapPoint} onChange={setMapPoint}/>

          </fieldset>
          <fieldset data-step="2" hidden={listingStep!==2} className={listingStep===2?'min-w-0 space-y-3':'hidden'}><legend className="mb-3 font-bold text-slate-900">{tr("Rent and availability","అద్దె మరియు అందుబాటు")}</legend>
          <label className="block text-sm font-semibold text-slate-700">{tr("Expected vacancy date (optional if available now)","ఇప్పుడే అందుబాటులో ఉంటే తేదీ అవసరం లేదు")}<input className="mt-1 block w-full min-w-0 rounded-xl border p-3" type="date" min={indiaDate()} value={expectedDate} onChange={e=>setExpectedDate(e.target.value)}/></label>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label className="block min-w-0 text-sm font-semibold text-slate-700"><span className="mb-1 block">{tr("Monthly rent","నెల అద్దె")}</span><input
              type="number"
              required
              min={1}
              max={500000}
              aria-label={tr("Monthly rent","నెల అద్దె")}
              value={rentAmount}
              onChange={(e) => setRentAmount(e.target.value)}
              placeholder={tr("Monthly Rent (₹)","నెల అద్దె (₹)")}
              className="rr-input"
            /></label>
            <label className="block min-w-0 text-sm font-semibold text-slate-700"><span className="mb-1 block">{tr("Security deposit","డిపాజిట్")}</span><input
              type="number"
              required
              min={0}
              max={2000000}
              aria-label={tr("Security deposit","డిపాజిట్")}
              value={securityDeposit}
              onChange={(e) => setSecurityDeposit(e.target.value)}
              placeholder={tr("Deposit (₹)","డిపాజిట్ (₹)")}
              className="rr-input"
            /></label>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label className="block min-w-0 text-sm font-semibold text-slate-700"><span className="mb-1 block">{tr("Tenant preference","అద్దెదారు ప్రాధాన్యత")}</span><select
              required
              aria-label={tr("Tenant preference","అద్దెదారు ప్రాధాన్యత")}
              value={targetTenant}
              onChange={(e) => setTargetTenant(e.target.value as TargetTenant)}
              className="rr-input"
            >
              <option value="" disabled>{tr("Choose tenant preference","అద్దెదారు ప్రాధాన్యత ఎంచుకోండి")}</option>
              {TARGET_TENANT_OPTIONS.map((tt) => (
                <option key={tt} value={tt}>
                  {tt}
                </option>
              ))}
            </select></label>
            <label className="block min-w-0 text-sm font-semibold text-slate-700"><span className="mb-1 block">{tr("Furnishing","ఫర్నిషింగ్")}</span><select
              required
              aria-label={tr("Furnishing","ఫర్నిషింగ్")}
              value={furnishing}
              onChange={(e) => setFurnishing(e.target.value as FurnishingType)}
              className="rr-input"
            >
              <option value="" disabled>{tr("Choose furnishing","ఫర్నిషింగ్ ఎంచుకోండి")}</option>
              {FURNISHING_OPTIONS.map((f) => (
                <option key={f} value={f}>
                  {f}
                </option>
              ))}
            </select></label>
          </div>

          </fieldset>
          <fieldset data-step="3" hidden={listingStep!==3} className={listingStep===3?'min-w-0 space-y-3':'hidden'}><legend className="mb-3 font-bold text-slate-900">{tr("Details and amenities","వివరాలు మరియు సౌకర్యాలు")}</legend>
          <label className="block min-w-0 text-sm font-semibold text-slate-700"><span className="mb-1 block">{tr("Additional details","అదనపు వివరాలు")}</span><textarea
            rows={2}
            aria-label={tr("Additional details","అదనపు వివరాలు")}
              value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder={tr("Additional details (floor, water timings, rules...)","అదనపు వివరాలు (అంతస్తు, నీటి సమయాలు, నియమాలు...)")}
            className="rr-input"
          /></label>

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

          </fieldset>
          <fieldset data-step="4" hidden={listingStep!==4} className={listingStep===4?'min-w-0 space-y-3':'hidden'}><legend className="mb-3 font-bold text-slate-900">{tr("Property photos","ఆస్తి ఫోటోలు")}</legend>
          <div className="rounded-2xl border border-dashed border-stone-300 bg-canvas p-3.5">
            <label className="flex min-h-11 cursor-pointer items-center justify-center gap-2 rounded-lg text-sm font-semibold text-brand-700 focus-within:ring-2 focus-within:ring-brand-600">
              <Upload className="h-4 w-4" />
              {uploadingMedia
                ? tr("Uploading photos…","ఫోటోలు అప్‌లోడ్ అవుతున్నాయి…")
                : tr("Upload property photos","ఆస్తి ఫోటోలు అప్‌లోడ్ చేయండి")}
              <input
                type="file"
                multiple
                accept="image/jpeg,image/png,image/webp"
                onChange={handleImageUpload}
                disabled={uploadingMedia || publishing || !freePlan}
                className="sr-only"
              />
            </label>
            {uploadingMedia&&<div role="status" className="mt-2"><p className="text-xs">{uploadProgress.done} / {uploadProgress.total} {tr("photos uploaded","ఫోటోలు అప్‌లోడ్ అయ్యాయి")}</p><progress aria-label={tr("Upload progress","అప్‌లోడ్ పురోగతి")} max={uploadProgress.total||1} value={uploadProgress.done} className="w-full accent-brand-700"/></div>}
            {uploadedImages.length > 0 && (
              <div className="mt-3 grid grid-cols-3 gap-2">
                {uploadedImages.map((url,index) => (
                  <div key={url} className="relative overflow-hidden rounded-xl">
                    <RentalImage
                      widthHint={480} widths={[480]} sizes="100px" loading="lazy"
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
                      disabled={publishing||uploadingMedia}
                      aria-label={tr("Remove photo","ఫోటో తొలగించండి")+" "+(index+1)}
                      title={tr("Remove","తొలగించండి")}
                    >
                      <Trash2 className="h-3 w-3" />
                    </button>
                    <div className="grid grid-cols-2 gap-1 mt-1"><button type="button" className="rr-button rr-outline px-1" aria-label={tr("Move photo earlier","ఫోటో ముందుకు")+" "+(index+1)} disabled={index===0||publishing||uploadingMedia} onClick={()=>moveImage(index,-1)}><ArrowLeft size={14}/></button><button type="button" className="rr-button rr-outline px-1" aria-label={tr("Move photo later","ఫోటో వెనుకకు")+" "+(index+1)} disabled={index===uploadedImages.length-1||publishing||uploadingMedia} onClick={()=>moveImage(index,1)}><ArrowRight size={14}/></button></div>
                  </div>
                ))}
              </div>
            )}
          </div>

          </fieldset>
          <fieldset data-step="5" hidden={listingStep!==5} className={listingStep===5?'min-w-0 space-y-3':'hidden'}><legend className="mb-3 font-bold text-slate-900">{tr("Review and publish","పరిశీలించి ప్రచురించండి")}</legend>
          <div className="rounded-xl border bg-slate-50 p-3 text-sm text-slate-700">
            <p className="font-semibold">{tr("Listing preview","లిస్టింగ్ పరిశీలన")}</p>
            <p className="mt-1 break-words">{title || tr("Property title","ఆస్తి శీర్షిక")}</p>
            <p>{neighborhood || "—"} · {bhkType || "—"}</p>
            <p className="font-bold text-brand-900">{rentAmount?formatINR(Number(rentAmount)):"—"} / {tr("month","నెల")}</p>
            <p>{tr("Deposit","డిపాజిట్")}: {securityDeposit?formatINR(Number(securityDeposit)):"—"}</p>
            <p>{uploadedImages.length}{freePlan?" / "+freePlan.max_photos:""} {tr("photos","ఫోటోలు")}</p>
          </div>
          <div className="rounded-xl border p-3 space-y-2"><p className="font-bold">{tr("Listing completeness","లిస్టింగ్ పూర్తి స్థాయి")}: {completeness.score}%</p><progress className="w-full accent-brand-700" aria-label={tr("Listing completeness","లిస్టింగ్ పూర్తి స్థాయి")} max={100} value={completeness.score}/><p className="text-xs text-slate-600">{tr("Completeness is not property verification.","పూర్తి స్థాయి ఆస్తి ధృవీకరణ కాదు.")}</p><ul className="list-disc pl-5 text-sm">{completeness.checks.filter(c=>!c.done).map(c=><li key={c.key}>{tr(...qualityLabels[c.key])}</li>)}</ul></div>
          {!freePlan&&<p className="rr-error">{tr("Wait for the current plan limits before publishing.","ప్రచురించే ముందు ప్లాన్ పరిమితులు లోడ్ అయ్యే వరకు వేచి ఉండండి.")}</p>}
          </fieldset>
          <div className="flex flex-wrap gap-2">
            {listingStep>0&&<button type="button" className="rr-button rr-outline flex-1" onClick={()=>setListingStep(step=>step-1)} disabled={publishing}>{tr("Back","వెనుకకు")}</button>}
            {listingStep<5?<button type="button" className="rr-button rr-primary flex-1" onClick={advanceListing} disabled={uploadingMedia}>{tr("Continue","కొనసాగించండి")}</button>:<button type="submit" disabled={publishing || uploadingMedia || !freePlan} className="rr-button rr-primary flex-1">{publishing?tr("Publishing…","ప్రచురిస్తోంది…"):tr("Publish Free Listing","ఉచిత లిస్టింగ్ ప్రచురించండి")}</button>}
          </div>
        </form>

        <div id="my-listings" className={section==="properties"?"min-w-0 scroll-mt-24 space-y-4":"hidden"}>
          <h2 className="text-lg font-extrabold text-slate-900">
            {tr("Your Listings","మీ లిస్టింగ్స్")} ({listings.length})
          </h2>

          {listingsReady&&listings.length>0&&<div className="grid gap-2 sm:grid-cols-2"><input className="rr-input" type="search" aria-label={tr("Search my listings","నా లిస్టింగ్స్ వెతకండి")} placeholder={tr("Search my listings","నా లిస్టింగ్స్ వెతకండి")} value={listingQuery} onChange={e=>setListingQuery(e.target.value)}/><select className="rr-input" aria-label={tr("Listing status","లిస్టింగ్ స్థితి")} value={listingStatus} onChange={e=>setListingStatus(e.target.value)}><option value="all">{tr("All listings","అన్ని లిస్టింగ్స్")}</option><option value="active">{tr("Active","యాక్టివ్")}</option><option value="paused">{tr("Inactive","నిష్క్రియ")}</option><option value="upcoming">{tr("Upcoming","రాబోయేవి")}</option><option value="rented">{tr("Rented","అద్దెకు ఇచ్చినవి")}</option><option value="expired">{tr("Expired plans","గడువు ముగిసిన ప్లాన్‌లు")}</option></select></div>}
          {loading ? (
            <div className="h-32 animate-pulse rounded-3xl bg-stone-200" />
          ) : !listingsReady ? (
            <div className="rr-surface p-4"><p>{tr("Listings could not be loaded.","లిస్టింగ్స్ లోడ్ కాలేదు.")}</p><button className="rr-button rr-outline mt-3" onClick={()=>void loadListings()}>{tr("Try again","మళ్లీ ప్రయత్నించండి")}</button></div>
          ) : listings.length === 0 ? (
            <div className="rounded-3xl border border-dashed border-stone-300 bg-white p-10 text-center text-sm text-slate-500">
              {tr("No properties posted yet. Use the listing form to publish your first listing.","ఇంకా ఆస్తులు ప్రచురించలేదు. ఫారమ్ ఉపయోగించి మొదటి ఆస్తిని ప్రచురించండి.")}
            </div>
          ) : filteredListings.length===0 ? <p className="rr-surface p-4">{tr("No listings match these filters.","ఈ ఫిల్టర్లకు సరిపోలే లిస్టింగ్స్ లేవు.")}</p> : (
            filteredListings.map((item) => {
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
                        <RentalImage
                          widthHint={480} widths={[480]} sizes="112px" loading="lazy"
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
                        {item.images.length} {tr("photos","ఫోటోలు")}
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
                            <BadgeCheck className="h-3.5 w-3.5" /> {tr("Verified","ధృవీకరించారు")}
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
                <details className="mt-3 rounded-xl border p-3"><summary className="cursor-pointer font-semibold">{tr("Rental history","అద్దె చరిత్ర")}</summary><PropertyHistory key={"history:"+item.id+":"+item.updated_at} id={item.id}/></details>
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
                      disabled={checkoutBusy || !boostPlan}
                      className="disabled:opacity-50 inline-flex min-h-11 items-center gap-1.5 rounded-xl bg-brand-700 px-4 py-2 text-xs font-bold text-white transition hover:bg-brand-600"
                    >
                      <Sparkles className="h-3.5 w-3.5" />
                      {tr("Upgrade to Boost","బూస్ట్‌కు అప్‌గ్రేడ్ చేయండి")}{boostPlan?" ("+formatINR(boostPlan.price_inr)+")":""}
                    </button>
                  )}

                  {(item.plan_tier !== "Assisted" || planExpired) && (
                    <button
                      type="button"
                      onClick={() => handleUpgradePlan(item.id, "Assisted")}
                      disabled={checkoutBusy || !assistedPlan}
                      className="disabled:opacity-50 inline-flex min-h-11 items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-bold text-white transition hover:bg-emerald-700"
                    >
                      <BadgeCheck className="h-3.5 w-3.5" />
                      {tr("Upgrade to Assisted","అసిస్టెడ్‌కు అప్‌గ్రేడ్ చేయండి")}{assistedPlan?" ("+formatINR(assistedPlan.price_inr)+")":""}
                    </button>
                  )}
                </div>
              </div>
            );})
          )}
        </div>
      </div>

      {section==="plans"&&<section className="space-y-4"><Link href="/dashboard/payments" className="rr-button rr-outline">{tr("Payment history","చెల్లింపు చరిత్ర")}</Link><OwnerPlansSection plans={plans} inDashboard onRetry={()=>void loadListings()} /></section>}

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

