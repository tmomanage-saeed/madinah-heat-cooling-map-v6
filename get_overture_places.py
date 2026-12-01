# Overture Maps places (release 2026-11-18.0) for the Madinah bounding box -> places_madinah.csv
import duckdb
c = duckdb.connect(); c.execute("INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial; SET s3_region='us-west-2';")
q = """COPY (SELECT id, names.primary AS name, basic_category AS cat, taxonomy.primary AS tax, confidence, operating_status AS st,
  (bbox.xmin+bbox.xmax)/2 AS lon, (bbox.ymin+bbox.ymax)/2 AS lat
  FROM read_parquet('s3://overturemaps-us-west-2/release/2026-11-18.0/theme=places/type=place/*.parquet', hive_partitioning=1)
  WHERE bbox.xmin BETWEEN 39.40 AND 39.85 AND bbox.ymin BETWEEN 24.30 AND 24.70) TO 'places_madinah.csv' (HEADER)"""
c.execute(q)
print(c.execute("SELECT count(*) FROM 'places_madinah.csv'").fetchall())
print(c.execute("SELECT cat, count(*) n FROM 'places_madinah.csv' GROUP BY 1 ORDER BY 2 DESC LIMIT 40").fetchall())
