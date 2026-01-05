
import os
from neo4j import GraphDatabase
from dotenv import load_dotenv
import json

load_dotenv()
uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
user = os.getenv("NEO4J_USERNAME", "neo4j")
password = os.getenv("NEO4J_PASSWORD", "password")

driver = GraphDatabase.driver(uri, auth=(user, password))

print("--- Node Labels ---")
with driver.session() as session:
    result = session.run("CALL db.labels()")
    print([r[0] for r in result])

print("\n--- Relationship Types ---")
with driver.session() as session:
    result = session.run("CALL db.relationshipTypes()")
    print([r[0] for r in result])

print("\n--- Sample Nodes ---")
with driver.session() as session:
    result = session.run("MATCH (n) RETURN n LIMIT 5")
    for r in result:
        print(r['n'].labels, dict(r['n']))

print("\n--- Sample Relationships ---")
with driver.session() as session:
    result = session.run("MATCH ()-[r]->() RETURN r LIMIT 5")
    for r in result:
        print(r['r'].type, dict(r['r']))

print("\n--- Total Nodes ---")
with driver.session() as session:
    print(session.run("MATCH (n) RETURN count(n) as count").single()['count'])
