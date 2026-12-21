from fastapi import FastAPI, HTTPException, Security, status
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field
from typing import Dict
import uuid

app = FastAPI(title="Delivery System API", version="1.0.0")

API_KEY = "bookstore-secret-key"
api_key_header = APIKeyHeader(name="X-API-Key")

def verify_key(key: str = Security(api_key_header)):
    if key != API_KEY:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API Key")
    return key

# In-memory dictionary for deliveries
deliveries_db: Dict[str, dict] = {}

class DeliveryRequest(BaseModel):
    order_id: str = Field(..., example="ORD-8A9B")
    customer_name: str = Field(..., example="Jane Doe")
    shipping_address: str = Field(..., example="123 Kenyatta Ave, Nairobi")

@app.post("/api/v1/deliveries", status_code=status.HTTP_201_CREATED, tags=["Delivery"])
def create_delivery(payload: DeliveryRequest, key: str = Security(verify_key)):
    tracking_id = f"TRK-{uuid.uuid4().hex[:6].upper()}"
    delivery_record = {
        "tracking_id": tracking_id,
        "order_id": payload.order_id,
        "customer_name": payload.customer_name,
        "shipping_address": payload.shipping_address,
        "status": "DISPATCHED"
    }
    deliveries_db[tracking_id] = delivery_record
    return delivery_record

@app.get("/api/v1/deliveries/{tracking_id}", tags=["Delivery"])
def get_delivery(tracking_id: str, key: str = Security(verify_key)):
    if tracking_id not in deliveries_db:
        raise HTTPException(status_code=404, detail="Tracking ID not found")
    return deliveries_db[tracking_id]

