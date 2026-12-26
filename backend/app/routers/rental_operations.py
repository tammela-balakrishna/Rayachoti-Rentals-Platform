"""Authenticated post-discovery workflows. IDs are always scoped to the actor."""
from datetime import date, timedelta
from typing import Literal
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, or_, func, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.base import utc_now
from app.models.property import Property, BHKType, FurnishingType, TargetTenant
from app.models.user import User, UserRole
from app.models.rental_operations import (
    RentalLead, LeadEvent, Conversation, Message, PropertyReport, Tenancy,
    RentInvoice, RentPayment, Maintenance, MaintenanceEvent, OwnerDraft,
    Building, BuildingUnit, RentalReview, MaintenanceAttachment,
)
from app.routers.legal import require_current_consent
from app.services.notification_service import notify
from app.services.property_service import discoverable_conditions, local_date, record_lifecycle, close_future_visits
from app.services.auth_rate_limit import rate_limit
from app.services.rental_operations import ensure_lead, ensure_rent_invoice, agreement_facts
from app.utils.deps import require_roles

router = APIRouter(prefix="/rental-operations", tags=["Rental operations"])
participant = require_roles(UserRole.TENANT, UserRole.LANDLORD, UserRole.ADMIN)
owner = require_roles(UserRole.LANDLORD, UserRole.ADMIN)
tenant = require_roles(UserRole.TENANT)
admin = require_roles(UserRole.ADMIN)
consent = [Depends(require_current_consent)]
UUID = uuid.UUID


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class TextInput(Strict):
    content: str = Field(min_length=1, max_length=2000)


def view(row, *fields):
    return {key: getattr(row, key) for key in ("id", "created_at", *fields)}


def missing(message="Record not found."):
    raise HTTPException(404, message)


def conflict(message):
    raise HTTPException(409, message)


async def one(db, model, ident, *filters, lock=False):
    stmt = select(model).where(model.id == ident, *filters)
    row = await db.scalar(stmt.with_for_update() if lock else stmt)
    if row is None:
        missing()
    return row


async def page(db, stmt, model, offset):
    rows = (await db.scalars(stmt.order_by(model.created_at.desc(), model.id).offset(offset).limit(51))).all()
    return rows[:50], len(rows) > 50


async def property_for_owner(db, pid, user, lock=False):
    return await one(db, Property, pid, Property.owner_id == user.id, lock=lock)


def lead_view(row):
    return view(row, "property_id", "tenant_id", "status", "next_follow_up_at", "updated_at")


@router.get("/leads")
async def leads(offset: int = Query(0, ge=0, le=10000), user: User = Depends(owner), db: AsyncSession = Depends(get_db)):
    rows, more = await page(db, select(RentalLead).join(Property, Property.id == RentalLead.property_id).where(Property.owner_id == user.id), RentalLead, offset)
    items = []
    for row in rows:
        prop = await db.get(Property, row.property_id)
        items.append({**lead_view(row), "property_title": prop.title})
    return {"items": items, "has_more": more}


class LeadUpdate(Strict):
    status: Literal["new", "contacted", "visit_scheduled", "negotiation", "closed"] | None = None
    note: str | None = Field(None, max_length=1000)
    follow_up_date: date | None = None
    clear_follow_up: bool = False


@router.patch("/leads/{ident}", dependencies=consent)
async def update_lead(ident: UUID, data: LeadUpdate, user: User = Depends(owner), db: AsyncSession = Depends(get_db)):
    row = await one(db, RentalLead, ident, RentalLead.property_id.in_(select(Property.id).where(Property.owner_id == user.id)), lock=True)
    if data.status and row.status != "converted":
        row.status = data.status
    if data.follow_up_date:
        from datetime import datetime, timezone, timedelta
        if data.follow_up_date < local_date(utc_now()):
            raise HTTPException(422, "Choose today or a future follow-up date.")
        row.follow_up_notified_at = None
        row.next_follow_up_at = datetime.combine(data.follow_up_date, datetime.min.time(), tzinfo=timezone(timedelta(hours=5,minutes=30)))
    elif data.clear_follow_up:
        row.follow_up_notified_at = None
        row.next_follow_up_at = None
    db.add(LeadEvent(lead_id=row.id, actor_id=user.id, event_type="updated", note=data.note))
    await db.commit()
    return lead_view(row)


@router.get("/leads/{ident}/events")
async def lead_events(ident: UUID, offset: int = Query(0, ge=0, le=10000), user: User = Depends(owner), db: AsyncSession = Depends(get_db)):
    await one(db, RentalLead, ident, RentalLead.property_id.in_(select(Property.id).where(Property.owner_id == user.id)))
    rows, more = await page(db, select(LeadEvent).where(LeadEvent.lead_id == ident), LeadEvent, offset)
    return {"items": [view(r, "event_type", "note") for r in rows], "has_more": more}


