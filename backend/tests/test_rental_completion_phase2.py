from datetime import timedelta
from types import SimpleNamespace
import uuid
import pytest
from sqlalchemy import select, func
from app.models.base import utc_now
from app.models.user import User, UserRole
from app.models.property import Property, BHKType
from app.models.legal import LegalConsent
from app.models.rental_operations import Tenancy, RentInvoice, MaintenanceAttachment
from app.routers.legal import VERSION
from app.utils.security import create_access_token
from app.services.property_service import local_date
from app.services.rental_operations import generate_monthly_invoices
from app.services import cloudinary_service

BASE="/api/v1/rental-operations"


async def setup(db):
    users=[]
    for i,role in enumerate([UserRole.LANDLORD,UserRole.TENANT,UserRole.TENANT,UserRole.LANDLORD]):
        u=User(name=f"Phase 2 actor {i}",phone=f"991234560{i}",password_hash="unused",role=role,is_active=True)
        db.add(u);await db.flush();db.add(LegalConsent(user_id=u.id,version=VERSION,language="en"));users.append(u)
    now=utc_now()
    p=Property(owner_id=users[0].id,slug="completion-home",title="Original house",rent_amount=8000,security_deposit=16000,bhk_type=BHKType.TWO_BHK,neighborhood="Kothapeta",full_address="Original confidential address",images=[],amenities={},availability_confirmed_at=now,availability_expires_at=now+timedelta(days=14),plan_expires_at=now+timedelta(days=14))
    db.add(p);await db.commit()
    return users,p,now


def auth(user):
    return {"Authorization":"Bearer "+create_access_token(user.id,user.role.value)}


async def call(client,method,path,user,data=None,expected=200):
    response=await client.request(method,BASE+path,headers=auth(user),json=data)
    assert response.status_code==expected,response.text
    return response.json()


@pytest.mark.asyncio
async def test_automatic_invoice_agreement_and_overview(client,db_session):
    (owner,tenant,other,outsider),prop,now=await setup(db_session)
    await call(client,"POST","/conversations",tenant,{"property_id":str(prop.id)})
    lead=(await call(client,"GET","/leads",owner))["items"][0]
    today=local_date(now)
    proposal=await call(client,"POST","/tenancies",owner,{"lead_id":lead["id"],"monthly_rent_paise":800000,"deposit_paise":1600000,"start_date":today.isoformat(),"due_day":1,"terms":"Original mutually agreed terms","auto_invoice_enabled":True})
    ident=proposal["id"]
    await call(client,"GET",f"/tenancies/{ident}/agreement",tenant,expected=409)
    await call(client,"POST",f"/tenancies/{ident}/action",tenant,{"action":"accept"})
    record=await call(client,"GET",f"/tenancies/{ident}/agreement",tenant)
    assert record["source"]=="confirmation_snapshot"
    assert record["facts"]["property_address"]=="Original confidential address"
    assert record["facts"]["auto_invoice_enabled"] is True
    prop.title="Edited later";prop.full_address="Changed later";await db_session.commit()
    assert (await call(client,"GET",f"/tenancies/{ident}/agreement",owner))["facts"]["property_title"]=="Original house"
    await call(client,"GET",f"/tenancies/{ident}/agreement",other,expected=404)
    assert await generate_monthly_invoices(db_session,now)==1
    await db_session.commit()
    assert await generate_monthly_invoices(db_session,now)==0
    invoice=(await call(client,"GET","/rent/invoices",tenant))["items"][0]
    assert invoice["amount_paise"]==800000
    assert invoice["due_date"]==today.isoformat()
    reproduced=await call(client,"POST","/rent/invoices",owner,{"tenancy_id":ident,"billing_month":today.isoformat()})
    assert reproduced["id"]==invoice["id"]
    assert (await call(client,"GET","/overview",owner))["outstanding_invoices"]==1
    assert (await call(client,"GET","/overview",tenant))["active_tenancies"]==1
    assert (await call(client,"GET","/overview",other))["outstanding_invoices"]==0
    await call(client,"PATCH",f"/tenancies/{ident}/automatic-invoices",tenant,{"enabled":False},403)
    await call(client,"PATCH",f"/tenancies/{ident}/automatic-invoices",outsider,{"enabled":False},404)
    await call(client,"PATCH",f"/tenancies/{ident}/automatic-invoices",owner,{"enabled":False})
    future=now+timedelta(days=40)
    assert await generate_monthly_invoices(db_session,future)==0
    await call(client,"PATCH",f"/tenancies/{ident}/automatic-invoices",owner,{"enabled":True})
    assert await generate_monthly_invoices(db_session,future)==1
    await db_session.commit()
    assert await db_session.scalar(select(func.count(RentInvoice.id)))==2
    await call(client,"POST",f"/tenancies/{ident}/action",owner,{"action":"end_request"})
    await call(client,"POST",f"/tenancies/{ident}/action",tenant,{"action":"confirm_end"})
    assert await generate_monthly_invoices(db_session,now+timedelta(days=80))==0


