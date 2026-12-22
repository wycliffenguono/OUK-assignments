# Module 6: E-commerce Data Integration and Sales Prediction

## Layout

- `generate_data.py` creates sample sales, customer and product CSV files in `data/`.
- `etl.py` cleans, merges and loads the data into PostgreSQL (`module6_db`), then builds daily features.
- `eda.py` writes charts and a summary to `outputs/`.
- `train.py` trains Linear Regression, Random Forest and Gradient Boosting models, compares them and saves the best one in `models/`.
- `app.py` is the FastAPI service for metrics, predictions, CSV upload and retraining.
- `frontend/` is the Vue interface.
- `report.odt` documents the project. 

## Run

Activate the shared environment from the parent folder: `source ../../.venv/bin/activate`.

```bash
cd module-6-project
python generate_data.py
python etl.py
python eda.py
python train.py
uvicorn app:app --port 8016
```

Frontend:

```bash
cd frontend
npm install
npm run dev      # uses proxy to port 8016
# or npm run build and open http://127.0.0.1:8016/
```

## API

- `GET /api/metrics` - model scores.
- `GET /api/eda` - EDA summary.
- `POST /api/predict?days=7` - forecast.
- `POST /api/upload` - upload a CSV file (multipart field `file`); runs ETL, retrains and returns a 7-day forecast.
- `POST /api/train` - rerun ETL and training.

Upload CSV columns: `sale_id, date, product_id, customer_id, quantity, unit_price, region, timezone, channel`.

Database: `postgresql://etl_user:etl_pass@localhost:5432/module6_db`.
