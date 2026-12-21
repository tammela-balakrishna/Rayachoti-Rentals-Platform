"""Local map results and optional authenticated provider-assisted search."""
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import settings
from app.database import get_db
from app.models.property import BHKType
from app.models.user import User, UserRole
from app.services.auth_rate_limit import rate_limit
from app.services.discovery_service import contains_contact_details, fallback_intent, gemini_intent, geocode_landmark, in_area, nearby_properties
from app.utils.deps import require_roles
from app.services.market_intelligence import track_search, record_provider_response

router=APIRouter(prefix="/discovery",tags=["Local discovery"])
participant=require_roles(UserRole.TENANT,UserRole.LANDLORD)


class QueryInput(BaseModel):
    model_config=ConfigDict(extra="forbid")
    query: str=Field(min_length=2,max_length=240)


async def provider_allowed(db, user, scope):
    try:
        await rate_limit(db, scope, str(user.id), 10)
        await rate_limit(db, scope+"-global", "all-users", 60)
        return True
    except HTTPException as e:
        if e.status_code!=429:
            raise
        return False


@router.post("/interpret")
async def interpret(payload:QueryInput,response:Response,user:User=Depends(participant),db:AsyncSession=Depends(get_db)):
    response.headers["Cache-Control"]="private, no-store"
    query=payload.query.strip()
    if len(query)<2:
        raise HTTPException(422,"Enter a rental search.")
    if contains_contact_details(query):
        raise HTTPException(422,"Remove personal contact details before searching.")
    if settings.GEMINI_API_KEY and await provider_allowed(db,user,"gemini-search"):
        result,source=await gemini_intent(query)
    else:
        result,source=fallback_intent(query),"basic"
    if user.role == UserRole.TENANT and await provider_allowed(db,user,"market-search-count"):
        await track_search(db,result)
        await record_provider_response(db,"search",source)
    return {"filters":result.model_dump(exclude_none=True,exclude_defaults=True),"source":source}


@router.get("/landmarks")
async def landmarks(response:Response,q:str=Query(min_length=2,max_length=100),user:User=Depends(participant),db:AsyncSession=Depends(get_db)):
    response.headers["Cache-Control"]="private, no-store"
    if not settings.GEOAPIFY_API_KEY:
        return {"items":[],"source":"unconfigured"}
    if not await provider_allowed(db,user,"landmark-search"):
        return {"items":[],"source":"limited"}
    items,source=await geocode_landmark(q.strip())
    return {"items":items,"source":source}


@router.get("/nearby")
async def nearby(response:Response,lat:float=Query(ge=-90,le=90),lon:float=Query(ge=-180,le=180),
                 radius_km:float=Query(2,ge=0.5,le=5),max_rent:int|None=Query(None,ge=1,le=500000),
                 bhk_type:BHKType|None=Query(None),upcoming_days:int|None=Query(None,ge=7,le=60),
                 neighborhood:str|None=Query(None,max_length=80),db:AsyncSession=Depends(get_db)):
    response.headers["Cache-Control"]="no-store"
    if not in_area(lat,lon):
        raise HTTPException(422,"Choose a location in the Rayachoti service area.")
    if upcoming_days is not None and upcoming_days not in (7,15,30,60):
        raise HTTPException(422,"Choose an upcoming window of 7, 15, 30 or 60 days.")
    return await nearby_properties(db,lat,lon,radius_km,max_rent,bhk_type,upcoming_days,neighborhood)
