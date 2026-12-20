import type { BHKType, FurnishingType, TargetTenant } from "./types";

export interface NeighborhoodItem {
  slug: string;
  nameEn: string;
  nameTe: string;
  zone: string;
  landmarks: string[];
}

export const RAYACHOTI_NEIGHBORHOODS: NeighborhoodItem[] = [
  {
    slug: "sn-colony",
    nameEn: "S.N. Colony",
    nameTe: "ఎస్.ఎన్. కాలనీ",
    zone: "Residential",
    landmarks: ["S.N. Colony Secretariat", "Local Temples"],
  },
  {
    slug: "rtc-bus-stand-area",
    nameEn: "RTC Bus Stand Area",
    nameTe: "ఆర్టీసీ బస్టాండ్ ప్రాంతం",
    zone: "Central",
    landmarks: ["APSRTC Bus Stand", "Main Bazar"],
  },
  {
    slug: "kothapeta-kothapalli",
    nameEn: "Kothapeta / Kothapalli",
    nameTe: "కొత్తపేట / కొత్తపల్లి",
    zone: "Central",
    landmarks: ["Ramalayam", "Market Area"],
  },
  {
    slug: "masapeta",
    nameEn: "Masapeta",
    nameTe: "మాసాపేట",
    zone: "Central",
    landmarks: ["Masapeta Ward Secretariat", "Town Center"],
  },
  {
    slug: "bethal-colony",
    nameEn: "Bethal Colony",
    nameTe: "బేతల్ కాలనీ",
    zone: "Residential",
    landmarks: ["Community Health Centre", "Residential Layout"],
  },
  {
    slug: "reddies-colony",
    nameEn: "Reddies Colony",
    nameTe: "రెడ్డీస్ కాలనీ",
    zone: "Residential",
    landmarks: ["Municipal Ward Zone", "Schools"],
  },
  {
    slug: "mahaboob-nagar",
    nameEn: "Mahaboob Nagar",
    nameTe: "మహబూబ్ నగర్",
    zone: "Residential",
    landmarks: ["Mahaboob Basha Street", "Central Mosque"],
  },
  {
    slug: "chennamukkapalle",
    nameEn: "Chennamukkapalle",
    nameTe: "చెన్నముక్కపల్లె",
    zone: "Growth Corridor",
    landmarks: ["Outskirt Growth Corridor", "Bypass Road"],
  },
  {
    slug: "abbavaram",
    nameEn: "Abbavaram",
    nameTe: "అబ్బవరం",
    zone: "Growth Corridor",
    landmarks: ["D. Abbavaram Border", "Highway Approach"],
  },
  {
    slug: "madanapalle-road",
    nameEn: "Madanapalle Road",
    nameTe: "మదనపల్లె రోడ్",
    zone: "Growth Corridor",
    landmarks: ["Madanapalle Highway", "Colleges & Commercials"],
  },
  {
    slug: "kadapa-road",
    nameEn: "Kadapa Road",
    nameTe: "కడప రోడ్",
    zone: "Growth Corridor",
    landmarks: ["Kadapa Highway", "Annamayya Collectorate Route"],
  },
  {
    slug: "galiveedu-road",
    nameEn: "Galiveedu Road",
    nameTe: "గాలివీడు రోడ్",
    zone: "Growth Corridor",
    landmarks: ["Galiveedu Junction", "Residential Layouts"],
  },
];

export const BHK_OPTIONS: BHKType[] = [
  "1BHK",
  "2BHK",
  "3BHK",
  "4BHK+",
  "Single Room",
  "Studio / 1RK",
  "PG / Hostel",
  "Shop",
  "Office",
  "Godown",
  "Commercial",
];

export const TARGET_TENANT_OPTIONS: TargetTenant[] = [
  "Any",
  "Family",
  "Bachelors",
  "Students",
];

export const FURNISHING_OPTIONS: FurnishingType[] = [
  "Unfurnished",
  "Semi-Furnished",
  "Fully Furnished",
];

export const AMENITY_KEYS: { key: string; labelEn: string; labelTe: string }[] = [
  { key: "water_24x7", labelEn: "24x7 Borewell / Municipal Water", labelTe: "24x7 నీటి సౌకర్యం" },
  { key: "bike_parking", labelEn: "Two-Wheeler Parking", labelTe: "బైక్ పార్కింగ్" },
  { key: "car_parking", labelEn: "Car Parking", labelTe: "కార్ పార్కింగ్" },
  { key: "power_backup", labelEn: "Inverter / Power Backup", labelTe: "పవర్ బ్యాకప్" },
  { key: "cctv", labelEn: "CCTV Security", labelTe: "సీసీటీవీ భద్రత" },
];

const inrFormatter = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 0,
});

export function formatINR(amount: number): string {
  return inrFormatter.format(amount);
}

export function findNeighborhoodBySlug(slug: string): NeighborhoodItem | undefined {
  return RAYACHOTI_NEIGHBORHOODS.find((n) => n.slug === slug.toLowerCase());
}

export const RENTAL_TYPE_TELUGU: Record<BHKType, string> = {
  "1BHK": "1BHK", "2BHK": "2BHK", "3BHK": "3BHK", "4BHK+": "4BHK+",
  "Single Room": "ఒక గది", "Studio / 1RK": "స్టూడియో / 1RK",
  "PG / Hostel": "పీజీ / హాస్టల్", "Shop": "దుకాణం", "Office": "కార్యాలయం",
  "Godown": "గోదాము", "Commercial": "వాణిజ్య స్థలం",
};

export function rentalTypeLabel(type: BHKType, lang: "en" | "te"): string {
  return lang === "te" ? RENTAL_TYPE_TELUGU[type] : type;
}
