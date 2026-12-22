"""Map the relational, XML and CSV sources into one RDF graph using the ontology."""
import os
import xml.etree.ElementTree as ET
import pandas as pd
from rdflib import Graph, Literal, Namespace, RDF, RDFS, XSD
from sqlalchemy import create_engine, text

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
OUT = os.path.join(BASE, "outputs")
DB_URL = "postgresql+psycopg2://etl_user:etl_pass@localhost:5432/module7_db"
UNI = Namespace("http://example.org/university#")
DATA_NS = Namespace("http://example.org/data/")


def build_graph():
    g = Graph()
    g.parse(os.path.join(BASE, "ontology", "university.ttl"), format="turtle")
    g.bind("uni", UNI)
    g.bind("data", DATA_NS)

    # PostgreSQL: departments and students
    engine = create_engine(DB_URL)
    with engine.connect() as conn:
        departments = conn.execute(text("SELECT * FROM departments")).mappings().all()
        students = conn.execute(text("SELECT * FROM students")).mappings().all()

    for d in departments:
        uri = DATA_NS[f"department/{d['department_code']}"]
        g.add((uri, RDF.type, UNI.Department))
        g.add((uri, UNI.departmentCode, Literal(d["department_code"])))
        g.add((uri, UNI.departmentName, Literal(d["department_name"])))

    for s in students:
        uri = DATA_NS[f"student/{s['student_id']}"]
        g.add((uri, RDF.type, UNI.Student))
        g.add((uri, UNI.studentId, Literal(s["student_id"], datatype=XSD.integer)))
        g.add((uri, UNI.fullName, Literal(s["full_name"])))
        if s["email"]:
            g.add((uri, UNI.email, Literal(s["email"])))
        g.add((uri, UNI.yearOfStudy, Literal(s["year_of_study"], datatype=XSD.integer)))
        if s["city"]:
            g.add((uri, UNI.city, Literal(s["city"])))
        if s["department_code"]:
            g.add((uri, UNI.studiesIn, DATA_NS[f"department/{s['department_code']}"]))

    # XML: courses and enrollments
    tree = ET.parse(os.path.join(DATA, "campus_records.xml"))
    root = tree.getroot()
    for c in root.findall("./courses/course"):
        uri = DATA_NS[f"course/{c.attrib['code']}"]
        g.add((uri, RDF.type, UNI.Course))
        g.add((uri, UNI.courseCode, Literal(c.attrib["code"])))
        g.add((uri, UNI.courseTitle, Literal(c.attrib["title"])))
        g.add((uri, UNI.credits, Literal(int(c.attrib["credits"]), datatype=XSD.integer)))
        g.add((uri, UNI.offeredBy, DATA_NS[f"department/{c.attrib['department']}"]))

    for e in root.findall("./enrollments/enrollment"):
        uri = DATA_NS[f"enrollment/{e.attrib['id']}"]
        student = DATA_NS[f"student/{e.attrib['student']}"]
        course = DATA_NS[f"course/{e.attrib['course']}"]
        g.add((uri, RDF.type, UNI.Enrollment))
        g.add((uri, UNI.semester, Literal(e.attrib["semester"])))
        g.add((uri, UNI.enrolledOn, Literal(e.attrib["date"], datatype=XSD.date)))
        g.add((uri, UNI.enrollmentStudent, student))
        g.add((uri, UNI.enrollmentCourse, course))
        g.add((student, UNI.hasEnrollment, uri))
        g.add((student, UNI.enrolledIn, course))

    # CSV: grades linked to matching enrollment
    grades = pd.read_csv(os.path.join(DATA, "grades.csv"))
    enrollments = {}
    for e in root.findall("./enrollments/enrollment"):
        enrollments[(e.attrib["student"], e.attrib["course"], e.attrib["semester"])] = e.attrib["id"]

    for _, row in grades.iterrows():
        key = (str(row["student_id"]), row["course_code"], row["semester"])
        eid = enrollments.get(key)
        if eid is None:
            eid = f"auto-{row['student_id']}-{row['course_code']}-{row['semester']}"
            uri = DATA_NS[f"enrollment/{eid}"]
            g.add((uri, RDF.type, UNI.Enrollment))
            g.add((uri, UNI.semester, Literal(row["semester"])))
            g.add((uri, UNI.enrollmentStudent, DATA_NS[f"student/{row['student_id']}"]))
            g.add((uri, UNI.enrollmentCourse, DATA_NS[f"course/{row['course_code']}"]))
        uri = DATA_NS[f"enrollment/{eid}"]
        g.add((uri, UNI.score, Literal(int(row["score"]), datatype=XSD.integer)))

    return g


def run():
    os.makedirs(OUT, exist_ok=True)
    g = build_graph()
    path = os.path.join(OUT, "integrated.ttl")
    g.serialize(destination=path, format="turtle")
    return g, path


if __name__ == "__main__":
    graph, path = run()
    print(f"Triples: {len(graph)} -> {path}")
