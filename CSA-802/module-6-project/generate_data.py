"""Create sample e-commerce datasets with common data quality problems."""
import os
import random
import pandas as pd

random.seed(42)
BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
os.makedirs(DATA, exist_ok=True)

products = [
    (101, "Wireless Mouse", "Electronics", 25.0, 120, 4.3),
    (102, "Mechanical Keyboard", "Electronics", 85.0, 60, 4.6),
    (103, "USB-C Hub", "Electronics", 40.0, 80, 4.1),
    (104, "Desk Lamp", "Home", 30.0, 90, 4.4),
    (105, "Coffee Maker", "Home", 120.0, 35, None),
    (106, "Running Shoes", "Fashion", 70.0, 50, 4.2),
    (107, "Backpack", "Fashion", 45.0, 70, 4.5),
    (108, "Water Bottle", "Sports", 15.0, 200, 4.0),
]
categories = ["Electronics", "Home", "Fashion", "Sports"]

product_rows = [list(p) for p in products]
product_rows.append([101, "Wireless Mouse", "Electronics", 25.0, 120, 4.3])  # duplicate
product_rows[2][3] = -40.0  # bad price
products_df = pd.DataFrame(
    product_rows,
    columns=["product_id", "product_name", "category", "unit_price", "stock", "rating"],
)
products_df.to_csv(os.path.join(DATA, "products.csv"), index=False)

regions = ["Nairobi", "Mombasa", "Kisumu", "Eldoret"]
customers = []
for cid in range(1, 61):
    customers.append(
        [
            cid,
            random.randint(18, 60) if random.random() > 0.08 else None,
            random.choice(["Male", "Female"]),
            random.choice(regions),
            random.choice(["web", "mobile", "store"]),
            random.randint(1, 80),
        ]
    )
customers.append(customers[4])  # duplicate
customers_df = pd.DataFrame(
    customers,
    columns=[
        "customer_id",
        "age",
        "gender",
        "region",
        "preferred_channel",
        "browsing_sessions",
    ],
)
customers_df.to_csv(os.path.join(DATA, "customers.csv"), index=False)

dates = pd.date_range("2025-01-01", "2026-11-30", freq="D")
sales = []
sid = 1
for d in dates:
    week = d.dayofweek
    season = 1.25 if d.month in (11, 12) else 1.0
    for p in products:
        base = 2 if p[0] in (101, 108) else 1
        trend = 1.0 + (d - dates[0]).days / 3000
        expected = base * (1.3 if week >= 5 else 1.0) * season * trend
        qty = max(0, int(random.gauss(expected, expected * 0.35)))
        if qty == 0:
            continue
        cid = random.randint(1, 60)
        region = random.choice(regions)
        price = p[3]
        sales.append(
            [
                f"S{sid:06d}",
                d.strftime("%Y-%m-%d"),
                p[0],
                cid,
                qty,
                price,
                region,
                "UTC",
                random.choice(["web", "mobile", "store"]),
            ]
        )
        sid += 1

# Inject data quality issues
sales[10][4] = None  # missing quantity
sales[20][4] = -3  # negative quantity
sales[30][4] = 250  # outlier
sales.append(list(sales[5]))  # duplicate row
sales.append(list(sales[50]))  # duplicate row
sales_df = pd.DataFrame(
    sales,
    columns=[
        "sale_id",
        "date",
        "product_id",
        "customer_id",
        "quantity",
        "unit_price",
        "region",
        "timezone",
        "channel",
    ],
)
sales_df.to_csv(os.path.join(DATA, "sales.csv"), index=False)

print(f"products={len(products_df)} customers={len(customers_df)} sales={len(sales_df)}")
