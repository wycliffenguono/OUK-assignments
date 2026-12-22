"""Train and compare sales forecasting models."""
import json
import os
import joblib
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
import etl

BASE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.join(BASE, "models")
OUT = os.path.join(BASE, "outputs")
FEATURES = [
    "product_id",
    "category_code",
    "unit_price",
    "rating",
    "day_of_week",
    "month",
    "day",
    "is_weekend",
    "lag_1",
    "lag_7",
    "rolling_7",
    "rolling_30",
]
TARGET = "sales"


def make_models():
    return {
        "LinearRegression": Pipeline([("scale", StandardScaler()), ("model", LinearRegression())]),
        "RandomForest": RandomForestRegressor(n_estimators=120, max_depth=12, random_state=42, n_jobs=-1),
        "GradientBoosting": GradientBoostingRegressor(n_estimators=150, learning_rate=0.05, max_depth=3, random_state=42),
    }


def evaluate(models, train, test):
    results = {}
    for name, model in models.items():
        model.fit(train[FEATURES], train[TARGET])
        pred = model.predict(test[FEATURES])
        results[name] = {
            "mae": round(float(mean_absolute_error(test[TARGET], pred)), 4),
            "rmse": round(float(root_mean_squared_error(test[TARGET], pred)), 4),
        }
    return results


def cross_validate(model, data):
    splitter = TimeSeriesSplit(n_splits=3)
    scores = []
    for tr_idx, va_idx in splitter.split(data):
        tr, va = data.iloc[tr_idx], data.iloc[va_idx]
        model.fit(tr[FEATURES], tr[TARGET])
        pred = model.predict(va[FEATURES])
        scores.append(round(float(root_mean_squared_error(va[TARGET], pred)), 4))
    return scores


def train():
    df = pd.read_csv(os.path.join(OUT, "features.csv"), parse_dates=["date"])
    split_date = df["date"].max() - pd.Timedelta(days=30)
    train_df = df[df["date"] <= split_date]
    test_df = df[df["date"] > split_date]

    models = make_models()
    results = evaluate(models, train_df, test_df)
    best_name = min(results, key=lambda n: results[n]["rmse"])
    best_model = models[best_name]
    best_model.fit(df[FEATURES], df[TARGET])

    cv_scores = cross_validate(make_models()[best_name], train_df)
    test_pred = best_model.predict(test_df[FEATURES])
    test_out = test_df[["date", "product_id", TARGET]].copy()
    test_out["predicted"] = test_pred.round(2)

    os.makedirs(MODELS, exist_ok=True)
    joblib.dump({"model": best_model, "features": FEATURES, "name": best_name}, os.path.join(MODELS, "sales_model.joblib"))
    metrics = {
        "best_model": best_name,
        "train_rows": len(train_df),
        "test_rows": len(test_df),
        "split_date": str(split_date.date()),
        "results": results,
        "cv_rmse_folds": cv_scores,
        "cv_rmse_mean": round(sum(cv_scores) / len(cv_scores), 4),
    }
    with open(os.path.join(OUT, "metrics.json"), "w") as f:
        json.dump(metrics, f, indent=2)
    test_out.to_csv(os.path.join(OUT, "test_predictions.csv"), index=False)
    df.to_csv(os.path.join(OUT, "features.csv"), index=False)
    return metrics


def forecast(days=7):
    bundle = joblib.load(os.path.join(MODELS, "sales_model.joblib"))
    model, features = bundle["model"], bundle["features"]
    df = pd.read_csv(os.path.join(OUT, "features.csv"), parse_dates=["date"])
    df = df.sort_values(["product_id", "date"])
    rows = []

    for product_id, group in df.groupby("product_id"):
        history = group["sales"].tolist()
        last_date = group["date"].iloc[-1]
        meta = group.iloc[-1]
        for step in range(1, days + 1):
            next_date = last_date + pd.Timedelta(days=step)
            row = {
                "product_id": product_id,
                "category_code": meta["category_code"],
                "unit_price": meta["unit_price"],
                "rating": meta["rating"],
                "day_of_week": next_date.dayofweek,
                "month": next_date.month,
                "day": next_date.day,
                "is_weekend": int(next_date.dayofweek >= 5),
                "lag_1": history[-1],
                "lag_7": history[-7],
                "rolling_7": sum(history[-7:]) / 7,
                "rolling_30": sum(history[-30:]) / 30,
            }
            pred = max(0.0, float(model.predict(pd.DataFrame([row])[features])[0]))
            history.append(pred)
            rows.append({"date": next_date.strftime("%Y-%m-%d"), "product_id": int(product_id), "predicted_sales": round(pred, 2)})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    print(json.dumps(train(), indent=2))
    print(forecast().head())
