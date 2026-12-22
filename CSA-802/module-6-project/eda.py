"""Exploratory data analysis charts for the sales dataset."""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from sqlalchemy import create_engine

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "outputs")
DB_URL = "postgresql+psycopg2://etl_user:etl_pass@localhost:5432/module6_db"


def main():
    os.makedirs(OUT, exist_ok=True)
    engine = create_engine(DB_URL)
    sales = pd.read_sql("SELECT * FROM integrated_sales", engine, parse_dates=["date"])

    monthly = sales.set_index("date")["total_sales"].resample("ME").sum()
    plt.figure(figsize=(9, 4))
    monthly.plot(marker="o")
    plt.title("Monthly Sales Trend")
    plt.ylabel("Total sales")
    plt.xlabel("Month")
    plt.tight_layout()
    plt.savefig(os.path.join(OUT, "sales_trend.png"), dpi=110)
    plt.close()

    by_category = sales.groupby("category")["total_sales"].sum().sort_values()
    plt.figure(figsize=(7, 4))
    by_category.plot(kind="bar")
    plt.title("Sales by Category")
    plt.ylabel("Total sales")
    plt.tight_layout()
    plt.savefig(os.path.join(OUT, "sales_by_category.png"), dpi=110)
    plt.close()

    bins = pd.cut(sales["age"], bins=[17, 25, 35, 45, 60], labels=["18-25", "26-35", "36-45", "46-60"])
    age_sales = sales.groupby(bins, observed=True)["total_sales"].mean()
    plt.figure(figsize=(7, 4))
    age_sales.plot(kind="bar")
    plt.title("Average Sale Value by Customer Age Group")
    plt.ylabel("Average sale value")
    plt.xlabel("Age group")
    plt.tight_layout()
    plt.savefig(os.path.join(OUT, "sales_by_age.png"), dpi=110)
    plt.close()

    popularity = sales.groupby("product_name")["quantity"].sum().sort_values().tail(8)
    plt.figure(figsize=(8, 4))
    popularity.plot(kind="barh")
    plt.title("Product Popularity (Units Sold)")
    plt.xlabel("Units sold")
    plt.tight_layout()
    plt.savefig(os.path.join(OUT, "product_popularity.png"), dpi=110)
    plt.close()

    summary = {
        "rows": int(len(sales)),
        "total_sales": round(float(sales["total_sales"].sum()), 2),
        "avg_order_value": round(float(sales["total_sales"].mean()), 2),
        "date_range": [str(sales["date"].min().date()), str(sales["date"].max().date())],
        "top_category": str(by_category.idxmax()),
        "top_product": str(sales.groupby("product_name")["quantity"].sum().idxmax()),
        "customer_age_mean": round(float(sales["age"].mean()), 1),
    }
    pd.Series(summary).to_json(os.path.join(OUT, "eda_summary.json"), indent=2)
    return summary


if __name__ == "__main__":
    print(main())
