"""FastAPI service for sales integration, training and prediction."""
import io
import json
import os
import shutil
import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import etl
import train

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "outputs")
UPLOADS = os.path.join(BASE, "data", "uploads")
DIST = os.path.join(BASE, "frontend", "dist")
REQUIRED_COLUMNS = ["sale_id", "date", "product_id", "customer_id", "quantity"]

app = FastAPI(title="Sales Integration and Prediction API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/api/metrics")
def metrics():
    path = os.path.join(OUT, "metrics.json")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="Model not trained yet")
    with open(path) as f:
        return json.load(f)


@app.get("/api/eda")
def eda():
    path = os.path.join(OUT, "eda_summary.json")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="EDA not generated yet")
    with open(path) as f:
        summary = json.load(f)
    summary["charts"] = [n for n in os.listdir(OUT) if n.endswith(".png")]
    return summary


@app.post("/api/upload")
async def upload(file: UploadFile = File(...), retrain: bool = True):
    os.makedirs(UPLOADS, exist_ok=True)
    content = await file.read()
    try:
        df = pd.read_csv(io.BytesIO(content))
    except Exception:
        raise HTTPException(status_code=400, detail="File is not a valid CSV")
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise HTTPException(status_code=400, detail=f"Missing columns: {', '.join(missing)}")

    path = os.path.join(UPLOADS, file.filename or "upload.csv")
    with open(path, "wb") as f:
        f.write(content)
    try:
        stats = etl.run()
        result = train.train() if retrain else None
        predictions = train.forecast(7)
    except Exception as exc:
        os.remove(path)
        raise HTTPException(status_code=400, detail=f"Upload failed: {exc}")

    return {
        "file": file.filename,
        "rows_received": len(df),
        "integration": stats,
        "metrics": result,
        "predictions": predictions.to_dict(orient="records"),
    }


@app.post("/api/predict")
def predict(days: int = 7):
    if days < 1 or days > 30:
        raise HTTPException(status_code=400, detail="days must be between 1 and 30")
    return train.forecast(days).to_dict(orient="records")


@app.post("/api/train")
def retrain():
    etl.run()
    return train.train()


if os.path.isdir(DIST):
    app.mount("/assets", StaticFiles(directory=os.path.join(DIST, "assets")), name="assets")

    @app.get("/")
    def index():
        return FileResponse(os.path.join(DIST, "index.html"))
