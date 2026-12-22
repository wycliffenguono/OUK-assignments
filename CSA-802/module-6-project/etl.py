"""Clean, merge and load the e-commerce data, then build daily sales features."""
import glob
import os
import pandas as pd
from sqlalchemy import create_engine, text

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
DB_URL = "postgresql+psycopg2://etl_user:etl_pass@localhost:5432/module6_db"
engine = create_engine(DB_URL)


def load_csv(name):
    return pd.read_csv(os.path.join(DATA, name))


def load_uploads():
    files = sorted(glob.glob(os.path.join(DATA, "uploads", "*.csv")))
    if not files:
        return pd.DataFrame()
    frames = [pd.read_csv(f) for f in files]
    return pd.concat(frames, ignore_index=True)


def clean_products(df):
    df = df.drop_duplicates(subset=["product_id"]).copy()
    df = df[df["unit_price"] > 0]
    df["rating"] = df["rating"].fillna(df["rating"].mean().round(2))
    return df


def clean_customers(df):
    df = df.drop_duplicates(subset=["customer_id"]).copy()
    df["age"] = df["age"].fillna(df["age"].median())
    df["region"] = df["region"].fillna("Unknown")
    return df


def clean_sales(df, products):
    df = df.copy()
    df["sale_id"] = df["sale_id"].astype(str)
    df = df.drop_duplicates(subset=["sale_id"])
    df["date"] = pd.to_datetime(df["date"], errors="coerce", utc=True).dt.tz_convert("UTC").dt.tz_localize(None)
    df = df.dropna(subset=["date", "product_id", "customer_id"])
    df["product_id"] = df["product_id"].astype(int)
    df["customer_id"] = df["customer_id"].astype(int)

    median_qty = df["quantity"].median()
    df["quantity"] = df["quantity"].fillna(median_qty)
    df = df[df["quantity"] > 0]

    # Cap extreme quantities at the 99th percentile.
    cap = df["quantity"].quantile(0.99)
    df.loc[df["quantity"] > cap, "quantity"] = cap

    price_map = products.set_index("product_id")["unit_price"]
    df["unit_price"] = df["unit_price"].astype(float)
    df.loc[df["unit_price"].isna() | (df["unit_price"] <= 0), "unit_price"] = df["product_id"].map(price_map)
    df = df.dropna(subset=["unit_price"])
    df["total_sales"] = (df["quantity"] * df["unit_price"]).round(2)
    return df


def build_integrated():
    products = clean_products(load_csv("products.csv"))
    customers = clean_customers(load_csv("customers.csv"))
    raw_sales = pd.concat([load_csv("sales.csv"), load_uploads()], ignore_index=True)
    sales = clean_sales(raw_sales, products)

    customer_profile = customers.rename(columns={"region": "customer_region", "preferred_channel": "customer_channel"})
    product_info = products.rename(columns={"unit_price": "catalog_price"})
    merged = sales.merge(product_info, on="product_id", how="inner")
    merged = merged.merge(customer_profile, on="customer_id", how="left")
    merged["age"] = merged["age"].fillna(merged["age"].median())
    merged["customer_region"] = merged["customer_region"].fillna("Unknown")
    return products, customers, sales, merged


def build_features(merged):
    daily = (
        merged.groupby(["date", "product_id"])
        .agg(
            quantity_sold=("quantity", "sum"),
            sales=("total_sales", "sum"),
            customers=("customer_id", "nunique"),
        )
        .reset_index()
    )
    meta = (
        merged.groupby("product_id")
        .agg(category=("category", "first"), catalog_price=("catalog_price", "first"), rating=("rating", "first"))
        .reset_index()
    )
    meta = meta.rename(columns={"catalog_price": "unit_price"})
    daily = daily.merge(meta, on="product_id", how="left")

    # Fill missing product-days with zero sales.
    full_index = pd.MultiIndex.from_product(
        [pd.date_range(daily["date"].min(), daily["date"].max()), daily["product_id"].unique()],
        names=["date", "product_id"],
    )
    daily = daily.set_index(["date", "product_id"]).reindex(full_index).reset_index()
    for col in ["quantity_sold", "sales", "customers"]:
        daily[col] = daily[col].fillna(0)
    daily = daily.sort_values(["product_id", "date"])
    daily[["category", "unit_price", "rating"]] = daily.groupby("product_id")[
        ["category", "unit_price", "rating"]
    ].ffill().bfill()

    daily["category_code"] = daily["category"].astype("category").cat.codes
    daily["day_of_week"] = daily["date"].dt.dayofweek
    daily["month"] = daily["date"].dt.month
    daily["day"] = daily["date"].dt.day
    daily["is_weekend"] = (daily["day_of_week"] >= 5).astype(int)

    group = daily.groupby("product_id")["sales"]
    daily["lag_1"] = group.shift(1)
    daily["lag_7"] = group.shift(7)
    daily["rolling_7"] = group.transform(lambda s: s.shift(1).rolling(7, min_periods=1).mean())
    daily["rolling_30"] = group.transform(lambda s: s.shift(1).rolling(30, min_periods=1).mean())
    daily = daily.dropna(subset=["lag_7"]).reset_index(drop=True)
    return daily


def save(products, customers, sales, merged, features):
    with engine.begin() as conn:
        products.to_sql("products", conn, if_exists="replace", index=False)
        customers.to_sql("customers", conn, if_exists="replace", index=False)
        sales.to_sql("sales_clean", conn, if_exists="replace", index=False)
        merged.to_sql("integrated_sales", conn, if_exists="replace", index=False)
        features.to_sql("sales_features", conn, if_exists="replace", index=False)
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_sales_date ON integrated_sales (date)"))
    os.makedirs(os.path.join(BASE, "outputs"), exist_ok=True)
    features.to_csv(os.path.join(BASE, "outputs", "features.csv"), index=False)


def run():
    products, customers, sales, merged = build_integrated()
    features = build_features(merged)
    save(products, customers, sales, merged, features)
    return {
        "raw_rows": len(sales),
        "products": len(products),
        "customers": len(customers),
        "feature_rows": len(features),
    }


if __name__ == "__main__":
    print(run())
