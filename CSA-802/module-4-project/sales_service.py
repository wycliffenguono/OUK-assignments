from fastapi import FastAPI, HTTPException, Security, status
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field
from typing import Dict
import uuid
import httpx

app = FastAPI(title="Sales & Integration API", version="1.0.0")

API_KEY = "bookstore-secret-key"
HEADERS = {"X-API-Key": API_KEY}
INVENTORY_URL = "http://127.0.0:8001/api/v1/books"
DELIVERY_URL = "http://127.0.0:8003/api/v1/deliveries"

api_key_header = APIKeyHeader(name="X-API-Key")

def verify_key(key: str = Security(api_key_header)):
    if key != API_KEY:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API Key")
    return key

# In-memory dictionary for orders
orders_db: Dict[str, dict] = {}

class OrderCreate(BaseModel):
    book_id: str = Field(..., example="BK-101")
    quantity: int = Field(..., gt=0, example=2)
    customer_name: str = Field(..., example="Jane Doe")
    shipping_address: str = Field(..., example="123 Kenyatta Ave, Nairobi")
    payment_method: str = Field(..., example="M-Pesa")

@app.post("/api/v1/orders", status_code=status.HTTP_201_CREATED, tags=["Sales"])
async def place_order(order: OrderCreate, key: str = Security(verify_key)):
    async with httpx.AsyncClient() as client:
        # 1. Check book details and price from Inventory System
        book_res = await client.get(f"{INVENTORY_URL}/{order.book_id}", headers=HEADERS)
        if book_res.status_code != 200:
            raise HTTPException(status_code=404, detail="Book not found in Inventory")
        
        book_data = book_res.json()
        if book_data["stock"] < order.quantity:
            raise HTTPException(status_code=400, detail="Not enough stock available")

        # 2. Deduct stock in Inventory System
        deduct_res = await client.post(
            f"{INVENTORY_URL}/{order.book_id}/deduct",
            json={"quantity": order.quantity},
            headers=HEADERS
        )
        if deduct_res.status_code != 200:
            raise HTTPException(status_code=500, detail="Failed to reserve inventory")

        # 3. Process payment & save order in Sales memory
        order_id = f"ORD-{uuid.uuid4().hex[:6].upper()}"
        total_amount = book_data["price"] * order.quantity

        # 4. Notify Delivery System to schedule shipment
        delivery_payload = {
            "order_id": order_id,
            "customer_name": order.customer_name,
            "shipping_address": order.shipping_address
        }
        delivery_res = await client.post(DELIVERY_URL, json=delivery_payload, headers=HEADERS)
        if delivery_res.status_code != 201:
            raise HTTPException(status_code=502, detail="Order paid, but Delivery System failed")

        delivery_info = delivery_res.json()

        order_record = {
            "order_id": order_id,
            "book_id": order.book_id,
            "quantity": order.quantity,
            "total_paid": total_amount,
            "payment_status": "PAID",
            "tracking_id": delivery_info["tracking_id"]
        }
        orders_db[order_id] = order_record
        return order_record

