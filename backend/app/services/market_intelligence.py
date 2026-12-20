"""Bounded, anonymized platform activity — never a town-wide demand estimate."""
from collections import Counter, defaultdict
from datetime import timedelta
from statistics import median
from sqlalchemy import select, func, or_
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from app.constants import RAYACHOTI_NEIGHBORHOODS
from app.models.property import Property, BHKType
from app.models.rental_requirement import RentalRequirement as Req, RentalRequirementOffer as Offer
from app.models.user import User, UserRole
from app.models.market_intelligence import SearchTrend
from app.models.market import VacancyReport
from app.services.property_service import public_conditions, local_date, locality_aliases
from app.models.base import utc_now
from app.services.discovery_service import in_area

AREAS={a.slug:a for a in RAYACHOTI_NEIGHBORHOODS}
COMMERCIAL={BHKType.SHOP.value,BHKType.OFFICE.value,BHKType.GODOWN.value,BHKType.COMMERCIAL.value}
MIN_CELL=3
MAX_SAMPLE=10000

def suppress(n):
    return n if n==0 or n>=MIN_CELL else None


async def track_search(db, result):
    """Only coarse structured filters from authenticated AI/search interpretation."""
    table=SearchTrend.__table__
    insert=sqlite_insert if db.get_bind().dialect.name=="sqlite" else pg_insert
    await db.execute(insert(table).values(day=local_date(utc_now()),neighborhood_slug=result.neighborhood or "any",
        bhk_type=result.bhk_type.value if result.bhk_type else "any",searches=1).on_conflict_do_update(
        index_elements=[table.c.day,table.c.neighborhood_slug,table.c.bhk_type],set_={"searches":table.c.searches+1}))
    await db.commit()


async def demand_snapshot(db,days):
    now=utc_now();start=now-timedelta(days=days)
    # One count per submitted requirement (not distinct people). No IDs or free text returned.
    reqs=(await db.execute(select(Req.neighborhood_slug,Req.bhk_type,Req.max_rent,Req.created_at,
        (Req.closed_at.is_(None)&(Req.expires_at>now)).label("open"),
        (~select(Offer.id).where(Offer.requirement_id==Req.id).exists()).label("no_offer"))
        .join(User,User.id==Req.tenant_id).where(User.is_active.is_(True),User.role==UserRole.TENANT,Req.created_at>=start)
        .order_by(Req.created_at.desc(),Req.id).limit(MAX_SAMPLE+1))).all()
    supply=(await db.execute(select(Property.neighborhood,Property.bhk_type,Property.rent_amount,Property.latitude,Property.longitude)
        .where(*public_conditions(now)).order_by(Property.id).limit(MAX_SAMPLE+1))).all()
    truncated=len(reqs)>MAX_SAMPLE or len(supply)>MAX_SAMPLE
    reqs=reqs[:MAX_SAMPLE];supply=supply[:MAX_SAMPLE]
    locality=Counter();types=Counter();budget=Counter();category=Counter();weekly=Counter();open_by_area=Counter()
    for r in reqs:
        a=r.neighborhood_slug or "any";locality[a]+=1;types[r.bhk_type]+=1
        category["commercial" if r.bhk_type in COMMERCIAL else "residential"]+=1
        band="under_5000" if r.max_rent<5000 else "5000_9999" if r.max_rent<10000 else "10000_19999" if r.max_rent<20000 else "20000_plus"
        budget[band]+=1
        # Stable calendar week in Asia/Kolkata; no exact timestamps returned.
        day=local_date(r.created_at)
        weekly[(day-timedelta(days=day.weekday())).isoformat()]+=1
        if r.open:open_by_area[a]+=1
    rents=defaultdict(list);sup_types=Counter();positions=defaultdict(list)
    for area,kind,rent,lat,lon in supply:
        slug=next((a for a in AREAS if area.strip().casefold() in locality_aliases(a)),"other")
        rents[slug].append(rent);sup_types[kind.value if hasattr(kind,"value") else str(kind)]+=1
        if slug in AREAS and lat is not None and lon is not None and in_area(lat,lon):
            positions[slug].append((round(lat,2),round(lon,2)))
    def map_position(slug):
        cells=positions[slug]
        if not cells: return None
        # Use the most common already-public coarse cell, never a precise address.
        lat,lon=Counter(cells).most_common(1)[0][0]
        return {"lat":lat,"lon":lon,"source":"public_listing_grid"}
    trends=(await db.execute(select(SearchTrend.neighborhood_slug,func.sum(SearchTrend.searches))
        .where(SearchTrend.day>=local_date(start)).group_by(SearchTrend.neighborhood_slug))).all()
    trend=dict(trends)
    return {"period_days":days,"from":start.date(),"through":local_date(now),"sample_size":suppress(len(reqs)),
        "sample_truncated":truncated,"privacy_minimum":MIN_CELL,"sources":["Recorded rental requirements in the chosen period","Currently public available-now listings","Authenticated smart-search requests (not unique people)"],
        "open_without_offer":suppress(sum(1 for r in reqs if r.open and r.no_offer)),
        "localities":[{"slug":slug,"demand":suppress(locality[slug]),"open":suppress(open_by_area[slug]),
            "supply":len(rents[slug]),"map_position":map_position(slug),"rent_min":min(rents[slug]) if rents[slug] else None,
            "rent_max":max(rents[slug]) if rents[slug] else None,"rent_median":median(rents[slug]) if rents[slug] else None,
            "search_requests":suppress(int(trend.get(slug,0)))} for slug in [*AREAS,"any","other"]],
        "types":[{"type":kind.value,"demand":suppress(types[kind.value]),"supply":sup_types[kind.value]} for kind in BHKType],
        "budget_bands":[{"band":b,"demand":suppress(budget[b])} for b in ("under_5000","5000_9999","10000_19999","20000_plus")],
        "categories":[{"category":k,"demand":suppress(category[k])} for k in ("residential","commercial")],
        "weekly":[{"week":w,"demand":suppress(n)} for w,n in sorted(weekly.items())]}

async def record_provider_response(db,feature,source):
    """Bounded labels only, no raw prompts, personal data or provider credentials."""
    from app.models.market_intelligence import ProviderUsage
    table=ProviderUsage.__table__
    insert=sqlite_insert if db.get_bind().dialect.name=="sqlite" else pg_insert
    await db.execute(insert(table).values(day=local_date(utc_now()),feature=feature,source=source,responses=1)
        .on_conflict_do_update(index_elements=[table.c.day,table.c.feature,table.c.source],set_={"responses":table.c.responses+1}))
    await db.commit()
