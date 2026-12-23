
import pytest

from app.services import tool_registry


@pytest.mark.anyio
async def test_search_restaurants_tool(monkeypatch):
    def fake_search(**kwargs):
        assert kwargs["city"] == "Pune"
        return [{"id": "R001", "name": "Test Restaurant"}]

    monkeypatch.setattr(
        tool_registry,
        "list_restaurants",
        fake_search,
    )

    result = await tool_registry.execute_tool(
        "search_restaurants",
        {"city": "Pune"},
        user_id="user_test_123",
    )

    assert result["success"] is True
    assert result["data"][0]["id"] == "R001"


@pytest.mark.anyio
async def test_personalized_dish_search_uses_authenticated_user(monkeypatch):
    def fake_search(**kwargs):
        assert kwargs["user_id"] == "user_test_123"
        assert kwargs["veg_type"] == "veg"
        return [{"id": "D0001", "name": "Test Dish"}]

    monkeypatch.setattr(
        tool_registry,
        "search_personalized_dishes",
        fake_search,
    )

    result = await tool_registry.execute_tool(
        "search_dishes",
        {"veg_type": "veg"},
        user_id="user_test_123",
    )

    assert result["success"] is True
    assert result["data"][0]["id"] == "D0001"


@pytest.mark.anyio
async def test_unknown_tool_is_rejected():
    result = await tool_registry.execute_tool(
        "delete_database",
        {},
        user_id="user_test_123",
    )

    assert result["success"] is False
    assert result["error"]["code"] == "unknown_tool"


@pytest.mark.anyio
async def test_invalid_arguments_are_rejected():
    result = await tool_registry.execute_tool(
        "search_dishes",
        {"max_spice_level": 10},
        user_id="user_test_123",
    )

    assert result["success"] is False
    assert result["error"]["code"] == "invalid_arguments"


def test_tool_catalogue_contains_registered_tools():
    catalogue = tool_registry.get_tool_catalogue()

    names = {tool["tool_name"] for tool in catalogue}

    assert names == {
        "search_restaurants",
        "get_restaurant_details",
        "search_dishes",
        "get_restaurant_menu",
    }


@pytest.mark.anyio
async def test_restaurant_details_not_found(monkeypatch):
    monkeypatch.setattr(
        tool_registry,
        "get_restaurant_by_id",
        lambda restaurant_id: None,
    )

    result = await tool_registry.execute_tool(
        "get_restaurant_details",
        {"restaurant_id": "R999"},
        user_id="user_test_123",
    )

    assert result["success"] is False
    assert result["error"]["status_code"] == 404
