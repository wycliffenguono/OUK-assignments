"""SPARQL queries over the integrated graph and validation against the sources."""
import json
import os
import xml.etree.ElementTree as ET
import pandas as pd
from rdflib import Graph
from sqlalchemy import create_engine, text
import mapping

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
OUT = os.path.join(BASE, "outputs")
DB_URL = "postgresql+psycopg2://etl_user:etl_pass@localhost:5432/module7_db"

PREFIXES = """
PREFIX uni: <http://example.org/university#>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
"""

QUERIES = {
    "students_by_department": PREFIXES + """
SELECT ?student ?name ?department WHERE {
  ?student rdf:type uni:Student ;
           uni:fullName ?name ;
           uni:studiesIn ?dept .
  ?dept uni:departmentName ?department .
} ORDER BY ?student
""",
    "average_score_by_course": PREFIXES + """
SELECT ?courseCode ?title (AVG(?score) AS ?avgScore) (COUNT(?enrollment) AS ?students) WHERE {
  ?enrollment rdf:type uni:Enrollment ;
              uni:enrollmentCourse ?course ;
              uni:score ?score .
  ?course uni:courseCode ?courseCode ;
          uni:courseTitle ?title .
} GROUP BY ?courseCode ?title ORDER BY ?courseCode
""",
    "student_course_scores": PREFIXES + """
SELECT ?name ?courseCode ?title ?score WHERE {
  ?student rdf:type uni:Student ;
           uni:fullName ?name ;
           uni:hasEnrollment ?enrollment .
  ?enrollment uni:enrollmentCourse ?course ;
              uni:score ?score .
  ?course uni:courseCode ?courseCode ;
          uni:courseTitle ?title .
} ORDER BY ?name ?courseCode
""",
}


def run_query(graph, key):
    rows = []
    for row in graph.query(QUERIES[key]):
        rows.append({str(k): (float(v) if hasattr(v, "toPython") and isinstance(v.toPython(), float) else str(v)) for k, v in zip(row.labels, row)})
    return rows


def validate(graph):
    checks = []

    # 1. Student count per department: SPARQL vs PostgreSQL
    sparql_dept = {}
    for row in graph.query(PREFIXES + """
        SELECT ?department (COUNT(?student) AS ?count) WHERE {
          ?student rdf:type uni:Student ; uni:studiesIn ?dept .
          ?dept uni:departmentName ?department .
        } GROUP BY ?department
    """):
        sparql_dept[str(row["department"])] = int(row["count"])

    engine = create_engine(DB_URL)
    with engine.connect() as conn:
        sql_counts = dict(conn.execute(text("""
            SELECT d.department_name, COUNT(s.student_id)
            FROM departments d LEFT JOIN students s ON s.department_code = d.department_code
            GROUP BY d.department_name
        """)).all())
    checks.append({
        "check": "Students per department (SPARQL vs PostgreSQL)",
        "match": sparql_dept == {k: int(v) for k, v in sql_counts.items()},
        "sparql": sparql_dept,
        "source": {k: int(v) for k, v in sql_counts.items()},
    })

    # 2. Enrollment count per course: SPARQL vs XML
    sparql_course = {}
    for row in graph.query(PREFIXES + """
        SELECT ?courseCode (COUNT(?enrollment) AS ?count) WHERE {
          ?enrollment rdf:type uni:Enrollment ; uni:enrollmentCourse ?course .
          ?course uni:courseCode ?courseCode .
        } GROUP BY ?courseCode
    """):
        sparql_course[str(row["courseCode"])] = int(row["count"])

    root = ET.parse(os.path.join(DATA, "campus_records.xml")).getroot()
    xml_course = {}
    for e in root.findall("./enrollments/enrollment"):
        code = e.attrib["course"]
        xml_course[code] = xml_course.get(code, 0) + 1
    checks.append({
        "check": "Enrollments per course (SPARQL vs XML)",
        "match": sparql_course == xml_course,
        "sparql": sparql_course,
        "source": xml_course,
    })

    # 3. Average score per course: SPARQL vs CSV
    sparql_avg = {}
    for row in graph.query(PREFIXES + """
        SELECT ?courseCode (AVG(?score) AS ?avgScore) WHERE {
          ?enrollment rdf:type uni:Enrollment ; uni:enrollmentCourse ?course ; uni:score ?score .
          ?course uni:courseCode ?courseCode .
        } GROUP BY ?courseCode
    """):
        sparql_avg[str(row["courseCode"])] = round(float(row["avgScore"]), 2)

    grades = pd.read_csv(os.path.join(DATA, "grades.csv"))
    csv_avg = {k: round(float(v), 2) for k, v in grades.groupby("course_code")["score"].mean().items()}
    checks.append({
        "check": "Average score per course (SPARQL vs CSV)",
        "match": sparql_avg == csv_avg,
        "sparql": sparql_avg,
        "source": csv_avg,
    })

    return checks


def run():
    graph, _ = mapping.run()
    results = {key: run_query(graph, key) for key in QUERIES}
    results["validation"] = validate(graph)
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "validation_report.json"), "w") as f:
        json.dump(results, f, indent=2)
    return results


if __name__ == "__main__":
    out = run()
    for row in out["validation"]:
        print(row["check"], "->", "PASS" if row["match"] else "FAIL")
    print("Students per department:", out["validation"][0]["sparql"])
    print("Average score by course:", out["validation"][2]["sparql"])