class StartConversation(Strict):
    property_id: UUID


@router.post("/conversations", dependencies=consent)
async def start_conversation(data: StartConversation, user: User = Depends(tenant), db: AsyncSession = Depends(get_db)):
    await rate_limit(db, "rental-conversation", str(user.id), 20)
    prop = await one(db, Property, data.property_id, *discoverable_conditions(utc_now()), lock=True)
    row = await db.scalar(select(Conversation).where(Conversation.property_id == prop.id, Conversation.tenant_id == user.id, Conversation.owner_id == prop.owner_id))
    if row is None:
        row = Conversation(property_id=prop.id, tenant_id=user.id, owner_id=prop.owner_id)
        db.add(row)
        await db.flush()
        await ensure_lead(db, prop.id, user.id)
    await db.commit()
    return view(row, "property_id", "owner_id", "tenant_id", "blocked_by")


def participant_filter(model, user):
    return model.tenant_id == user.id if user.role == UserRole.TENANT else model.owner_id == user.id


@router.get("/conversations")
async def conversations(offset: int = Query(0, ge=0, le=10000), user: User = Depends(participant), db: AsyncSession = Depends(get_db)):
    rows, more = await page(db, select(Conversation).where(participant_filter(Conversation,user)), Conversation, offset)
    items = []
    for row in rows:
        prop = await db.get(Property,row.property_id)
        other_id = row.owner_id if user.role == UserRole.TENANT else row.tenant_id
        other = await db.get(User,other_id)
        items.append({**view(row,"property_id","tenant_id","owner_id","blocked_by"), "property_title":prop.title, "participant_name":other.name})
    return {"items":items,"has_more":more}


@router.get("/conversations/{ident}/messages")
async def messages(ident: UUID, offset: int = Query(0, ge=0, le=10000), user: User = Depends(participant), db: AsyncSession = Depends(get_db)):
    await one(db, Conversation, ident, participant_filter(Conversation,user))
    rows, more = await page(db, select(Message).where(Message.conversation_id == ident), Message, offset)
    return {"items":[view(r,"sender_id","content","read_at") for r in rows],"has_more":more}


@router.post("/conversations/{ident}/messages", dependencies=consent)
async def send_message(ident: UUID, data: TextInput, user: User = Depends(participant), db: AsyncSession = Depends(get_db)):
    await rate_limit(db,"rental-message",str(user.id),60)
    row = await one(db, Conversation, ident, participant_filter(Conversation,user),lock=True)
    if row.blocked_by:
        conflict("Conversation is blocked.")
    other_id = row.owner_id if user.role == UserRole.TENANT else row.tenant_id
    recipient = await db.get(User,other_id)
    if not recipient or not recipient.is_active:
        conflict("Recipient is unavailable.")
    msg = Message(conversation_id=ident,sender_id=user.id,content=data.content)
    db.add(msg)
    await db.flush()
    await notify(db,[other_id],f"chat:{msg.id}","rental_message","/rental-workspace?tab=messages")
    row.updated_at = utc_now()
    await db.commit()
    return view(msg,"sender_id","content","read_at")


@router.post("/conversations/{ident}/read")
async def mark_read(ident: UUID, user: User = Depends(participant), db: AsyncSession = Depends(get_db)):
    await one(db,Conversation,ident,participant_filter(Conversation,user))
    await db.execute(update(Message).where(Message.conversation_id==ident,Message.sender_id!=user.id,Message.read_at.is_(None)).values(read_at=utc_now()))
    await db.commit()
    return {"ok":True}


@router.post("/conversations/{ident}/block")
async def block(ident: UUID, user: User = Depends(participant), db: AsyncSession = Depends(get_db)):
    row=await one(db,Conversation,ident,participant_filter(Conversation,user),lock=True)
    if row.blocked_by is None:
        row.blocked_by=user.id
    await db.commit()
    return {"ok":True}


class ReportInput(Strict):
    property_id: UUID
    reason: Literal["incorrect_availability","duplicate","incorrect_rent","misleading_photos","suspicious_payment","impersonation","other"]
    description: str = Field(min_length=5,max_length=1000)


