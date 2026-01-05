
from neo4j import GraphDatabase
import os
from dotenv import load_dotenv

load_dotenv()
uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
user = os.getenv("NEO4J_USERNAME", "neo4j")
password = os.getenv("NEO4J_PASSWORD", "password")

driver = GraphDatabase.driver(uri, auth=(user, password))
try:
    with driver.session() as session:
        session.run("RETURN vector.similarity.cosine([1.0, 2.0], [2.0, 3.0])")
        print("Vector function works")
except Exception as e:
    print(f"Vector function failed: {e}")
