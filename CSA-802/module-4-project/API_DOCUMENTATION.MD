# Bookstore Management System — API Documentation

## 1. Overview & Architecture
The system consists of three isolated RESTful microservices communicating over HTTP using JSON:
- **Inventory Service (`http://localhost:8001`):** Manages book catalog and stock levels.
- **Sales Service (`http://localhost:8002`):** Processes customer orders, calculates totals, and coordinates with Inventory and Delivery.
- **Delivery Service (`http://localhost:8003`):** Schedules shipments and tracks delivery status.

### Authentication
All endpoints require an API key in the request header:
- **Header:** `X-API-Key: bookstore-secret-key`

### Interactive Swagger UI
While the servers are running, interactive Swagger documentation is available at:
- Inventory: `http://localhost:8001/docs`
- Sales: `http://localhost:8002/docs`
- Delivery: `http://localhost:8003/docs`

---

## 2. Inventory Service Endpoints (`Port 8001`)

### Get Book Details
- **Method & Path:** `GET /api/v1/books/{book_id}`
- **Description:** Retrieves title, author, price, and available stock for a book.

**Usage Example (`curl`):**
```bash
curl -X GET "http://localhost:8001/api/v1/books/BK-101" \
  -H "X-API-Key: bookstore-secret-key"
```

**Success Response (`200 OK`):**
```json
{
  "book_id": "BK-101",
  "title": "Clean Architecture",
  "author": "Robert C. Martin",
  "price": 35.0,
  "stock": 10
}
```

---

### Deduct Stock
- **Method & Path:** `POST /api/v1/books/{book_id}/deduct`
- **Description:** Decrements stock count when an order is placed.

**Usage Example (`curl`):**
```bash
curl -X POST "http://localhost:8001/api/v1/books/BK-101/deduct" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: bookstore-secret-key" \
  -d '{"quantity": 2}'
```

**Success Response (`200 OK`):**
```json
{
  "message": "Stock updated",
  "remaining_stock": 8
}
```

---

## 3. Sales Service Endpoints (`Port 8002`)

### Place Order & Process Payment
- **Method & Path:** `POST /api/v1/orders`
- **Description:** Verifies stock with Inventory, deducts inventory, processes payment, and triggers Delivery dispatch.

**Usage Example (`curl`):**
```bash
curl -X POST "http://localhost:8002/api/v1/orders" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: bookstore-secret-key" \
  -d '{
    "book_id": "BK-101",
    "quantity": 2,
    "customer_name": "Jane Doe",
    "shipping_address": "123 Kenyatta Ave, Nairobi",
    "payment_method": "M-Pesa"
  }'
```

**Success Response (`201 Created`):**
```json
{
  "order_id": "ORD-4F9A1C",
  "book_id": "BK-101",
  "quantity": 2,
  "total_paid": 70.0,
  "payment_status": "PAID",
  "tracking_id": "TRK-82B19E"
}
```

---

## 4. Delivery Service Endpoints (`Port 8003`)

### Create Delivery Dispatch
- **Method & Path:** `POST /api/v1/deliveries`
- **Description:** Registers a new shipment and generates a tracking ID.

**Usage Example (`curl`):**
```bash
curl -X POST "http://localhost:8003/api/v1/deliveries" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: bookstore-secret-key" \
  -d '{
    "order_id": "ORD-4F9A1C",
    "customer_name": "Jane Doe",
    "shipping_address": "123 Kenyatta Ave, Nairobi"
  }'
```

**Success Response (`201 Created`):**
```json
{
  "tracking_id": "TRK-82B19E",
  "order_id": "ORD-4F9A1C",
  "customer_name": "Jane Doe",
  "shipping_address": "123 Kenyatta Ave, Nairobi",
  "status": "DISPATCHED"
}
```

---

### Track Delivery Status
- **Method & Path:** `GET /api/v1/deliveries/{tracking_id}`
- **Description:** Fetches current delivery status using the tracking ID.

**Usage Example (`curl`):**
```bash
curl -X GET "http://localhost:8003/api/v1/deliveries/TRK-82B19E" \
  -H "X-API-Key: bookstore-secret-key"
```

**Success Response (`200 OK`):**
```json
{
  "tracking_id": "TRK-82B19E",
  "order_id": "ORD-4F9A1C",
  "customer_name": "Jane Doe",
  "shipping_address": "123 Kenyatta Ave, Nairobi",
  "status": "DISPATCHED"
}
```

