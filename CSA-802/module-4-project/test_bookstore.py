import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch, MagicMock

# Import the three FastAPI apps and their in-memory stores
from inventory_service import app as inventory_app, books_db
from delivery_service import app as delivery_app, deliveries_db
from sales_service import app as sales_app, orders_db

inventory_client = TestClient(inventory_app)
delivery_client = TestClient(delivery_app)
sales_client = TestClient(sales_app)

VALID_HEADERS = {"X-API-Key": "bookstore-secret-key"}
INVALID_HEADERS = {"X-API-Key": "wrong-key"}


@pytest.fixture(autouse=True)
def reset_in_memory_databases():
    """Reset in-memory dictionaries before every test so tests stay isolated."""
    books_db.clear()
    books_db.update({
        "BK-101": {
            "book_id": "BK-101",
            "title": "Clean Architecture",
            "author": "Robert C. Martin",
            "price": 35.00,
            "stock": 10,
        }
    })
    deliveries_db.clear()
    orders_db.clear()


# ==========================================
# 1. AUTHENTICATION TESTS
# ==========================================
def test_unauthorized_access_rejected():
    res = inventory_client.get("/api/v1/books/BK-101", headers=INVALID_HEADERS)
    assert res.status_code == 401
    assert res.json()["detail"] == "Invalid API Key"


# ==========================================
# 2. INVENTORY SERVICE UNIT TESTS
# ==========================================
def test_get_book_success():
    res = inventory_client.get("/api/v1/books/BK-101", headers=VALID_HEADERS)
    assert res.status_code == 200
    assert res.json()["title"] == "Clean Architecture"
    assert res.json()["stock"] == 10


def test_get_book_not_found():
    res = inventory_client.get("/api/v1/books/BK-999", headers=VALID_HEADERS)
    assert res.status_code == 404


def test_deduct_stock_success():
    res = inventory_client.post(
        "/api/v1/books/BK-101/deduct",
        json={"quantity": 3},
        headers=VALID_HEADERS,
    )
    assert res.status_code == 200
    assert res.json()["remaining_stock"] == 7
    assert books_db["BK-101"]["stock"] == 7


def test_deduct_stock_insufficient():
    res = inventory_client.post(
        "/api/v1/books/BK-101/deduct",
        json={"quantity": 50},
        headers=VALID_HEADERS,
    )
    assert res.status_code == 400
    assert res.json()["detail"] == "Insufficient stock"


# ==========================================
# 3. DELIVERY SERVICE UNIT TESTS
# ==========================================
def test_create_and_retrieve_delivery():
    payload = {
        "order_id": "ORD-123456",
        "customer_name": "Jane Doe",
        "shipping_address": "123 Kenyatta Ave, Nairobi",
    }
    create_res = delivery_client.post(
        "/api/v1/deliveries", json=payload, headers=VALID_HEADERS
    )
    assert create_res.status_code == 201
    data = create_res.json()
    assert data["status"] == "DISPATCHED"
    assert data["tracking_id"].startswith("TRK-")

    # Verify it can be retrieved by tracking_id
    tracking_id = data["tracking_id"]
    get_res = delivery_client.get(
        f"/api/v1/deliveries/{tracking_id}", headers=VALID_HEADERS
    )
    assert get_res.status_code == 200
    assert get_res.json()["order_id"] == "ORD-123456"


# ==========================================
# 4. SALES INTEGRATION TESTS (MOCKED HTTP)
# ==========================================
def make_mock_response(status_code: int, json_data: dict):
    mock_resp = MagicMock()
    mock_resp.status_code = status_code
    mock_resp.json.return_value = json_data
    return mock_resp


@patch("sales_service.httpx.AsyncClient")
def test_place_order_full_integration_success(mock_async_client):
    # Configure mocked HTTP calls from Sales -> Inventory & Delivery
    mock_client_instance = AsyncMock()
    mock_async_client.return_value.__aenter__.return_value = mock_client_instance

    # 1. GET book from Inventory
    mock_client_instance.get.return_value = make_mock_response(
        200, {"book_id": "BK-101", "price": 35.00, "stock": 10}
    )
    # 2. POST deduct stock -> then POST create delivery
    mock_client_instance.post.side_effect = [
        make_mock_response(200, {"message": "Stock updated", "remaining_stock": 8}),
        make_mock_response(201, {"tracking_id": "TRK-998877", "status": "DISPATCHED"}),
    ]

    order_payload = {
        "book_id": "BK-101",
        "quantity": 2,
        "customer_name": "Jane Doe",
        "shipping_address": "123 Kenyatta Ave, Nairobi",
        "payment_method": "M-Pesa",
    }

    res = sales_client.post("/api/v1/orders", json=order_payload, headers=VALID_HEADERS)
    assert res.status_code == 201
    body = res.json()
    assert body["total_paid"] == 70.00
    assert body["payment_status"] == "PAID"
    assert body["tracking_id"] == "TRK-998877"
    assert len(orders_db) == 1


@patch("sales_service.httpx.AsyncClient")
def test_place_order_fails_when_out_of_stock(mock_async_client):
    mock_client_instance = AsyncMock()
    mock_async_client.return_value.__aenter__.return_value = mock_client_instance

    # Inventory reports only 1 copy left, while customer wants 5
    mock_client_instance.get.return_value = make_mock_response(
        200, {"book_id": "BK-101", "price": 35.00, "stock": 1}
    )

    order_payload = {
        "book_id": "BK-101",
        "quantity": 5,
        "customer_name": "John Kamau",
        "shipping_address": "Thika Road, Nairobi",
        "payment_method": "Card",
    }

    res = sales_client.post("/api/v1/orders", json=order_payload, headers=VALID_HEADERS)
    assert res.status_code == 400
    assert res.json()["detail"] == "Not enough stock available"
    assert len(orders_db) == 0