@router.post("/property-reports", dependencies=consent)
async def report_property(data: ReportInput,user: User=Depends(participant),db: AsyncSession=Depends(get_db)):
    await rate_limit(db,"listing-report",str(user.id),10)
    prop=await one(db,Property,data.property_id,*discoverable_conditions(utc_now()),lock=True)
    if prop.owner_id==user.id: conflict("You cannot report your own listing.")
    row=await db.scalar(select(PropertyReport).where(PropertyReport.property_id==prop.id,PropertyReport.reporter_id==user.id))
    if row: conflict("You have already reported this listing.")
    row=PropertyReport(property_id=prop.id,reporter_id=user.id,reason=data.reason,description=data.description,status="submitted")
    db.add(row); await db.commit()
    return view(row,"property_id","reason","status")


@router.get("/property-reports")
async def reports(offset:int=Query(0,ge=0,le=10000),user:User=Depends(require_roles(UserRole.TENANT,UserRole.LANDLORD,UserRole.ADMIN)),db:AsyncSession=Depends(get_db)):
    stmt=select(PropertyReport)
    if user.role!=UserRole.ADMIN: stmt=stmt.where(PropertyReport.reporter_id==user.id)
    rows,more=await page(db,stmt,PropertyReport,offset)
    return {"items":[view(r,"property_id","reason","description","status","resolution") for r in rows],"has_more":more}


class ReportResolution(Strict):
    status:Literal["reviewing","resolved","dismissed"]
    resolution:str=Field(min_length=3,max_length=1000)


@router.patch("/property-reports/{ident}", dependencies=consent)
async def review_report(ident:UUID,data:ReportResolution,user:User=Depends(admin),db:AsyncSession=Depends(get_db)):
    row=await one(db,PropertyReport,ident,lock=True)
    row.status=data.status;row.resolution=data.resolution;row.reviewed_by=user.id
    await db.commit()
    return view(row,"status","resolution")


class TenancyInput(Strict):
    lead_id:UUID
    monthly_rent_paise:int=Field(gt=0,le=1_000_000_000)
    deposit_paise:int=Field(ge=0,le=2_000_000_000)
    start_date:date
    end_date:date|None=None
    due_day:int=Field(ge=1,le=28)
    terms:str|None=Field(None,max_length=4000)
    auto_invoice_enabled:bool=False


def tenancy_view(row):
    return view(row,"property_id","owner_id","tenant_id","monthly_rent_paise","deposit_paise","start_date","end_date","due_day","status","tenant_confirmed_at","end_requested_at","terms","auto_invoice_enabled")


