
import os
import time
from datetime import datetime, timezone
from dotenv import load_dotenv
from neo4j import GraphDatabase

# Wait for DB to be potentially ready if user just started it
print("Waiting for Neo4j to be ready...")
time.sleep(5)

load_dotenv()

# We use the key functions from tools.py logic directly or just use graphiti if available.
# Since graphiti-core is the main interface being used in tools.py, we should use it to ensure headers/schema match.

try:
    from graphiti_core import Graphiti
except ImportError:
    print("Graphiti Core not installed. Using raw Neo4j.")
    Graphiti = None

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USERNAME", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "password")


import asyncio

async def populate_async():
    print(f"Connecting to {NEO4J_URI}...")
    
    if Graphiti:
        client = Graphiti(uri=NEO4J_URI, user=NEO4J_USER, password=NEO4J_PASSWORD)
        
        # Manually adding episodes from the transcript
        episodes = [
            "User is interested in agentic AI, specifically Crew AI and collaborative AI agents.",
            "User wants to use knowledge graphs for prediction and decision making.",
            "User likes Death Metal and Metalcore genres.",
            "User likes the band Pantera, specifically the albums 'Vulgar Display of Power' and 'Reinventing the Steel'.",
            "User likes the band Slayer, specifically the album 'God Hates Us All'.",
            "User likes Anime.",
            "User's favorite anime include 'Vinland Saga' and 'One Piece'."
        ]
        
        user_id = "user_123"
        conversation_id = "restore_script_1"
        
        for i, content in enumerate(episodes):
            print(f"Ingesting fact {i+1}/{len(episodes)}...")
            try:
                # Using the same method as in tools.py
                await client.add_episode(
                    name="Restored Fact",
                    episode_body=content,
                    source_description=user_id,
                    reference_time=datetime.now(timezone.utc),
                    group_id=conversation_id
                )
            except Exception as e:
                print(f"Failed to ingest: {e}")
                
        print("Population complete!")
    else:
        print("Graphiti client missing, skipping population.")

def populate():
    asyncio.run(populate_async())

if __name__ == "__main__":
    populate()
