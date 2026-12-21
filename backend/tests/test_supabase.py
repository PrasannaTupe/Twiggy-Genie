
from app.db.supabase import get_supabase_client


def test_supabase_client_initializes():
    """Verify that the Supabase client can be created."""
    client = get_supabase_client()
    assert client is not None


def test_supabase_can_read_restaurants():
    """Verify that FastAPI can read restaurant data."""
    client = get_supabase_client()

    response = (
        client.table("restaurants")
        .select("id", count="exact")
        .limit(1)
        .execute()
    )

    assert response.count == 120
    assert len(response.data) == 1


def test_supabase_can_read_dishes():
    """Verify that FastAPI can read dish data."""
    client = get_supabase_client()

    response = (
        client.table("dishes")
        .select("id", count="exact")
        .limit(1)
        .execute()
    )

    assert response.count == 3000
    assert len(response.data) == 1


def test_dataset_sample_ids_exist():
    """Verify that the original dataset IDs were preserved."""
    client = get_supabase_client()

    restaurant = (
        client.table("restaurants")
        .select("id")
        .eq("id", "R001")
        .execute()
    )

    dish = (
        client.table("dishes")
        .select("id")
        .eq("id", "D0001")
        .execute()
    )

    assert len(restaurant.data) == 1
    assert len(dish.data) == 1


def test_spice_level_accepts_zero():
    """Verify that zero spice level exists and can be read."""
    client = get_supabase_client()

    response = (
        client.table("dishes")
        .select("id, spice_level")
        .eq("spice_level", 0)
        .limit(1)
        .execute()
    )

    assert len(response.data) > 0
    assert response.data[0]["spice_level"] == 0
