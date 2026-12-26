"use client";
import { RentalLocationPicker, type Point } from "./LocalRentalMap";

import { useAppContext } from "./LanguageProvider";

import { ResponsiveDialog } from "./ResponsiveDialog";

import React, { useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  ImagePlus,
  Link2,
  Save,
  Star,
  Trash2,
  Upload,
  Video,
  X,
} from "lucide-react";
import { clientApiFetch, uploadMediaFile } from "@/lib/api";
import {
  AMENITY_KEYS,
  BHK_OPTIONS,
  rentalTypeLabel,
  FURNISHING_OPTIONS,
  RAYACHOTI_NEIGHBORHOODS,
  TARGET_TENANT_OPTIONS,
} from "@/lib/rayachoti";
import type {
  BHKType,
  FurnishingType,
  OwnerPropertyStats,
  PropertyDetail,
  TargetTenant,
} from "@/lib/types";

const SAMPLE_GALLERY = [
  { label: "Independent House", url: "/demo/independent-house.jpg" },
  { label: "2BHK Living Room", url: "/demo/living-room-2bhk.jpg" },
  { label: "Apartment Building", url: "/demo/apartment-exterior.jpg" },
  { label: "Family Portion", url: "/demo/family-portion.jpg" },
  { label: "Commercial Shop", url: "/demo/commercial-shop.jpg" },
];