@pytest.mark.asyncio
async def test_legacy_invoice_opt_in_and_private_maintenance_attachments(client,db_session,monkeypatch):
    (owner,tenant,other,outsider),prop,now=await setup(db_session)
    today=local_date(now)
    tenancy=Tenancy(property_id=prop.id,tenant_id=tenant.id,owner_id=owner.id,
        monthly_rent_paise=800000,deposit_paise=1600000,start_date=today,due_day=1,
        status="active",tenant_confirmed_at=now)
    db_session.add(tenancy);await db_session.commit()
    ident=str(tenancy.id)
    assert tenancy.auto_invoice_enabled is False
    assert await generate_monthly_invoices(db_session,now)==0
    legacy=await call(client,"GET",f"/tenancies/{ident}/agreement",owner)
    assert legacy["source"]=="current_record"
    assert tenancy.agreement_snapshot is None
    item=await call(client,"POST","/maintenance",tenant,{"tenancy_id":ident,"category":"plumbing","description":"Tap leaking"})
    mid=item["id"];path=f"/maintenance/{mid}/attachments"
    captured=[]
    def fake_sign(public_id,content_type,size):
        captured.append(public_id)
        return {"upload_url":"https://api.cloudinary.com/v1_1/example/image/upload","fields":{"type":"authenticated","public_id":public_id}}
    async def fake_verify(public_id):
        assert public_id in captured
        return {"format":"jpg","bytes":1024}
    def fake_download(public_id,image_format):
        assert public_id in captured and image_format=="jpg"
        return "https://api.cloudinary.com/v1_1/example/image/download?signature=test"
    monkeypatch.setattr(cloudinary_service,"sign_maintenance_upload",fake_sign)
    monkeypatch.setattr(cloudinary_service,"verify_maintenance_upload",fake_verify)
    monkeypatch.setattr(cloudinary_service,"maintenance_download_url",fake_download)
    payload={"content_type":"image/jpeg","file_size_bytes":1024}
    await call(client,"POST",path+"/sign",other,payload,404)
    await call(client,"POST",path+"/sign",tenant,{"content_type":"video/mp4","file_size_bytes":1024},422)
    signed=await call(client,"POST",path+"/sign",tenant,payload)
    aid=signed["attachment_id"]
    assert signed["fields"]["type"]=="authenticated"
    assert not (await call(client,"GET",path,owner))["items"]
    await call(client,"POST",path+f"/{aid}/confirm",owner,expected=404)
    await call(client,"POST",path+f"/{aid}/confirm",tenant)
    await call(client,"POST",path+f"/{aid}/confirm",tenant)
    rows=(await call(client,"GET",path,owner))["items"]
    assert len(rows)==1 and "public_id" not in rows[0]
    await call(client,"GET",path+f"/{aid}/download",outsider,expected=404)
    assert (await call(client,"GET",path+f"/{aid}/download",owner))["expires_in"]==300
    for _ in range(4):
        await call(client,"POST",path+"/sign",tenant,payload)
    await call(client,"POST",path+"/sign",tenant,payload,409)
    assert await db_session.scalar(select(func.count(MaintenanceAttachment.id)))==5
    assert (await call(client,"GET","/overview",owner))["open_maintenance"]==1
    await call(client,"PATCH",f"/maintenance/{mid}",owner,{"status":"acknowledged"})
    await call(client,"PATCH",f"/maintenance/{mid}",owner,{"status":"in_progress"})
    await call(client,"PATCH",f"/maintenance/{mid}",owner,{"status":"resolved"})
    await call(client,"POST",path+"/sign",tenant,payload,409)


def test_cloudinary_maintenance_signing_uses_authenticated_delivery(monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings,"CLOUDINARY_CLOUD_NAME","fake")
    monkeypatch.setattr(settings,"CLOUDINARY_API_KEY","fake")
    monkeypatch.setattr(settings,"CLOUDINARY_API_SECRET","not-a-real-secret")
    signed=cloudinary_service.sign_maintenance_upload("folder/maintenance/test","image/jpeg",1024)
    assert signed["fields"]["type"]=="authenticated"
    assert signed["fields"]["overwrite"]=="false"
    assert "not-a-real-secret" not in str(signed)
    assert "type=authenticated" in cloudinary_service.maintenance_download_url("folder/maintenance/test","jpg")
