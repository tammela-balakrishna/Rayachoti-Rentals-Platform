"""Authenticated, read-only rental RAG assistant."""
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models.user import User, UserRole
from app.services.auth_rate_limit import rate_limit
from app.services.rag_service import ChatInput, answer_chat
from app.utils.deps import require_roles

router=APIRouter(prefix="/assistant",tags=["Rental assistant"])
participant=require_roles(UserRole.TENANT,UserRole.LANDLORD)


@router.post("/chat")
async def chat(payload:ChatInput,response:Response,user:User=Depends(participant),db:AsyncSession=Depends(get_db)):
    response.headers["Cache-Control"]="private, no-store"
    uid=str(user.id)
    try:
        await rate_limit(db,"rental-assistant",uid,20)
        await rate_limit(db,"rental-assistant-global","all-users",120)
    except HTTPException as exc:
        if exc.status_code!=429:
            raise
        raise HTTPException(429,"Too many assistant questions. Please try again later.",headers=exc.headers) from None
    use_ai=False
    if settings.GEMINI_API_KEY:
        # Each turn can use two Gemini requests; share the existing smart-search
        # quota with two reservations (5 assistant turns / user / 10 minutes).
        try:
            for _ in range(2):
                await rate_limit(db,"gemini-search",uid,10)
                await rate_limit(db,"gemini-search-global","all-users",60)
            use_ai=True
        except HTTPException as exc:
            if exc.status_code!=429:
                raise
    result=await answer_chat(db,payload,use_ai)
    from app.services.market_intelligence import record_provider_response
    await record_provider_response(db,"assistant",result["source"])
    return result
