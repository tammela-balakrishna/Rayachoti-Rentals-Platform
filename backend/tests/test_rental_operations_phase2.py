from datetime import timedelta
import pytest
from app.models.user import User, UserRole
from app.models.property import Property, BHKType
from app.models.base import utc_now
from app.models.legal import LegalConsent
from app.routers.legal import VERSION
from app.utils.security import create_access_token
from app.services.property_service import local_date

BASE="/api/v1/rental-operations"

@pytest.mark.asyncio
async def test_full_rental_workflow_and_authorization(client, db_session):
    users=[]
    for i,role in enumerate([UserRole.LANDLORD, UserRole.TENANT, UserRole.TENANT, UserRole.LANDLORD]):
        user=User(name=f"Test {i}",phone=f"987654321{i}",password_hash="unused",role=role,is_active=True)
        db_session.add(user);await db_session.flush()
        db_session.add(LegalConsent(user_id=user.id,version=VERSION,language="en"))
        users.append(user)
    owner,tenant,other,outsider=users
    now=utc_now()
    prop=Property(owner_id=owner.id,slug="phase2-home",title="Phase 2 home",rent_amount=6000,security_deposit=12000,bhk_type=BHKType.TWO_BHK,neighborhood="Kothapeta",full_address="Private",images=[],amenities={},availability_confirmed_at=now,availability_expires_at=now+timedelta(days=14),plan_expires_at=now+timedelta(days=14))
    db_session.add(prop);await db_session.commit()
    def auth(user):return {"Authorization":"Bearer "+create_access_token(user.id,user.role.value)}
    async def req(method,path,user,data=None,expected=200):
        response=await client.request(method,BASE+path,headers=auth(user),json=data)
        assert response.status_code==expected, response.text
        return response.json()
    conv=await req("POST","/conversations",tenant,{"property_id":str(prop.id)})
    cid=conv["id"]
    await req("POST",f"/conversations/{cid}/messages",tenant,{"content":"Visit please"})
    await req("GET",f"/conversations/{cid}/messages",other,expected=404)
    assert (await req("GET",f"/conversations/{cid}/messages",owner))["items"][0]["content"]=="Visit please"
    lead=(await req("GET","/leads",owner))["items"][0]
    assert not (await req("GET","/leads",outsider))["items"]
    await req("PATCH","/leads/"+lead["id"],outsider,{"status":"contacted"},404)
    await req("PATCH","/leads/"+lead["id"],owner,{"status":"contacted","note":"Call later"})
    today=local_date(now)
    tenancy=await req("POST","/tenancies",owner,{"lead_id":lead["id"],"monthly_rent_paise":600000,"deposit_paise":1200000,"start_date":today.isoformat(),"due_day":1})
    tid=tenancy["id"]
    await req("POST",f"/tenancies/{tid}/action",other,{"action":"accept"},404)
    accepted=await req("POST",f"/tenancies/{tid}/action",tenant,{"action":"accept"})
    assert accepted["status"]=="active"
    assert prop.rental_status=="rented"
    invoice=await req("POST","/rent/invoices",owner,{"tenancy_id":tid,"billing_month":today.isoformat()})
    payment=await req("POST",f"/rent/invoices/{invoice['id']}/payments",tenant,{"amount_paise":600000,"method":"cash","paid_at":today.isoformat()})
    await req("PATCH","/rent/payments/"+payment["id"],tenant,{"status":"confirmed"},409)
    await req("PATCH","/rent/payments/"+payment["id"],owner,{"status":"confirmed"})
    assert (await req("GET","/rent/invoices",tenant))["items"][0]["status"]=="paid"
    item=await req("POST","/maintenance",tenant,{"tenancy_id":tid,"category":"plumbing","description":"Tap leaking"})
    await req("PATCH","/maintenance/"+item["id"],outsider,{"status":"acknowledged"},404)
    await req("PATCH","/maintenance/"+item["id"],owner,{"status":"acknowledged"})
    await req("PATCH","/maintenance/"+item["id"],owner,{"status":"in_progress"})
    await req("PATCH","/maintenance/"+item["id"],owner,{"status":"resolved"})
    await req("POST",f"/tenancies/{tid}/action",owner,{"action":"end_request"})
    await req("POST",f"/tenancies/{tid}/action",tenant,{"action":"confirm_end"})
    review=await req("POST","/reviews",tenant,{"tenancy_id":tid,"rating":5,"comment":"Good experience"})
    assert review["status"]=="pending"
    assert not (await req("GET","/reviews",outsider))["items"]
    await req("PUT","/draft",owner,{"title":"Private draft"})
    assert await req("GET","/draft",outsider) is None
    building=await req("POST","/buildings",owner,{"name":"Building A","neighborhood":"Kothapeta"})
    await req("POST",f"/buildings/{building['id']}/units",outsider,{"property_id":str(prop.id),"unit_label":"101"},404)
    await req("POST",f"/buildings/{building['id']}/units",owner,{"property_id":str(prop.id),"unit_label":"101"})
    await req("POST",f"/conversations/{cid}/block",tenant)
    await req("POST",f"/conversations/{cid}/messages",owner,{"content":"Blocked"},409)
