"""Create the three heterogeneous sources: PostgreSQL table, XML file, CSV file."""
import os
import psycopg2
from sqlalchemy import create_engine, text

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
os.makedirs(DATA, exist_ok=True)
DB_URL = "postgresql+psycopg2://etl_user:etl_pass@localhost:5432/module7_db"
engine = create_engine(DB_URL)

departments = [
    ("CS", "Computer Science"),
    ("BA", "Business Administration"),
    ("EE", "Electrical Engineering"),
]
students = [
    (1, "Amina Wanjiru", "amina@example.ac.ke", "CS", 2, "Nairobi"),
    (2, "Brian Otieno", "brian@example.ac.ke", "CS", 3, "Kisumu"),
    (3, "Cynthia Muthoni", "cynthia@example.ac.ke", "BA", 1, "Mombasa"),
    (4, "David Kiptoo", "david@example.ac.ke", "EE", 2, "Eldoret"),
    (5, "Esther Njeri", "esther@example.ac.ke", "BA", 3, "Nairobi"),
    (6, "Felix Omondi", "felix@example.ac.ke", "EE", 1, "Kisumu"),
]

with engine.begin() as conn:
    conn.execute(text("DROP TABLE IF EXISTS students"))
    conn.execute(text("DROP TABLE IF EXISTS departments"))
    conn.execute(text("""
        CREATE TABLE departments (
            department_code VARCHAR(10) PRIMARY KEY,
            department_name VARCHAR(100) NOT NULL
        )
    """))
    conn.execute(text("""
        CREATE TABLE students (
            student_id INT PRIMARY KEY,
            full_name VARCHAR(120) NOT NULL,
            email VARCHAR(120),
            department_code VARCHAR(10) REFERENCES departments(department_code),
            year_of_study INT,
            city VARCHAR(60)
        )
    """))
    conn.execute(text("INSERT INTO departments VALUES (:a, :b)"), [{"a": a, "b": b} for a, b in departments])
    conn.execute(
        text("INSERT INTO students VALUES (:a, :b, :c, :d, :e, :f)"),
        [{"a": s[0], "b": s[1], "c": s[2], "d": s[3], "e": s[4], "f": s[5]} for s in students],
    )

xml_content = """<?xml version="1.0" encoding="UTF-8"?>
<university>
  <courses>
    <course code="CS101" title="Introduction to Programming" credits="3" department="CS"/>
    <course code="CS205" title="Databases" credits="3" department="CS"/>
    <course code="BA110" title="Principles of Management" credits="2" department="BA"/>
    <course code="EE120" title="Circuit Analysis" credits="4" department="EE"/>
  </courses>
  <enrollments>
    <enrollment id="E1" student="1" course="CS101" semester="2026-S1" date="2026-01-15"/>
    <enrollment id="E2" student="1" course="CS205" semester="2026-S1" date="2026-01-16"/>
    <enrollment id="E3" student="2" course="CS101" semester="2026-S1" date="2026-01-15"/>
    <enrollment id="E4" student="2" course="CS205" semester="2026-S1" date="2026-01-17"/>
    <enrollment id="E5" student="3" course="BA110" semester="2026-S1" date="2026-01-18"/>
    <enrollment id="E6" student="4" course="EE120" semester="2026-S1" date="2026-01-15"/>
    <enrollment id="E7" student="5" course="BA110" semester="2026-S1" date="2026-01-19"/>
    <enrollment id="E8" student="6" course="EE120" semester="2026-S1" date="2026-01-20"/>
  </enrollments>
</university>
"""
with open(os.path.join(DATA, "campus_records.xml"), "w", encoding="utf-8") as f:
    f.write(xml_content)

grades_content = """student_id,course_code,semester,score
1,CS101,2026-S1,78
1,CS205,2026-S1,85
2,CS101,2026-S1,65
2,CS205,2026-S1,72
3,BA110,2026-S1,88
4,EE120,2026-S1,74
5,BA110,2026-S1,91
6,EE120,2026-S1,69
"""
with open(os.path.join(DATA, "grades.csv"), "w", encoding="utf-8") as f:
    f.write(grades_content)

print("Sources created: PostgreSQL (students, departments), XML (courses, enrollments), CSV (grades).")
