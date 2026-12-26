from fastapi import APIRouter, Depends, HTTPException

from app.api.dependencies.auth import get_current_user
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ConversationListResponse,
    ConversationSummary,
)
from app.services.chat_service import process_chat_message
from app.repositories.conversation_repository import list_user_conversations

from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ConversationListResponse,
    ConversationMessageItem,
    ConversationMessagesResponse,
    ConversationSummary,
)
from app.services.chat_service import process_chat_message
from app.repositories.conversation_repository import (
    get_conversation,
    list_recent_messages,
    list_user_conversations,
)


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
        raise HTTPException(
            status_code=401,
            detail="Invalid authenticated user.",
        )

    return await process_chat_message(
        user_id=user_id,
        message=request.message,
        conversation_id=request.conversation_id,
    )


@router.get("/conversations", response_model=ConversationListResponse)
async def get_conversations(
    current_user: dict = Depends(get_current_user),
) -> ConversationListResponse:
    user_id = current_user.get("sub")

    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="Invalid authenticated user.",
        )

    rows = list_user_conversations(user_id)

    conversations = [
        ConversationSummary(
            id=str(row["id"]),
            title=row.get("title") or "New chat",
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
        for row in rows
    ]

    return ConversationListResponse(
        conversations=conversations
    )

@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=ConversationMessagesResponse,
)
async def get_conversation_messages(
    conversation_id: str,
    current_user: dict = Depends(get_current_user),
) -> ConversationMessagesResponse:
    user_id = current_user.get("sub")

    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="Invalid authenticated user.",
        )

    conversation = get_conversation(conversation_id, user_id)
    if not conversation:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )

    rows = list_recent_messages(conversation_id, limit=100)

    messages = [
        ConversationMessageItem(
            id=str(row["id"]),
            role=str(row["role"]),
            content=str(row["content"]),
            created_at=str(row["created_at"]),
        )
        for row in rows
        if row.get("role") in ("user", "assistant") and row.get("content")
    ]

    return ConversationMessagesResponse(
        conversation_id=conversation_id,
        messages=messages,
    )