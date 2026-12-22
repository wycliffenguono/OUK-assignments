# Module 7: Semantic Data Integration

Three sources are mapped into one RDF graph that follows an OWL ontology and is queried with SPARQL.

## Sources

- PostgreSQL (`module7_db`): tables `students` and `departments` (relational source).
- XML (`data/campus_records.xml`): courses and enrollments.
- CSV (`data/grades.csv`): scores per student and course.

## Files

- `ontology/university.ttl` - OWL ontology (classes, object properties, data properties).
- `setup_sources.py` - creates the PostgreSQL tables, XML file and CSV file.
- `mapping.py` - maps all three sources into RDF and writes `outputs/integrated.ttl`.
- `queries.py` - SPARQL queries plus validation against the original sources.
- `app.py` - FastAPI endpoints for the graph.
- `report.odt` - project report.

## Run

```bash
source ../.venv/bin/activate
cd module-7-project
python setup_sources.py
python mapping.py
python queries.py
uvicorn app:app --port 8017
```

## API

- `GET /api/students`
- `GET /api/course-stats`
- `GET /api/scores`
- `GET /api/query` is `POST /api/query` with JSON `{"sparql": "SELECT ..."}`.
- `GET /api/validation`

## Protégé steps

1. Open `ontology/university.ttl` in Protege (File > Open, Turtle format).
2. Check classes and properties in the Class and Property tabs.
3. Save as `university.owl` if you need OWL/XML format.
4. Use OntoGraf or the "Ontology" visualization to export a class diagram image.
