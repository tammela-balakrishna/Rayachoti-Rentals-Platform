"""Transaction-local lead creation and bounded reminder jobs."""
import uuid
from datetime import timedelta
from sqlalchemy import select, func
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from app.models.base import utc_now
from app.models.rental_operations import RentalLead, RentInvoice, RentPayment, Tenancy
from app.models.property import Property
from app.models.user import User
from app.services.notification_service import notify


async def ensure_lead(db, pid, tid):
    insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else pg_insert
    now = utc_now()
    stmt = insert(RentalLead.__table__).values(id=uuid.uuid4(), property_id=pid, tenant_id=tid, status="new", created_at=now, updated_at=now)
    await db.execute(stmt.on_conflict_do_nothing(index_elements=["property_id", "tenant_id"]))


async def rental_reminders(db, now):
    """One reminder per follow-up date and invoice; do not send private content."""
    today=(now+timedelta(hours=5,minutes=30)).date()
    leads=(await db.execute(select(RentalLead,Property.owner_id).join(Property,Property.id==RentalLead.property_id).join(User,User.id==Property.owner_id).where(
        User.is_active.is_(True),RentalLead.status.not_in(["closed","converted"]),
        RentalLead.next_follow_up_at<=now,RentalLead.follow_up_notified_at.is_(None)
    ).order_by(RentalLead.next_follow_up_at).limit(100))).all()
    for lead,owner_id in leads:
        # Stable key is specific to the current follow-up; retain the scheduled date.
        await notify(db,[owner_id],f"lead-followup:{lead.id}:{lead.next_follow_up_at.isoformat()}","lead_followup","/rental-workspace?tab=leads")
        lead.follow_up_notified_at=now
    paid=select(func.coalesce(func.sum(RentPayment.amount_paise),0)).where(RentPayment.invoice_id==RentInvoice.id,RentPayment.status=="confirmed").correlate(RentInvoice).scalar_subquery()
    # Use a bounded due-date window. Notification event keys deduplicate retries.
    rows=(await db.execute(select(RentInvoice,Tenancy.tenant_id).join(Tenancy,Tenancy.id==RentInvoice.tenancy_id).join(User,User.id==Tenancy.tenant_id).where(
        User.is_active.is_(True),RentInvoice.due_date>=today-timedelta(days=3),RentInvoice.due_date<=today+timedelta(days=2),
        paid<RentInvoice.amount_paise,RentInvoice.reminder_sent_at.is_(None)
    ).order_by(RentInvoice.due_date,RentInvoice.id).limit(100))).all()
    for invoice,tenant_id in rows:
        await notify(db,[tenant_id],f"rent-due:{invoice.id}","rent_due","/rental-workspace?tab=rent")
        invoice.reminder_sent_at=now
    return len(leads)+len(rows)


async def ensure_rent_invoice(db, tenancy, month, *, automatic=False):
    """Idempotent insert under the calling transaction's tenancy lock."""
    invoice=await db.scalar(select(RentInvoice).where(RentInvoice.tenancy_id==tenancy.id,RentInvoice.billing_month==month))
    if invoice is not None:
        return invoice, False
    due=month.replace(day=tenancy.due_day)
    if automatic:
        # First/last partial months use the full agreed amount; never silently prorate.
        due=max(due,tenancy.start_date)
        if tenancy.end_date:
            due=min(due,tenancy.end_date)
    invoice=RentInvoice(tenancy_id=tenancy.id,billing_month=month,due_date=due,amount_paise=tenancy.monthly_rent_paise)
    db.add(invoice)
    await db.flush()
    await notify(db,[tenancy.tenant_id],f"rent:{invoice.id}","rent_invoice","/rental-workspace?tab=rent")
    return invoice, True


async def generate_monthly_invoices(db, now, limit=100):
    """Create only the current IST billing month for expressly enabled active tenancies.

    No backfill, charges, historical updates or post-end invoices. Existing
    manual records win. Lock the tenancy just as the manual creation route does.
    """
    from sqlalchemy import or_
    today=(now+timedelta(hours=5,minutes=30)).date()
    month=today.replace(day=1)
    owner_active=select(User.id).where(User.id==Tenancy.owner_id,User.is_active.is_(True)).exists()
    tenant_active=select(User.id).where(User.id==Tenancy.tenant_id,User.is_active.is_(True)).exists()
    exists=select(RentInvoice.id).where(RentInvoice.tenancy_id==Tenancy.id,RentInvoice.billing_month==month).exists()
    rows=(await db.scalars(select(Tenancy).where(
        Tenancy.auto_invoice_enabled.is_(True),Tenancy.status=="active",
        Tenancy.tenant_confirmed_at.is_not(None),Tenancy.start_date<=today,
        or_(Tenancy.end_date.is_(None),Tenancy.end_date>=today),
        owner_active,tenant_active,~exists
    ).order_by(Tenancy.id).limit(limit).with_for_update(of=Tenancy,skip_locked=True))).all()
    count=0
    for row in rows:
        _,created=await ensure_rent_invoice(db,row,month,automatic=True)
        count+=int(created)
    return count


async def agreement_facts(db, row, prop=None):
    """Use only stored terms and existing application identity, never invent legal clauses."""
    prop=prop or await db.get(Property,row.property_id)
    landlord=await db.get(User,row.owner_id)
    renter=await db.get(User,row.tenant_id)
    from app.services.property_service import aware
    return {"tenancy_id":str(row.id),"owner_name":landlord.name,"tenant_name":renter.name,
        "property_title":prop.title,"property_address":prop.full_address,
        "monthly_rent_paise":row.monthly_rent_paise,"deposit_paise":row.deposit_paise,
        "start_date":row.start_date.isoformat(),"end_date":row.end_date.isoformat() if row.end_date else None,
        "due_day":row.due_day,"terms":row.terms,"auto_invoice_enabled":row.auto_invoice_enabled,
        "confirmed_at":aware(row.tenant_confirmed_at).isoformat() if row.tenant_confirmed_at else None}