export function EditPropertyModal({
  property,
  onClose,
  onSaved,
}: {
  property: OwnerPropertyStats;
  onClose: () => void;
  onSaved: (updated: PropertyDetail) => void;
}) {
  const {lang} = useAppContext();
  const expired = Boolean(property.plan_expires_at && Date.parse(property.plan_expires_at) <= Date.now());
  const tier = expired ? "Free" : property.plan_tier;
  const maxPhotos = tier === "Free" ? 5 : tier === "Boost" ? 12 : 20;
  const [title, setTitle] = useState(property.title);
  const [neighborhood, setNeighborhood] = useState(property.neighborhood);
  const [bhkType, setBhkType] = useState<BHKType>(property.bhk_type);
  const [rentAmount, setRentAmount] = useState(String(property.rent_amount));
  const [securityDeposit, setSecurityDeposit] = useState(
    property.security_deposit===null?"":String(property.security_deposit)
  );
  const [targetTenant, setTargetTenant] = useState<TargetTenant | "">(
    property.target_tenant??""
  );
  const [furnishing, setFurnishing] = useState<FurnishingType | "">(
    property.furnishing??""
  );
  const [landmark, setLandmark] = useState(property.landmark || "");
  const [fullAddress, setFullAddress] = useState(property.full_address || "");
  const [mapPoint,setMapPoint]=useState<Point|null>(property.latitude!=null&&property.longitude!=null?{lat:property.latitude,lon:property.longitude}:null);
  const [mapChanged,setMapChanged]=useState(false);
  const [description, setDescription] = useState(property.description || "");
  const [amenities, setAmenities] = useState<Record<string, boolean>>({
    ...(property.amenities || {}),
  });
  const [images, setImages] = useState<string[]>([...property.images]);
  const [videoUrl, setVideoUrl] = useState(property.video_url || "");
  const [isActive, setIsActive] = useState(property.is_active);
  const [imageUrlInput, setImageUrlInput] = useState("");
  const [uploadingMedia, setUploadingMedia] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handlePhotoFiles = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    if (files.length === 0) return;
    if (images.length + files.length > maxPhotos) { setError(`Your plan allows ${maxPhotos} photographs. Remove photos or upgrade first.`); e.target.value = ""; return; }
    setUploadingMedia(true);
    setError(null);
    try {
      const uploadedUrls: string[] = [];
      for (const file of files) {
        const url = await uploadMediaFile(file, "image");
        uploadedUrls.push(url);
      }
      setImages((prev) => [...prev, ...uploadedUrls]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Photo upload failed.");
    } finally {
      setUploadingMedia(false);
      e.target.value = "";
    }
  };

  const handleVideoFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (tier === "Free") {setError("Walkthrough video requires a paid plan."); e.target.value=""; return;}
    setUploadingMedia(true);
    setError(null);
    try {
      const url = await uploadMediaFile(file, "video");
      setVideoUrl(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Video upload failed.");
    } finally {
      setUploadingMedia(false);
      e.target.value = "";
    }
  };

  const handleAddImageUrl = () => {
    const cleaned = imageUrlInput.trim();
    if (!cleaned) return;
    if (!images.includes(cleaned)) {
      if (images.length >= maxPhotos) {setError(`Your plan allows ${maxPhotos} photographs.`);return;}
      setImages((prev) => [...prev, cleaned]);
    }
    setImageUrlInput("");
  };

  const makeCover = (index: number) => {
    if (index === 0) return;
    setImages((prev) => {
      const next = [...prev];
      const [picked] = next.splice(index, 1);
      next.unshift(picked);
      return next;
    });
  };

  const moveImage = (index: number, delta: -1 | 1) => {
    const target = index + delta;
    if (target < 0 || target >= images.length) return;
    setImages((prev) => {
      const next = [...prev];
      const temp = next[index];
      next[index] = next[target];
      next[target] = temp;
      return next;
    });
  };

  const removeImage = (index: number) => {
    setImages((prev) => prev.filter((_, idx) => idx !== index));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const updated = await clientApiFetch<PropertyDetail>(
        `/api/v1/properties/${property.id}`,
        {
          method: "PATCH",
          body: JSON.stringify({
            title: title.trim(),
            neighborhood,
            bhk_type: bhkType,
            rent_amount: Number(rentAmount),
            ...(securityDeposit!==""?{security_deposit:Number(securityDeposit)}:{}),
            ...(targetTenant?{target_tenant:targetTenant}:{}),
            ...(furnishing?{furnishing}:{}),
            landmark: landmark.trim() || null,
            ...(fullAddress.trim()?{full_address:fullAddress.trim()}:{}),
            ...(mapChanged?{latitude:mapPoint?.lat??null,longitude:mapPoint?.lon??null}:{}),
            description: description.trim() || null,
            amenities,
            images,
            video_url: videoUrl.trim() || null,
            is_active: isActive,
          }),
        }
      );
      onSaved(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save changes.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <ResponsiveDialog title="Edit Property Details & Media" onClose={onClose} wide>
      <div className="min-w-0">
        <div className="sticky top-0 z-10 flex items-center justify-between gap-2 border-b border-slate-200 bg-white/95 px-4 py-4 backdrop-blur sm:px-6">
          <div className="min-w-0">
            <p className="text-[11px] font-bold uppercase tracking-wider text-brand-700">
              Edit Property Details &amp; Media
            </p>
            <h2 className="line-clamp-1 text-lg font-extrabold text-slate-900">
              {property.title}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full border border-slate-200 p-2 text-slate-500 transition hover:bg-stone-100 hover:text-slate-900"
            aria-label="Close modal"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-6 p-4 sm:p-6">
          {error && (
            <div className="rounded-2xl border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-700">
              {error}
            </div>
          )}

          {/* Core Details */}
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-extrabold text-slate-900">
                1. Property Details
              </h3>
              <label className="inline-flex cursor-pointer items-center gap-2 rounded-full border border-slate-200 bg-canvas px-3 py-1 text-xs font-bold text-slate-700">
                <input
                  type="checkbox"
                  checked={isActive}
                  onChange={(e) => setIsActive(e.target.checked)}
                />
                {isActive ? "Visible to Tenants" : "Paused (Hidden)"}
              </label>
            </div>

            <div>
              <label className="text-xs font-bold text-slate-700">Title</label>
              <input
                type="text"
                required
                minLength={5}
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm focus:border-brand-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-brand-200"
              />
            </div>

            <div className="grid gap-3 sm:grid-cols-3">
              <div>
                <label className="text-xs font-bold text-slate-700">
                  Colony / Area
                </label>
                <select
                  value={neighborhood}
                  onChange={(e) => setNeighborhood(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm"
                >
                  {!RAYACHOTI_NEIGHBORHOODS.some((n) => n.nameEn === neighborhood) && <option value={neighborhood}>{neighborhood}</option>}
                  {RAYACHOTI_NEIGHBORHOODS.map((n) => (
                    <option key={n.slug} value={n.nameEn}>
                      {lang === "te" ? n.nameTe : n.nameEn}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-xs font-bold text-slate-700">
                  Property Type
                </label>
                <select
                  value={bhkType}
                  onChange={(e) => setBhkType(e.target.value as BHKType)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm"
                >
                  {BHK_OPTIONS.map((b) => (
                    <option key={b} value={b}>
                      {rentalTypeLabel(b, lang)}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-xs font-bold text-slate-700">
                  Furnishing
                </label>
                <select
                  value={furnishing}
                  onChange={(e) =>
                    setFurnishing(e.target.value as FurnishingType)
                  }
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm"
                >
                  {property.furnishing===null&&<option value="">Not specified</option>}
                  {FURNISHING_OPTIONS.map((f) => (
                    <option key={f} value={f}>
                      {f}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-3">
              <div>
                <label className="text-xs font-bold text-slate-700">
                  Monthly Rent (₹)
                </label>
                <input
                  type="number"
                  required
                  min={500}
                  value={rentAmount}
                  onChange={(e) => setRentAmount(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm"
                />
              </div>
              <div>
                <label className="text-xs font-bold text-slate-700">
                  Security Deposit (₹)
                </label>
                <input
                  type="number"
                  required={property.security_deposit!==null}
                  min={0}
                  value={securityDeposit}
                  onChange={(e) => setSecurityDeposit(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm"
                />
              </div>
              <div>
                <label className="text-xs font-bold text-slate-700">
                  Preferred Tenant
                </label>
                <select
                  value={targetTenant}
                  onChange={(e) =>
                    setTargetTenant(e.target.value as TargetTenant)
                  }
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm"
                >
                  {property.target_tenant===null&&<option value="">Not specified</option>}
                  {TARGET_TENANT_OPTIONS.map((tt) => (
                    <option key={tt} value={tt}>
                      {tt}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="text-xs font-bold text-slate-700">
                  Nearby Landmark
                </label>
                <input
                  type="text"
                  value={landmark}
                  onChange={(e) => setLandmark(e.target.value)}
                  placeholder="e.g. Near Collectorate / Bus Stand"
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
                />
              </div>
              <div>
                <label className="text-xs font-bold text-slate-700">
                  Full Address
                </label>
                <input
                  type="text"
                  required={property.full_address!==null}
                  minLength={5}
                  value={fullAddress}
                  onChange={(e) => setFullAddress(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
                />
              </div>
              <RentalLocationPicker point={mapPoint} onChange={p=>{setMapChanged(true);setMapPoint(p);}}/>
            </div>

            <div>
              <label className="text-xs font-bold text-slate-700">
                Description
              </label>
              <textarea
                rows={3}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Floor number, water timings, nearby schools, rules..."
                className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
              />
            </div>

            <div className="rounded-2xl bg-canvas p-4">
              <p className="text-xs font-bold text-slate-700">Amenities</p>
              <div className="mt-2 grid gap-2 sm:grid-cols-2">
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
                    {item.labelEn}
                  </label>
                ))}
              </div>
            </div>
          </div>

          {/* Images & Walkthrough Video Editor */}
          <div className="space-y-4 border-t border-slate-200 pt-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-sm font-extrabold text-slate-900">
                2. Property Photos ({images.length}/20)
              </h3>
              <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl bg-brand-700 px-4 py-1.5 text-xs font-bold text-white transition hover:bg-brand-600">
                <Upload className="h-3.5 w-3.5" />
                {uploadingMedia ? "Uploading..." : "Upload Photos"}
                <input
                  type="file"
                  multiple
                  accept="image/jpeg,image/png,image/webp"
                  onChange={handlePhotoFiles}
                  className="hidden"
                />
              </label>
            </div>

            {images.length > 0 ? (
              <div className="grid gap-3 sm:grid-cols-3">
                {images.map((url, idx) => (
                  <div
                    key={`${url}-${idx}`}
                    className="group relative overflow-hidden rounded-2xl border border-slate-200 bg-stone-50"
                  >
                    <img
                      src={url}
                      alt={`Property photo ${idx + 1}`}
                      className="h-32 w-full object-cover"
                    />
                    {idx === 0 && (
                      <span className="absolute left-2 top-2 inline-flex items-center gap-1 rounded-full bg-saffron-400 px-2 py-0.5 text-[10px] font-extrabold text-slate-950 shadow">
                        <Star className="h-3 w-3" /> Cover
                      </span>
                    )}
                    <div className="flex items-center justify-between gap-1 border-t border-slate-200 bg-white px-2 py-1.5">
                      <div className="flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => moveImage(idx, -1)}
                          disabled={idx === 0}
                          className="rounded p-1 text-slate-500 hover:bg-stone-100 disabled:opacity-30"
                          title="Move left"
                        >
                          <ChevronLeft className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => moveImage(idx, 1)}
                          disabled={idx === images.length - 1}
                          className="rounded p-1 text-slate-500 hover:bg-stone-100 disabled:opacity-30"
                          title="Move right"
                        >
                          <ChevronRight className="h-3.5 w-3.5" />
                        </button>
                        {idx > 0 && (
                          <button
                            type="button"
                            onClick={() => makeCover(idx)}
                            className="rounded px-1.5 py-0.5 text-[10px] font-bold text-brand-700 hover:bg-brand-50"
                          >
                            Set Cover
                          </button>
                        )}
                      </div>
                      <button
                        type="button"
                        onClick={() => removeImage(idx)}
                        className="rounded p-1 text-red-600 hover:bg-red-50"
                        title="Remove photo"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="rounded-2xl border border-dashed border-stone-300 bg-canvas p-6 text-center text-xs text-slate-500">
                <ImagePlus className="mx-auto h-6 w-6 text-slate-400" />
                <p className="mt-1">No photos attached yet. Upload or add a URL below.</p>
              </div>
            )}

            {/* Add by URL */}
            <div className="flex flex-wrap gap-2">
              <div className="relative min-w-0 flex-1">
                <Link2 className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
                <input
                  type="text"
                  value={imageUrlInput}
                  onChange={(e) => setImageUrlInput(e.target.value)}
                  placeholder="Paste image URL (https://... or /demo/...)"
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 py-2.5 pl-9 pr-3 text-xs focus:border-brand-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-brand-200"
                />
              </div>
              <button
                type="button"
                onClick={handleAddImageUrl}
                className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-bold text-slate-700 hover:bg-stone-100"
              >
                Add URL
              </button>
            </div>

            {/* Quick Sample Picker */}
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-[11px] font-semibold text-slate-500">
                Quick add sample photo:
              </span>
              {SAMPLE_GALLERY.map((sample) => (
                <button
                  key={sample.url}
                  type="button"
                  onClick={() =>
                    setImages((prev) =>
                      prev.includes(sample.url) || prev.length >= maxPhotos
                        ? prev
                        : [...prev, sample.url]
                    )
                  }
                  className="rounded-full border border-slate-200 bg-canvas px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-brand-50 hover:text-brand-700"
                >
                  + {sample.label}
                </button>
              ))}
            </div>

            {/* Walkthrough Video */}
            <div className="rounded-2xl bg-canvas p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <label className="flex items-center gap-1.5 text-xs font-bold text-slate-700">
                  <Video className="h-3.5 w-3.5 text-brand-600" />
                  Walkthrough Video URL (Optional) {tier === "Free" ? "— paid plans only; clear old video to renew Free" : ""}
                </label>
                <label className="inline-flex cursor-pointer items-center gap-1 text-[11px] font-bold text-brand-700 hover:underline">
                  <Upload className="h-3 w-3" /> Upload Video File
                  <input
                    type="file"
                    accept="video/mp4,video/webm,video/quicktime"
                    disabled={tier === "Free"}
                    onChange={handleVideoFile}
                    className="hidden"
                  />
                </label>
              </div>
              <input
                type="text"
                value={videoUrl}
                onChange={(e) => setVideoUrl(e.target.value)}
                placeholder="https://... (MP4/WebM walkthrough URL)"
                className="mt-2 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
              />
            </div>
          </div>

          <div className="sticky bottom-0 flex flex-wrap items-center justify-end gap-2 border-t border-slate-200 bg-white pt-4">
            <button
              type="button"
              onClick={onClose}
              className="rounded-full border border-slate-200 min-h-11 px-4 sm:px-5 py-2.5 text-xs font-bold text-slate-600 hover:bg-stone-100"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving || uploadingMedia}
              className="inline-flex items-center gap-2 rounded-xl bg-brand-700 min-h-11 px-4 sm:px-6 py-2.5 text-xs font-bold text-white shadow-sm transition hover:bg-brand-600 disabled:opacity-60"
            >
              <Save className="h-3.5 w-3.5" />
              {saving ? "Saving Changes..." : "Save Changes"}
            </button>
          </div>
        </form>
      </div>
    </ResponsiveDialog>
  );
}