@router.post("/tenancies",dependencies=consent)
async def create_tenancy(data:TenancyInput,user:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    lead=await one(db,RentalLead,data.lead_id,RentalLead.property_id.in_(select(Property.id).where(Property.owner_id==user.id)))
    prop=await property_for_owner(db,lead.property_id,user,lock=True)
    if not prop.full_address: raise HTTPException(422,"Confirm the property address before proposing a tenancy.")
    if data.start_date<local_date(utc_now()) or (data.end_date and data.end_date<data.start_date): raise HTTPException(422,"Invalid tenancy dates.")
    existing=await db.scalar(select(Tenancy.id).where(Tenancy.property_id==prop.id,Tenancy.status.in_(["active","pending"])).limit(1))
    if existing: conflict("Resolve the existing tenancy first.")
    row=Tenancy(property_id=prop.id,tenant_id=lead.tenant_id,owner_id=user.id,monthly_rent_paise=data.monthly_rent_paise,deposit_paise=data.deposit_paise,start_date=data.start_date,end_date=data.end_date,due_day=data.due_day,terms=data.terms,status="pending",auto_invoice_enabled=data.auto_invoice_enabled)
    db.add(row);await db.flush()
    await notify(db,[row.tenant_id],f"tenancy:{row.id}","tenancy_proposed","/rental-workspace?tab=tenancies")
    await db.commit()
    return tenancy_view(row)


@router.get("/tenancies")
async def tenancies(offset:int=Query(0,ge=0,le=10000),user:User=Depends(participant),db:AsyncSession=Depends(get_db)):
    rows,more=await page(db,select(Tenancy).where(participant_filter(Tenancy,user)),Tenancy,offset)
    return {"items":[{**tenancy_view(r),"property_title":(await db.get(Property,r.property_id)).title} for r in rows],"has_more":more}


class TenancyAction(Strict):
    action:Literal["accept","decline","withdraw","end_request","confirm_end"]


@router.post("/tenancies/{ident}/action",dependencies=consent)
async def tenancy_action(ident:UUID,data:TenancyAction,user:User=Depends(participant),db:AsyncSession=Depends(get_db)):
    initial=await one(db,Tenancy,ident,participant_filter(Tenancy,user))
    prop=await one(db,Property,initial.property_id,lock=True)
    row=await one(db,Tenancy,ident,participant_filter(Tenancy,user),lock=True)
    action=data.action
    if action=="accept" and user.role==UserRole.TENANT and row.status=="pending":
        if prop.owner_id!=row.owner_id or not prop.is_active or prop.rental_status!="available": conflict("Listing is no longer available.")
        if not prop.full_address: conflict("Confirm the property address before accepting a tenancy.")
        if await db.scalar(select(Tenancy.id).where(Tenancy.property_id==prop.id,Tenancy.status=="active")): conflict("Property already has an active tenancy.")
        row.status="active";row.tenant_confirmed_at=utc_now()
        row.agreement_snapshot=await agreement_facts(db,row,prop)
        prop.rental_status="rented";prop.is_active=False;prop.available_from=None;prop.availability_upcoming=False
        await close_future_visits(db,utc_now(),property_id=prop.id)
        record_lifecycle(db,prop,user,"availability_changed")
        lead=await db.scalar(select(RentalLead).where(RentalLead.property_id==prop.id,RentalLead.tenant_id==row.tenant_id))
        if lead: lead.status="converted"
    elif action=="decline" and user.role==UserRole.TENANT and row.status=="pending": row.status="declined"
    elif action=="withdraw" and user.role in {UserRole.LANDLORD, UserRole.ADMIN} and row.status=="pending": row.status="withdrawn"
    elif action=="end_request" and user.role in {UserRole.LANDLORD, UserRole.ADMIN} and row.status=="active":
        row.end_requested_at=utc_now()
    elif action=="confirm_end" and user.role==UserRole.TENANT and row.status=="active" and row.end_requested_at:
        row.status="ended";row.end_date=max(row.start_date,local_date(utc_now()))
    else: conflict("This tenancy action is not allowed.")
    other=row.owner_id if user.role==UserRole.TENANT else row.tenant_id
    await notify(db,[other],f"tenancy:{row.id}:{action}","tenancy_updated","/rental-workspace?tab=tenancies")
    await db.commit()
    return tenancy_view(row)


class InvoiceInput(Strict):
    tenancy_id:UUID
    billing_month:date


@router.post("/rent/invoices",dependencies=consent)
async def create_invoice(data:InvoiceInput,user:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    row=await one(db,Tenancy,data.tenancy_id,Tenancy.owner_id==user.id,lock=True)
    month=data.billing_month.replace(day=1)
    if row.status!="active" or month<row.start_date.replace(day=1) or (row.end_date and month>row.end_date.replace(day=1)): conflict("Month is outside the active tenancy.")
    invoice,_=await ensure_rent_invoice(db,row,month)
    await db.commit()
    return view(invoice,"tenancy_id","billing_month","due_date","amount_paise")


@router.get("/rent/invoices")
async def invoices(offset:int=Query(0,ge=0,le=10000),user:User=Depends(participant),db:AsyncSession=Depends(get_db)):
    rows,more=await page(db,select(RentInvoice).join(Tenancy,Tenancy.id==RentInvoice.tenancy_id).where(participant_filter(Tenancy,user)),RentInvoice,offset)
    items=[]
    for row in rows:
        paid=await db.scalar(select(func.coalesce(func.sum(RentPayment.amount_paise),0)).where(RentPayment.invoice_id==row.id,RentPayment.status=="confirmed"))
        payments=(await db.scalars(select(RentPayment).where(RentPayment.invoice_id==row.id).order_by(RentPayment.created_at.desc()).limit(100))).all()
        items.append({**view(row,"tenancy_id","billing_month","due_date","amount_paise"),"confirmed_paise":paid,"status":"paid" if paid>=row.amount_paise else "overdue" if row.due_date<local_date(utc_now()) else "pending","payments":[view(p,"amount_paise","method","reference","status","paid_at","recorded_by") for p in payments]})
    return {"items":items,"has_more":more}


class PaymentInput(Strict):
    amount_paise:int=Field(gt=0,le=1_000_000_000)
    method:Literal["cash","upi","bank_transfer","other"]
    reference:str|None=Field(None,max_length=120)
    paid_at:date


@router.post("/rent/invoices/{ident}/payments",dependencies=consent)
async def record_payment(ident:UUID,data:PaymentInput,user:User=Depends(participant),db:AsyncSession=Depends(get_db)):
    invoice=await one(db,RentInvoice,ident,RentInvoice.tenancy_id.in_(select(Tenancy.id).where(participant_filter(Tenancy,user))),lock=True)
    tenancy=await db.get(Tenancy,invoice.tenancy_id)
    declared=await db.scalar(select(func.coalesce(func.sum(RentPayment.amount_paise),0)).where(RentPayment.invoice_id==ident,RentPayment.status.in_(["pending","confirmed"])))
    if data.amount_paise+declared>invoice.amount_paise or data.paid_at>local_date(utc_now()): conflict("Invalid payment amount or date.")
    row=RentPayment(invoice_id=ident,recorded_by=user.id,amount_paise=data.amount_paise,method=data.method,reference=data.reference,paid_at=data.paid_at,status="pending")
    db.add(row);await db.flush()
    other=tenancy.owner_id if user.role==UserRole.TENANT else tenancy.tenant_id
    await notify(db,[other],f"rent-payment:{row.id}","rent_payment_recorded","/rental-workspace?tab=rent")
    await db.commit()
    return view(row,"status","amount_paise")


class PaymentAction(Strict):
    status:Literal["confirmed","declined"]


@router.patch("/rent/payments/{ident}",dependencies=consent)
async def confirm_payment(ident:UUID,data:PaymentAction,user:User=Depends(participant),db:AsyncSession=Depends(get_db)):
    row=await one(db,RentPayment,ident,RentPayment.invoice_id.in_(select(RentInvoice.id).join(Tenancy,Tenancy.id==RentInvoice.tenancy_id).where(participant_filter(Tenancy,user))),lock=True)
    if row.recorded_by==user.id or row.status!="pending": conflict("Only the other party can respond to a pending payment.")
    row.status=data.status
    await db.commit()
    return view(row,"status","amount_paise")


class MaintenanceInput(Strict):
    tenancy_id:UUID
    category:Literal["plumbing","electrical","appliance","structure","other"]
    priority:Literal["normal","urgent"]="normal"
    description:str=Field(min_length=5,max_length=2000)


@router.post("/maintenance",dependencies=consent)
async def maintenance_create(data:MaintenanceInput,user:User=Depends(tenant),db:AsyncSession=Depends(get_db)):
    tenancy=await one(db,Tenancy,data.tenancy_id,Tenancy.tenant_id==user.id,Tenancy.status=="active")
    row=Maintenance(tenancy_id=tenancy.id,reported_by=user.id,category=data.category,priority=data.priority,description=data.description,status="open")
    db.add(row);await db.flush()
    await notify(db,[tenancy.owner_id],f"maintenance:{row.id}","maintenance_request","/rental-workspace?tab=maintenance")
    await db.commit()
    return view(row,"status","category","description","priority")


@router.get("/maintenance")
async def maintenance_list(offset:int=Query(0,ge=0,le=10000),user:User=Depends(participant),db:AsyncSession=Depends(get_db)):
    rows,more=await page(db,select(Maintenance).join(Tenancy,Tenancy.id==Maintenance.tenancy_id).where(participant_filter(Tenancy,user)),Maintenance,offset)
    return {"items":[view(r,"tenancy_id","status","category","description","priority") for r in rows],"has_more":more}


class MaintenanceAction(Strict):
    status:Literal["acknowledged","in_progress","resolved"]|None=None
    note:str|None=Field(None,max_length=1000)


@router.patch("/maintenance/{ident}",dependencies=consent)
async def maintenance_update(ident:UUID,data:MaintenanceAction,user:User=Depends(participant),db:AsyncSession=Depends(get_db)):
    row=await one(db,Maintenance,ident,Maintenance.tenancy_id.in_(select(Tenancy.id).where(participant_filter(Tenancy,user))),lock=True)
    if data.status:
        allowed={"open":"acknowledged","acknowledged":"in_progress","in_progress":"resolved"}
        if user.role not in {UserRole.LANDLORD, UserRole.ADMIN} or allowed.get(row.status)!=data.status: conflict("Invalid status transition.")
        row.status=data.status
    event=MaintenanceEvent(request_id=row.id,actor_id=user.id,event_type=data.status or "comment",note=data.note)
    db.add(event);await db.flush()
    tenancy=await db.get(Tenancy,row.tenancy_id)
    await notify(db,[tenancy.tenant_id if user.role in {UserRole.LANDLORD, UserRole.ADMIN} else tenancy.owner_id],f"maintenance-event:{event.id}","maintenance_updated","/rental-workspace?tab=maintenance")
    await db.commit()
    return view(row,"status","description","category")


@router.get("/maintenance/{ident}/events")
async def maintenance_events(ident:UUID,offset:int=Query(0,ge=0,le=10000),user:User=Depends(participant),db:AsyncSession=Depends(get_db)):
    await one(db,Maintenance,ident,Maintenance.tenancy_id.in_(select(Tenancy.id).where(participant_filter(Tenancy,user))))
    rows,more=await page(db,select(MaintenanceEvent).where(MaintenanceEvent.request_id==ident),MaintenanceEvent,offset)
    return {"items":[view(r,"event_type","note") for r in rows],"has_more":more}


class DraftInput(Strict):
    title:str=Field("",max_length=180)
    description:str=Field("",max_length=3000)
    rent_amount:int|None=Field(None,ge=1,le=10_000_000)
    security_deposit:int|None=Field(None,ge=0,le=20_000_000)
    neighborhood:str=Field("",max_length=100)
    bhk_type:BHKType|Literal[""]=""
    furnishing:FurnishingType|Literal[""]=""
    target_tenant:TargetTenant|Literal[""]=""
    available_from:date|None=None


@router.get("/draft")
async def get_draft(user:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    row=await db.scalar(select(OwnerDraft).where(OwnerDraft.owner_id==user.id))
    return row.data if row else None


@router.put("/draft",dependencies=consent)
async def save_draft(data:DraftInput,user:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    await db.execute(select(User.id).where(User.id==user.id).with_for_update())
    row=await db.scalar(select(OwnerDraft).where(OwnerDraft.owner_id==user.id))
    if row: row.data=data.model_dump(mode="json")
    else: db.add(OwnerDraft(owner_id=user.id,data=data.model_dump(mode="json")))
    await db.commit();return data.model_dump()


@router.delete("/draft")
async def delete_draft(user:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    row=await db.scalar(select(OwnerDraft).where(OwnerDraft.owner_id==user.id))
    if row: await db.delete(row);await db.commit()
    return {"ok":True}


class BuildingInput(Strict):
    name:str=Field(min_length=2,max_length=120)
    neighborhood:str=Field(min_length=2,max_length=100)


@router.post("/buildings",dependencies=consent)
async def add_building(data:BuildingInput,user:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    row=Building(owner_id=user.id,**data.model_dump());db.add(row);await db.commit()
    return view(row,"name","neighborhood")


@router.get("/buildings")
async def buildings(offset:int=Query(0,ge=0,le=10000),user:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    rows,more=await page(db,select(Building).where(Building.owner_id==user.id),Building,offset)
    items=[]
    for row in rows:
        units=(await db.scalars(select(BuildingUnit).join(Property,Property.id==BuildingUnit.property_id).where(BuildingUnit.building_id==row.id,Property.owner_id==user.id).limit(100))).all()
        items.append({**view(row,"name","neighborhood"),"units":[view(u,"property_id","unit_label") for u in units]})
    return {"items":items,"has_more":more}


class UnitInput(Strict):
    property_id:UUID
    unit_label:str=Field(min_length=1,max_length=60)


@router.post("/buildings/{ident}/units",dependencies=consent)
async def add_unit(ident:UUID,data:UnitInput,user:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    await property_for_owner(db,data.property_id,user,lock=True)
    await one(db,Building,ident,Building.owner_id==user.id,lock=True)
    if await db.scalar(select(BuildingUnit.id).where(or_(BuildingUnit.property_id==data.property_id,(BuildingUnit.building_id==ident)&(BuildingUnit.unit_label==data.unit_label)))): conflict("Property or unit label already assigned.")
    row=BuildingUnit(building_id=ident,property_id=data.property_id,unit_label=data.unit_label);db.add(row);await db.commit()
    return view(row,"property_id","unit_label")


@router.delete("/buildings/{ident}/units/{unit_id}")
async def remove_unit(ident:UUID,unit_id:UUID,user:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    await one(db,Building,ident,Building.owner_id==user.id,lock=True)
    row=await one(db,BuildingUnit,unit_id,BuildingUnit.building_id==ident,BuildingUnit.property_id.in_(select(Property.id).where(Property.owner_id==user.id)))
    await db.delete(row);await db.commit()
    return {"ok":True}


class ReviewInput(Strict):
    tenancy_id:UUID
    rating:int=Field(ge=1,le=5)
    comment:str=Field(min_length=5,max_length=1000)


@router.post("/reviews",dependencies=consent)
async def add_review(data:ReviewInput,user:User=Depends(tenant),db:AsyncSession=Depends(get_db)):
    tenancy=await one(db,Tenancy,data.tenancy_id,Tenancy.tenant_id==user.id,Tenancy.status=="ended",lock=True)
    if await db.scalar(select(RentalReview.id).where(RentalReview.tenancy_id==tenancy.id,RentalReview.author_id==user.id)): conflict("Review already submitted.")
    row=RentalReview(tenancy_id=tenancy.id,author_id=user.id,rating=data.rating,comment=data.comment,status="pending")
    db.add(row);await db.commit()
    return view(row,"rating","status","comment")


@router.get("/reviews")
async def reviews(offset:int=Query(0,ge=0,le=10000),user:User=Depends(require_roles(UserRole.TENANT,UserRole.LANDLORD,UserRole.ADMIN)),db:AsyncSession=Depends(get_db)):
    stmt=select(RentalReview)
    if user.role==UserRole.TENANT: stmt=stmt.where(RentalReview.author_id==user.id)
    elif user.role==UserRole.LANDLORD: stmt=stmt.join(Tenancy,Tenancy.id==RentalReview.tenancy_id).where(Tenancy.owner_id==user.id,RentalReview.status=="published")
    rows,more=await page(db,stmt,RentalReview,offset)
    return {"items":[view(row,"rating","comment","status") for row in rows],"has_more":more}


class ReviewAction(Strict):
    status:Literal["published","rejected"]


@router.patch("/reviews/{ident}",dependencies=consent)
async def moderate_review(ident:UUID,data:ReviewAction,user:User=Depends(admin),db:AsyncSession=Depends(get_db)):
    row=await one(db,RentalReview,ident,lock=True);row.status=data.status;await db.commit()
    return view(row,"status")


@router.get("/properties/{pid}/reviews")
async def public_reviews(pid:UUID,offset:int=Query(0,ge=0,le=10000),db:AsyncSession=Depends(get_db)):
    await one(db,Property,pid,*discoverable_conditions(utc_now()))
    rows,more=await page(db,select(RentalReview).join(Tenancy,Tenancy.id==RentalReview.tenancy_id).where(Tenancy.property_id==pid,RentalReview.status=="published"),RentalReview,offset)
    return {"items":[view(row,"rating","comment") for row in rows],"has_more":more}


class AutoInvoiceSettings(Strict):
    enabled: bool


@router.patch("/tenancies/{ident}/automatic-invoices", dependencies=consent)
async def set_auto_invoice(ident: UUID, data: AutoInvoiceSettings, user: User=Depends(owner), db: AsyncSession=Depends(get_db)):
    row=await one(db,Tenancy,ident,Tenancy.owner_id==user.id,Tenancy.status=="active",lock=True)
    if row.auto_invoice_enabled != data.enabled:
        row.auto_invoice_enabled=data.enabled
        await notify(db,[row.tenant_id],f"rent-auto:{row.id}:{uuid.uuid4()}","rent_auto_updated","/rental-workspace?tab=tenancies")
    await db.commit()
    return tenancy_view(row)


@router.get("/tenancies/{ident}/agreement")
async def tenancy_agreement(ident: UUID, user: User=Depends(participant), db: AsyncSession=Depends(get_db)):
    row=await one(db,Tenancy,ident,participant_filter(Tenancy,user))
    if row.status not in ("active","ended") or not row.tenant_confirmed_at:
        conflict("Only mutually confirmed tenancies have an agreement record.")
    return {"facts":row.agreement_snapshot or await agreement_facts(db,row),
            "source":"confirmation_snapshot" if row.agreement_snapshot else "current_record",
            "status":row.status,"current_end_date":row.end_date}


async def maintenance_for_actor(db, ident, user, lock=False):
    return await one(db, Maintenance, ident, Maintenance.tenancy_id.in_(
        select(Tenancy.id).where(participant_filter(Tenancy,user))), lock=lock)


class MaintenancePhotoInput(Strict):
    content_type: Literal["image/jpeg","image/png","image/webp"]
    file_size_bytes: int=Field(gt=0,le=5*1024**2)


def attachment_view(row):
    return view(row,"format","size_bytes")


@router.post("/maintenance/{ident}/attachments/sign", dependencies=consent)
async def sign_maintenance_attachment(ident: UUID, data: MaintenancePhotoInput, user: User=Depends(participant), db: AsyncSession=Depends(get_db)):
    from app.services import cloudinary_service
    from app.config import settings
    # Authenticate membership before signing; rate_limit commits, so re-lock afterward.
    await maintenance_for_actor(db,ident,user)
    await rate_limit(db,"maintenance-upload",str(user.id),12)
    request=await maintenance_for_actor(db,ident,user,lock=True)
    if request.status=="resolved":
        conflict("Resolved maintenance requests cannot receive new attachments.")
    now=utc_now()
    count=await db.scalar(select(func.count(MaintenanceAttachment.id)).where(
        MaintenanceAttachment.request_id==ident,
        or_(MaintenanceAttachment.status=="ready",MaintenanceAttachment.created_at>=now-timedelta(minutes=65))))
    if count>=5: conflict("A maximum of five photos is allowed per maintenance request.")
    attachment_id=uuid.uuid4()
    public_id=f"{settings.CLOUDINARY_FOLDER}/maintenance/{ident}/{user.id}/{attachment_id.hex}"
    signed=cloudinary_service.sign_maintenance_upload(public_id,data.content_type,data.file_size_bytes)
    db.add(MaintenanceAttachment(id=attachment_id,request_id=ident,uploader_id=user.id,public_id=public_id,status="pending"))
    await db.commit()
    return {**signed,"attachment_id":attachment_id}


@router.post("/maintenance/{ident}/attachments/{aid}/confirm", dependencies=consent)
async def confirm_maintenance_attachment(ident: UUID, aid: UUID, user: User=Depends(participant), db: AsyncSession=Depends(get_db)):
    from app.services import cloudinary_service
    from app.services.property_service import aware
    request=await maintenance_for_actor(db,ident,user,lock=True)
    row=await one(db,MaintenanceAttachment,aid,MaintenanceAttachment.request_id==ident,
                  MaintenanceAttachment.uploader_id==user.id,lock=True)
    if row.status=="ready":
        return attachment_view(row)
    if request.status=="resolved" or aware(row.created_at)<utc_now()-timedelta(minutes=65):
        conflict("Upload expired or request resolved.")
    asset=await cloudinary_service.verify_maintenance_upload(row.public_id)
    row.format=asset["format"];row.size_bytes=asset["bytes"];row.status="ready"
    tenancy=await db.get(Tenancy,request.tenancy_id)
    other=tenancy.owner_id if user.role==UserRole.TENANT else tenancy.tenant_id
    await notify(db,[other],f"maintenance-photo:{row.id}","maintenance_updated","/rental-workspace?tab=maintenance")
    await db.commit()
    return attachment_view(row)


@router.get("/maintenance/{ident}/attachments")
async def list_maintenance_attachments(ident: UUID, user: User=Depends(participant), db: AsyncSession=Depends(get_db)):
    await maintenance_for_actor(db,ident,user)
    rows=(await db.scalars(select(MaintenanceAttachment).where(
        MaintenanceAttachment.request_id==ident,MaintenanceAttachment.status=="ready"
    ).order_by(MaintenanceAttachment.created_at).limit(5))).all()
    return {"items":[attachment_view(row) for row in rows]}


@router.get("/maintenance/{ident}/attachments/{aid}/download")
async def download_maintenance_attachment(ident: UUID, aid: UUID, user: User=Depends(participant), db: AsyncSession=Depends(get_db)):
    from app.services import cloudinary_service
    await maintenance_for_actor(db,ident,user)
    row=await one(db,MaintenanceAttachment,aid,MaintenanceAttachment.request_id==ident,MaintenanceAttachment.status=="ready")
    return {"url":cloudinary_service.maintenance_download_url(row.public_id,row.format),"expires_in":300}


@router.get("/overview")
async def rental_overview(user: User=Depends(participant), db: AsyncSession=Depends(get_db)):
    """Role-scoped counts; no private messages, addresses or financial identifiers."""
    scope=participant_filter(Tenancy,user)
    async def count(stmt):
        return int(await db.scalar(stmt) or 0)
    active=await count(select(func.count(Tenancy.id)).where(scope,Tenancy.status=="active"))
    pending=await count(select(func.count(Tenancy.id)).where(scope,Tenancy.status=="pending"))
    unread=await count(select(func.count(Message.id)).join(Conversation,Conversation.id==Message.conversation_id).where(
        participant_filter(Conversation,user),Message.sender_id!=user.id,Message.read_at.is_(None)))
    open_maintenance=await count(select(func.count(Maintenance.id)).join(Tenancy,Tenancy.id==Maintenance.tenancy_id).where(
        scope,Maintenance.status!="resolved"))
    paid=select(func.coalesce(func.sum(RentPayment.amount_paise),0)).where(
        RentPayment.invoice_id==RentInvoice.id,RentPayment.status=="confirmed").correlate(RentInvoice).scalar_subquery()
    outstanding=await count(select(func.count(RentInvoice.id)).join(Tenancy,Tenancy.id==RentInvoice.tenancy_id).where(
        scope,paid<RentInvoice.amount_paise))
    result={"active_tenancies":active,"pending_tenancies":pending,"unread_messages":unread,
            "open_maintenance":open_maintenance,"outstanding_invoices":outstanding}
    if user.role in {UserRole.LANDLORD, UserRole.ADMIN}:
        result["open_enquiries"]=await count(select(func.count(RentalLead.id)).join(Property,Property.id==RentalLead.property_id).where(
            Property.owner_id==user.id,RentalLead.status.not_in(["converted","closed"])))
    return result
