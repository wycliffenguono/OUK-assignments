import csv
import psycopg2

# ==========================================
# POSTGRESQL CONNECTION CONFIG
# ==========================================
PG_CONFIG = {
    "dbname": "internal_db",
    "user": "etl_user", 
    "password": "etl_pass", 
    "host": "localhost",
    "port": "5432"
}

# ==========================================
# 1. POPULATE INTERNAL RELATIONAL DB (PostgreSQL)
# ==========================================
conn = psycopg2.connect(**PG_CONFIG)
cursor = conn.cursor()

cursor.execute("""
DROP TABLE IF EXISTS internal_orders;
DROP TABLE IF EXISTS internal_customers;

CREATE TABLE internal_customers (
    customer_id INT PRIMARY KEY,
    full_name VARCHAR(150),
    email VARCHAR(150),
    phone VARCHAR(30),
    address TEXT
);

CREATE TABLE internal_orders (
    order_id INT PRIMARY KEY,
    customer_id INT,
    product_id INT,
    order_date DATE,
    quantity INT
);
""")

customers_data = [
    (1, "Alice Kamau", "alice.kamau@example.com", "+254711000111", "Kasarani, Nairobi"),
    (2, "Brian Ochieng", None, "+254722000222", "Milimani, Kisumu"),
    (3, "Cynthia Wanjiku", "cynthia.w@example.com", "+254733000333", "Westlands, Nairobi"),
    (4, "David Mutua", "david.mutua@example.com", "+254744000444", "Nyali, Mombasa"),
    (5, None, "noname@example.com", "+254755000555", "Eldoret")  # Invalid: missing name
]

orders_data = [
    (1001, 1, 101, "2026-12-01", 2),
    (1002, 1, 102, "2026-12-03", 1),
    (1003, 2, 102, "2026-12-05", 3),
    (1004, 3, 104, "2026-12-07", 1),
    (1005, 4, 101, "2026-12-09", 4),
    (1006, 3, 105, "2026-12-10", 2),
    (1007, 2, 103, "2026-12-11", 1),   # References product 103 (negative price in CSV)
    (1008, 4, 102, "2026-12-12", -2)   # Invalid: negative order quantity
]

cursor.executemany(
    "INSERT INTO internal_customers VALUES (%s, %s, %s, %s, %s);",
    customers_data
)
cursor.executemany(
    "INSERT INTO internal_orders VALUES (%s, %s, %s, %s, %s);",
    orders_data
)

conn.commit()
cursor.close()
conn.close()
print("Populated PostgreSQL 'internal_db' successfully.")

# ==========================================
# 2. CREATE EXTERNAL PRODUCTS CSV
# ==========================================
products_rows = [
    ["product_id", "product_name", "unit_price", "stock_quantity"],
    [101, "Wireless Mouse", 25.00, 50],
    [102, "Mechanical Keyboard", 85.00, 30],
    [103, "USB-C Multiport Hub", -15.00, 20],  # Invalid: negative price
    [104, "27-Inch 4K Monitor", 320.00, 12],
    [105, "Noise-Canceling Headphones", 150.00, 18],
    [105, "Noise-Canceling Headphones", 150.00, 18]  # Duplicate row
]

with open("external_products.csv", mode="w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerows(products_rows)

print("Created 'external_products.csv' successfully.")

