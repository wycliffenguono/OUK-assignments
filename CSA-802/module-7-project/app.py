"""FastAPI interface for querying the integrated university RDF graph."""
import json
import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import mapping
import queries

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "outputs")
app = FastAPI(title="Semantic Data Integration API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

graph = None


def get_graph():
    global graph
    if graph is None:
        graph, _ = mapping.run()
    return graph


class QueryRequest(BaseModel):
    sparql: str


@app.get("/api/students")
def students():
    return queries.run_query(get_graph(), "students_by_department")


@app.get("/api/course-stats")
def course_stats():
    return queries.run_query(get_graph(), "average_score_by_course")


@app.get("/api/scores")
def scores():
    return queries.run_query(get_graph(), "student_course_scores")


@app.get("/api/validation")
def validation():
    path = os.path.join(OUT, "validation_report.json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)["validation"]
    return queries.validate(get_graph())


@app.post("/api/query")
def run_sparql(req: QueryRequest):
    q = req.sparql.strip()
    if not q.upper().startswith(("SELECT", "PREFIX", "ASK")):
        raise HTTPException(status_code=400, detail="Only SELECT and ASK queries are allowed")
    try:
        rows = []
        result = get_graph().query(q)
        for row in result:
            rows.append({str(k): str(v) for k, v in zip(row.labels, row)})
        return {"columns": list(rows[0].keys()) if rows else [], "rows": rows}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/")
def root():
    return {"service": "Semantic Data Integration", "triples": len(get_graph()), "docs": "/docs"}
