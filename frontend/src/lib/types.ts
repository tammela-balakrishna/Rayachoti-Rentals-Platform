export type UserRole = "tenant" | "landlord" | "field_agent" | "admin";
export type BHKType = "1BHK" | "2BHK" | "3BHK" | "4BHK+" | "Single Room" | "Studio / 1RK" | "PG / Hostel" | "Shop" | "Office" | "Godown" | "Commercial";
export type TargetTenant = "Family" | "Bachelors" | "Students" | "Any";
export type FurnishingType = "Unfurnished" | "Semi-Furnished" | "Fully Furnished";
export type PlanTier = "Free" | "Boost" | "Assisted";

export interface UserPublic {
  id: string;
  name: string;
  phone: string | null;
  email: string | null;
  role: UserRole;
  is_phone_verified: boolean;
  preferred_lang: string;
  created_at: string;
  is_active?: boolean;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: UserPublic;
}

export interface PropertyOwnerSummary {
  id: string;
  name: string;
  is_phone_verified: boolean;
}

export interface PropertySummary {
  id: string;
  owner_id: string;
  slug: string;
  title: string;
  rent_amount: number;
  security_deposit: number | null;
  bhk_type: BHKType;
  target_tenant: TargetTenant | null;
  furnishing: FurnishingType | null;
  neighborhood: string;
  landmark: string | null;
  images: string[];
  video_url: string | null;
  amenities: Record<string, boolean>;
  is_verified: boolean;
  plan_tier: PlanTier;
  is_active: boolean;
  plan_expires_at: string | null;
  rental_status?: "available" | "rented" | "temporarily_unavailable";
  available_from?: string | null;
  availability_state?: "available_now" | "upcoming" | "confirmation_pending" | "rented" | "unavailable";
  availability_confirmed_at?: string | null;
  availability_expires_at?: string | null;
  view_count: number;
  created_at: string;
  owner: PropertyOwnerSummary;
}

export interface PublicPropertyDetail extends PropertySummary {
  description: string | null;
  updated_at: string;
}

export interface PropertyDetail extends PublicPropertyDetail {
  full_address: string | null;
  latitude: number | null;
  longitude: number | null;
  updated_at: string;
}

export interface OwnerPropertyStats extends PropertyDetail {
  inquiry_count: number;
}

export interface PropertyListResponse {
  items: PropertySummary[];
  total: number;
  verified_total?: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface OwnerPlan {
  tier: PlanTier;
  name_en: string;
  name_te: string;
  price_paise: number;
  price_inr: number;
  duration_days: number;
  max_photos: number;
  video_allowed: boolean;
  verified_badge: boolean;
  priority_rank: number;
  features: string[];
}

export interface ContactRevealResponse {
  property_id: string;
  owner_name: string;
  owner_phone: string;
  whatsapp_url: string;
  inquiry_id: string;
}

export interface FieldVerificationTask {
  id: string;
  property_id: string;
  requested_by_id: string;
  assigned_agent_id: string | null;
  property_title?: string | null;
  property_neighborhood?: string | null;
  assigned_agent_name?: string | null;
  status: "Requested" | "Assigned" | "Visited" | "Verified" | "Rejected";
  visit_notes: string | null;
  scheduled_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface AdminUserStats extends UserPublic {
  property_count: number;
  inquiry_count: number;
  assigned_verification_count: number;
}

export interface AdminOverview {
  total_users: number;
  tenants_count: number;
  landlords_count: number;
  field_agents_count: number;
  admins_count: number;
  total_properties: number;
  verified_properties: number;
  pending_verifications: number;
}

