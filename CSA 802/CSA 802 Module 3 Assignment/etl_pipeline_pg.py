import pandas as pd
import psycopg2
from sqlalchemy import create_engine

# ==========================================
# 1. CONFIGURATION (PostgreSQL over localhost)
# ==========================================
DB_USER = "etl_user"
DB_PASS = "etl_pass"
DB_HOST = "localhost"
DB_PORT = "5432"

INTERNAL_URI = f"postgresql+psycopg2://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/internal_db"
CENTRAL_CONFIG = {
    "dbname": "centralized_db",
    "user": DB_USER,
    "password": DB_PASS,
    "host": DB_HOST,
    "port": DB_PORT,
}

# ==========================================
# 2. EXTRACT FROM BOTH SOURCES
# ==========================================
print("--- STEP 1: EXTRACTING DATA ---")
internal_engine = create_engine(INTERNAL_URI)

raw_customers = pd.read_sql("SELECT * FROM internal_customers;", internal_engine)
raw_orders = pd.read_sql("SELECT * FROM internal_orders;", internal_engine)
raw_products = pd.read_csv("external_products.csv")

print(f"Extracted {len(raw_customers)} customers, {len(raw_orders)} orders, {len(raw_products)} products.")

# ==========================================
# 3. TRANSFORM & VALIDATE
# ==========================================
print("\n--- STEP 2: TRANSFORMING & VALIDATING ---")

# A. Clean Customers: Drop duplicate IDs and records missing full_name
valid_customers = raw_customers.drop_duplicates(subset=["customer_id"]).copy()
missing_names = valid_customers[valid_customers["full_name"].isna()]
if not missing_names.empty:
    print(f"[REJECTED CUSTOMERS] Missing full_name for IDs: {missing_names['customer_id'].tolist()}")
valid_customers = valid_customers.dropna(subset=["full_name"])

# Fill missing emails with unique placeholders so UNIQUE constraint holds
valid_customers["email"] = valid_customers.apply(
    lambda r: r["email"] if pd.notna(r["email"]) else f"missing_{r['customer_id']}@placeholder.local",
    axis=1,
)

# B. Clean Products: Deduplicate & reject negative prices or negative stock
valid_products = raw_products.drop_duplicates(subset=["product_id"]).copy()
bad_products = valid_products[(valid_products["unit_price"] < 0) | (valid_products["stock_quantity"] < 0)]
if not bad_products.empty:
    print(f"[REJECTED PRODUCTS] Negative price/stock for IDs: {bad_products['product_id'].tolist()}")
valid_products = valid_products[(valid_products["unit_price"] >= 0) & (valid_products["stock_quantity"] >= 0)]

# C. Clean Orders: Reject quantity <= 0 and enforce referential integrity before load
valid_orders = raw_orders.drop_duplicates(subset=["order_id"]).copy()
bad_qty = valid_orders[valid_orders["quantity"] <= 0]
if not bad_qty.empty:
    print(f"[REJECTED ORDERS] Non-positive quantity for Order IDs: {bad_qty['order_id'].tolist()}")
valid_orders = valid_orders[valid_orders["quantity"] > 0]

valid_cust_ids = set(valid_customers["customer_id"])
valid_prod_ids = set(valid_products["product_id"])

orphan_orders = valid_orders[
    (~valid_orders["customer_id"].isin(valid_cust_ids)) |
    (~valid_orders["product_id"].isin(valid_prod_ids))
]
if not orphan_orders.empty:
    print(f"[REJECTED ORDERS] Orphan foreign keys for Order IDs: {orphan_orders['order_id'].tolist()}")

valid_orders = valid_orders[
    (valid_orders["customer_id"].isin(valid_cust_ids)) &
    (valid_orders["product_id"].isin(valid_prod_ids))
]

# ==========================================
# 4. LOAD INTO CENTRALIZED DATABASE (Idempotent Upsert)
# ==========================================
print("\n--- STEP 3: LOADING INTO CENTRALIZED_DB ---")
conn = psycopg2.connect(**CENTRAL_CONFIG)
cursor = conn.cursor()

# Create target schema with strict constraints
cursor.execute("""
CREATE TABLE IF NOT EXISTS customers (
    customer_id INT PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    email VARCHAR(150) UNIQUE NOT NULL,
    phone VARCHAR(30),
    address TEXT
);

CREATE TABLE IF NOT EXISTS products (
    product_id INT PRIMARY KEY,
    product_name VARCHAR(150) NOT NULL,
    unit_price NUMERIC(10, 2) NOT NULL CHECK (unit_price >= 0),
    stock_quantity INT NOT NULL CHECK (stock_quantity >= 0)
);

CREATE TABLE IF NOT EXISTS orders (
    order_id INT PRIMARY KEY,
    customer_id INT NOT NULL REFERENCES customers(customer_id),
    product_id INT NOT NULL REFERENCES products(product_id),
    order_date DATE NOT NULL,
    quantity INT NOT NULL CHECK (quantity > 0)
);
""")

# Upsert Customers
for row in valid_customers.itertuples(index=False):
    cursor.execute("""
        INSERT INTO customers (customer_id, full_name, email, phone, address)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (customer_id) DO UPDATE SET
            full_name = EXCLUDED.full_name,
            email = EXCLUDED.email,
            phone = EXCLUDED.phone,
            address = EXCLUDED.address;
    """, (row.customer_id, row.full_name, row.email, row.phone, row.address))

# Upsert Products
for row in valid_products.itertuples(index=False):
    cursor.execute("""
        INSERT INTO products (product_id, product_name, unit_price, stock_quantity)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (product_id) DO UPDATE SET
            product_name = EXCLUDED.product_name,
            unit_price = EXCLUDED.unit_price,
            stock_quantity = EXCLUDED.stock_quantity;
    """, (row.product_id, row.product_name, float(row.unit_price), int(row.stock_quantity)))

# Upsert Orders
for row in valid_orders.itertuples(index=False):
    cursor.execute("""
        INSERT INTO orders (order_id, customer_id, product_id, order_date, quantity)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (order_id) DO UPDATE SET
            customer_id = EXCLUDED.customer_id,
            product_id = EXCLUDED.product_id,
            order_date = EXCLUDED.order_date,
            quantity = EXCLUDED.quantity;
    """, (row.order_id, row.customer_id, row.product_id, row.order_date, int(row.quantity)))

conn.commit()
cursor.close()
conn.close()
print(f"Loaded {len(valid_customers)} customers, {len(valid_products)} products, and {len(valid_orders)} orders cleanly.")

