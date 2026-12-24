from fastapi import APIRouter, Depends

from app.api.dependencies.auth import get_current_user
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.chat_service import process_chat_message


router = APIRouter(
    prefix="/api/chat",
    tags=["AI Chat"],
)


@router.post("", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    current_user: dict = Depends(get_current_user),
):
    user_id = current_user.get("sub")

    if not user_id:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=401,
            detail="Invalid authenticated user.",
        )

    return await process_chat_message(
        user_id=user_id,
        message=request.message,
        conversation_id=request.conversation_id,
    )