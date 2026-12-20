"""Bounded scheduled digests. No push provider is needed for the in-app inbox."""
from datetime import timedelta, timezone
from sqlalchemy import select, func
from app.models.market_automation import DigestPreference,DigestIssue,DigestSeen
from app.models.user import User,UserRole
from app.models.property import Property
from app.models.base import utc_now
from app.database import AsyncSessionLocal
from app.services.property_service import public_conditions,locality_aliases,aware
from app.services.notification_service import notify
IST=timezone(timedelta(hours=5,minutes=30))

def is_quiet(pref, now):
    h=aware(now).astimezone(IST).hour
    a,b=pref.quiet_start,pref.quiet_end
    return (a<=h<b if a<b else h>=a or h<b) if a!=b else False

def next_allowed(pref,now):
    local=aware(now).astimezone(IST)
    if not is_quiet(pref,local): return now
    end=local.replace(hour=pref.quiet_end,minute=0,second=0,microsecond=0)
    return end+timedelta(days=1) if end<=local else end

def next_period(pref,now):
    return next_allowed(pref, now+timedelta(days=7 if pref.cadence=="weekly" else 1))

async def generate_digests(db,now):
    prefs=(await db.scalars(select(DigestPreference).join(User,User.id==DigestPreference.user_id)
        .where(DigestPreference.enabled.is_(True),DigestPreference.next_run_at<=now,
               User.is_active.is_(True),User.role==UserRole.TENANT)
        .order_by(DigestPreference.next_run_at).limit(50).with_for_update(of=DigestPreference,skip_locked=True))).all()
    count=0
    for pref in prefs:
        if is_quiet(pref,now):
            pref.next_run_at=next_allowed(pref,now);continue
        conditions=[*public_conditions(now),~select(DigestSeen.property_id).where(
            DigestSeen.user_id==pref.user_id,DigestSeen.property_id==Property.id,
            DigestSeen.cycle==Property.availability_cycle).exists()]
        if pref.neighborhood_slug: conditions.append(func.lower(func.trim(Property.neighborhood)).in_(locality_aliases(pref.neighborhood_slug)))
        if pref.bhk_type: conditions.append(Property.bhk_type==pref.bhk_type)
        if pref.max_rent: conditions.append(Property.rent_amount<=pref.max_rent)
        if pref.amenities:
            conditions.extend(Property.amenities[key].as_boolean().is_(True) for key in pref.amenities)
        props=(await db.scalars(select(Property).where(*conditions).order_by(
            Property.availability_confirmed_at.desc(),Property.id).limit(20))).all()
        if props:
            issue=DigestIssue(user_id=pref.user_id,property_ids=[str(p.id) for p in props]);db.add(issue)
            await db.flush()
            for prop in props: db.add(DigestSeen(user_id=pref.user_id,property_id=prop.id,cycle=prop.availability_cycle))
            await notify(db,[pref.user_id],"digest:"+str(issue.id),"rental_digest","/digest")
            count+=1
        pref.last_run_at=now;pref.next_run_at=next_period(pref,now)
    await db.flush()
    return count

async def dispatch_digests():
    async with AsyncSessionLocal() as db:
        count=await generate_digests(db,utc_now())
        await db.commit()
        return count
