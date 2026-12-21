from fastapi import FastAPI, HTTPException, Security, status
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field
from typing import Dict

app = FastAPI(title="Inventory System API", version="1.0.0")

API_KEY = "bookstore-secret-key"
api_key_header = APIKeyHeader(name="X-API-Key")

def verify_key(key: str = Security(api_key_header)):
    if key != API_KEY:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API Key")
    return key

# In-memory dictionary acting as the Inventory database
books_db: Dict[str, dict] = {
    "BK-101": {"book_id": "BK-101", "title": "Clean Architecture", "author": "Robert C. Martin", "price": 35.00, "stock": 10},
    "BK-102": {"book_id": "BK-102", "title": "Designing Data-Intensive Applications", "author": "Martin Kleppmann", "price": 45.00, "stock": 5},
}

class StockDeduction(BaseModel):
    quantity: int = Field(..., gt=0, example=2)

@app.get("/api/v1/books/{book_id}", tags=["Inventory"])
def get_book(book_id: str, key: str = Security(verify_key)):
    if book_id not in books_db:
        raise HTTPException(status_code=404, detail="Book not found")
    return books_db[book_id]

@app.post("/api/v1/books/{book_id}/deduct", tags=["Inventory"])
def deduct_stock(book_id: str, payload: StockDeduction, key: str = Security(verify_key)):
    if book_id not in books_db:
        raise HTTPException(status_code=404, detail="Book not found")
    if books_db[book_id]["stock"] < payload.quantity:
        raise HTTPException(status_code=400, detail="Insufficient stock")
    
    books_db[book_id]["stock"] -= payload.quantity
    return {"message": "Stock updated", "remaining_stock": books_db[book_id]["stock"]}

