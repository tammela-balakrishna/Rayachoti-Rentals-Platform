"""Domain constants for Rayachoti localities, media rules, and owner plans."""

from dataclasses import dataclass

from app.config import settings


@dataclass(frozen=True)
class NeighborhoodInfo:
    """Curated locality metadata for Rayachoti, Annamayya District."""

    slug: str
    name_en: str
    name_te: str
    zone: str
    popular_landmarks: tuple[str, ...]


RAYACHOTI_NEIGHBORHOODS: tuple[NeighborhoodInfo, ...] = (
    NeighborhoodInfo(
        slug="sn-colony",
        name_en="S.N. Colony",
        name_te="ఎస్.ఎన్. కాలనీ",
        zone="Residential",
        popular_landmarks=("S.N. Colony Secretariat", "Local Temples"),
    ),
    NeighborhoodInfo(
        slug="rtc-bus-stand-area",
        name_en="RTC Bus Stand Area",
        name_te="ఆర్టీసీ బస్టాండ్ ప్రాంతం",
        zone="Central",
        popular_landmarks=("APSRTC Bus Stand", "Main Bazar"),
    ),
    NeighborhoodInfo(
        slug="kothapeta-kothapalli",
        name_en="Kothapeta / Kothapalli",
        name_te="కొత్తపేట / కొత్తపల్లి",
        zone="Central",
        popular_landmarks=("Ramalayam", "Market Area"),
    ),
    NeighborhoodInfo(
        slug="masapeta",
        name_en="Masapeta",
        name_te="మాసాపేట",
        zone="Central",
        popular_landmarks=("Masapeta Ward Secretariat", "Town Center"),
    ),
    NeighborhoodInfo(
        slug="bethal-colony",
        name_en="Bethal Colony",
        name_te="బేతల్ కాలనీ",
        zone="Residential",
        popular_landmarks=("Community Health Centre", "Residential Layout"),
    ),
    NeighborhoodInfo(
        slug="reddies-colony",
        name_en="Reddies Colony",
        name_te="రెడ్డీస్ కాలనీ",
        zone="Residential",
        popular_landmarks=("Municipal Ward Zone", "Schools"),
    ),
    NeighborhoodInfo(
        slug="mahaboob-nagar",
        name_en="Mahaboob Nagar",
        name_te="మహబూబ్ నగర్",
        zone="Residential",
        popular_landmarks=("Mahaboob Basha Street", "Central Mosque"),
    ),
    NeighborhoodInfo(
        slug="chennamukkapalle",
        name_en="Chennamukkapalle",
        name_te="చెన్నముక్కపల్లె",
        zone="Growth Corridor",
        popular_landmarks=("Outskirt Growth Corridor", "Bypass Road"),
    ),
    NeighborhoodInfo(
        slug="abbavaram",
        name_en="Abbavaram",
        name_te="అబ్బవరం",
        zone="Growth Corridor",
        popular_landmarks=("D. Abbavaram Border", "Highway Approach"),
    ),
    NeighborhoodInfo(
        slug="madanapalle-road",
        name_en="Madanapalle Road",
        name_te="మదనపల్లె రోడ్",
        zone="Growth Corridor",
        popular_landmarks=("Madanapalle Highway", "Colleges & Commercials"),
    ),
    NeighborhoodInfo(
        slug="kadapa-road",
        name_en="Kadapa Road",
        name_te="కడప రోడ్",
        zone="Growth Corridor",
        popular_landmarks=("Kadapa Highway", "Annamayya Collectorate Route"),
    ),
    NeighborhoodInfo(
        slug="galiveedu-road",
        name_en="Galiveedu Road",
        name_te="గాలివీడు రోడ్",
        zone="Growth Corridor",
        popular_landmarks=("Galiveedu Junction", "Residential Layouts"),
    ),
)

NEIGHBORHOOD_NAMES: set[str] = {n.name_en for n in RAYACHOTI_NEIGHBORHOODS}

ALLOWED_IMAGE_MIME_TYPES: set[str] = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_VIDEO_MIME_TYPES: set[str] = {"video/mp4", "video/webm", "video/quicktime"}
MAX_IMAGE_SIZE_BYTES: int = 5 * 1024 * 1024   # 5 MB
MAX_VIDEO_SIZE_BYTES: int = 50 * 1024 * 1024  # 50 MB


def get_owner_plans() -> list[dict]:
    """Return authoritative owner plan definitions from server config."""
    return [
        {
            "tier": "Free",
            "name_en": "Basic Free Listing",
            "name_te": "ఉచిత లిస్టింగ్",
            "price_paise": 0,
            "price_inr": 0,
            "duration_days": settings.FREE_PLAN_DURATION_DAYS,
            "max_photos": 5,
            "video_allowed": False,
            "verified_badge": False,
            "priority_rank": 3,
            "features": [
                "Up to 1 active free listing per phone number",
                "Up to 5 property photos",
                "Standard search listing for 30 days",
            ],
        },
        {
            "tier": "Boost",
            "name_en": "Premium Boost Plan",
            "name_te": "ప్రీమియం బూస్ట్ ప్లాన్",
            "price_paise": settings.BOOST_PLAN_PRICE_PAISE,
            "price_inr": settings.BOOST_PLAN_PRICE_PAISE // 100,
            "duration_days": settings.BOOST_PLAN_DURATION_DAYS,
            "max_photos": 12,
            "video_allowed": True,
            "verified_badge": False,
            "priority_rank": 2,
            "features": [
                "Priority placement above all Free listings",
                "Featured Boost badge across Rayachoti searches",
                "Up to 12 photos + 1 walkthrough video",
                "Owner lead & phone reveal insights",
            ],
        },
        {
            "tier": "Assisted",
            "name_en": "Assisted Field Plan",
            "name_te": "అసిస్టెడ్ ఫీల్డ్ ప్లాన్",
            "price_paise": settings.ASSISTED_PLAN_PRICE_PAISE,
            "price_inr": settings.ASSISTED_PLAN_PRICE_PAISE // 100,
            "duration_days": settings.ASSISTED_PLAN_DURATION_DAYS,
            "max_photos": 20,
            "video_allowed": True,
            "verified_badge": True,
            "priority_rank": 1,
            "features": [
                "Top #1 priority ranking across Rayachoti",
                "Bala Tech Field Agent on-site physical verification",
                "Official 'Bala Tech Verified' badge",
                "Professional photo & walkthrough video shoot",
                "Dedicated tenant callback coordination",
            ],
        },
    ]

# Stable keys used by property creation and public search filters.
SEARCH_AMENITIES = frozenset({"water_24x7", "bike_parking", "car_parking", "power_backup", "cctv"})
