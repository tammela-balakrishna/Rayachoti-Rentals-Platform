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
