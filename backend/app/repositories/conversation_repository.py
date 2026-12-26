from typing import Any

from supabase import Client

from app.db.supabase import get_supabase_client


def _first_record(data: Any) -> dict[str, Any] | None:
    if isinstance(data, list):
        return data[0] if data else None

    if isinstance(data, dict):
        return data

    return None


def create_conversation(
    user_id: str,
    title: str | None = None,
    channel: str = "web",
    client: Client | None = None,
) -> dict[str, Any]:
    client = client or get_supabase_client()

    response = (
        client.table("conversations")
        .insert({
            "user_id": user_id,
            "title": title,
            "channel": channel,
        })
        .execute()
    )

    record = _first_record(response.data)

    if not record:
        raise RuntimeError("Could not create conversation.")

    return record


def get_conversation(
    conversation_id: str,
    user_id: str,
    client: Client | None = None,
) -> dict[str, Any] | None:
    client = client or get_supabase_client()

    response = (
        client.table("conversations")
        .select("*")
        .eq("id", conversation_id)
        .eq("user_id", user_id)
        .maybe_single()
        .execute()
    )

    return response.data


def list_recent_messages(
    conversation_id: str,
    limit: int = 50,
    client: Client | None = None,
) -> list[dict[str, Any]]:
    client = client or get_supabase_client()

    response = (
        client.table("chat_messages")
        .select("*")
        .eq("conversation_id", conversation_id)
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    )

    # The query retrieves newest messages first.
    # Reverse them to restore chronological order.
    return list(reversed(response.data or []))


def create_chat_message(
    conversation_id: str,
    role: str,
    content: str | None,
    tool_name: str | None = None,
    tool_call_id: str | None = None,
    metadata: dict[str, Any] | None = None,
    client: Client | None = None,
) -> dict[str, Any]:
    client = client or get_supabase_client()

    response = (
        client.table("chat_messages")
        .insert({
            "conversation_id": conversation_id,
            "role": role,
            "content": content,
            "tool_name": tool_name,
            "tool_call_id": tool_call_id,
            "metadata": metadata or {},
        })
        .execute()
    )

    record = _first_record(response.data)

    if not record:
        raise RuntimeError("Could not save chat message.")

    return record


def update_conversation_title(
    conversation_id: str,
    user_id: str,
    title: str,
    client: Client | None = None,
) -> dict[str, Any] | None:
    client = client or get_supabase_client()

    response = (
        client.table("conversations")
        .update({"title": title})
        .eq("id", conversation_id)
        .eq("user_id", user_id)
        .execute()
    )

    return _first_record(response.data)

def list_user_conversations(
    user_id: str,
    client: Client | None = None,
) -> list[dict[str, Any]]:
    """Return the authenticated user's conversations ordered by most recently updated."""
    client = client or get_supabase_client()

    response = (
        client.table("conversations")
        .select("id, title, created_at, updated_at")
        .eq("user_id", user_id)
        .order("updated_at", desc=True)
        .execute()
    )

    return response.data or []