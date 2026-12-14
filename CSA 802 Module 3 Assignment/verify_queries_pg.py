import pandas as pd
from sqlalchemy import create_engine

# ==========================================
# CONFIGURATION
# ==========================================
DB_USER = "etl_user"
DB_PASS = "etl_pass"
DB_HOST = "localhost"
DB_PORT = "5432"

CENTRAL_URI = f"postgresql+psycopg2://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/centralized_db"
engine = create_engine(CENTRAL_URI)

queries = {
    "1. Customer Details with Ordered Products": """
        SELECT 
            c.customer_id,
            c.full_name,
            c.email,
            o.order_id,
            o.order_date,
            p.product_name,
            o.quantity,
            p.unit_price
        FROM orders o
        JOIN customers c ON o.customer_id = c.customer_id
        JOIN products p ON o.product_id = p.product_id
        ORDER BY o.order_date DESC;
    """,
    "2. Total Value of Orders per Customer": """
        SELECT 
            c.customer_id,
            c.full_name,
            COUNT(o.order_id) AS total_orders,
            COALESCE(SUM(o.quantity * p.unit_price), 0.00) AS total_spent
        FROM customers c
        LEFT JOIN orders o ON c.customer_id = o.customer_id
        LEFT JOIN products p ON o.product_id = p.product_id
        GROUP BY c.customer_id, c.full_name
        ORDER BY total_spent DESC;
    """,
    "3. Products Filtered by Price Range (50 to 200)": """
        SELECT 
            product_id, 
            product_name, 
            unit_price, 
            stock_quantity
        FROM products
        WHERE unit_price BETWEEN 50.00 AND 200.00
        ORDER BY unit_price ASC;
    """,
    "4. Customers with Orders Exceeding 150": """
        SELECT 
            c.customer_id,
            c.full_name,
            SUM(o.quantity * p.unit_price) AS total_spent
        FROM customers c
        JOIN orders o ON c.customer_id = o.customer_id
        JOIN products p ON o.product_id = p.product_id
        GROUP BY c.customer_id, c.full_name
        HAVING SUM(o.quantity * p.unit_price) > 150.00
        ORDER BY total_spent DESC;
    """,
    "5. Final Report: Total Orders and Revenue per Product": """
        SELECT 
            p.product_id,
            p.product_name,
            p.unit_price,
            COUNT(DISTINCT o.customer_id) AS unique_buyers,
            COALESCE(SUM(o.quantity), 0) AS total_units_sold,
            COALESCE(SUM(o.quantity * p.unit_price), 0.00) AS total_revenue
        FROM products p
        LEFT JOIN orders o ON p.product_id = o.product_id
        GROUP BY p.product_id, p.product_name, p.unit_price
        ORDER BY total_revenue DESC;
    """
}

for title, sql in queries.items():
    print("=" * 65)
    print(title)
    print("=" * 65)
    df = pd.read_sql(sql, engine)
    print(df.to_string(index=False))
    print("\n")

