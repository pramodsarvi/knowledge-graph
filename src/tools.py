import os
import json
from typing import Dict, Any, Optional, List
from langchain_core.tools import tool
from neo4j import GraphDatabase
from datetime import datetime, timezone

# Try importing Graphiti, handle if not installed yet
try:
    from graphiti_core import Graphiti
except ImportError:
    Graphiti = None

# Initialize connection details from environment variables
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USERNAME", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "password")

def get_graphiti_client():
    """
    Factory to get the Graphiti client.
    Note: You may need to configure the LLM and Embedding model here depending on 
    graphiti-core's specific initialization requirements.
    """
    if Graphiti:
        # Assuming standard initialization. Adjust arguments as per actual library version.
        return Graphiti(
            uri=NEO4J_URI, 
            user=NEO4J_USER, 
            password=NEO4J_PASSWORD
        )
    return None

def get_neo4j_driver():
    """Factory to get a direct Neo4j driver for custom queries."""
    return GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))

@tool
def update_kg(message_text: str, user_id: str, conversation_id: str, ts: Optional[str] = None) -> str:
    """
    Ingest the provided message as an Episode into the knowledge graph.
    Extract entities, relationships, and temporal information.
    """
    client = get_graphiti_client()
    if not client:
        return "Graphiti client is not available. Please ensure graphiti-core is installed."

    try:
        # Ingest the episode
        # Note: Adjust 'add_episode' to the actual method name (e.g. 'ingest', 'add_fact')
        client.add_episode(
            name="User Message",
            episode_body=message_text,
            source_description=user_id,
            reference_time=datetime.now(timezone.utc),
            group_id=conversation_id
        )
        return f"Successfully updated KG with message: {message_text}"
    except Exception as e:
        return f"Error updating KG: {str(e)}"

@tool
def query_kg(question_text: str, user_id: str, conversation_id: str, options: Optional[Dict[str, Any]] = None) -> str:
    """
    Query the knowledge graph for relevant entities and relationships.
    """
    client = get_graphiti_client()
    if not client:
        return "Graphiti client is not available."

    try:
        # Perform hybrid search
        results = client.search(
            query=question_text,
            conversation_id=conversation_id
        )
        # Format results as a string
        return f"KG Query Result: {results}"
    except Exception as e:
        return f"Error querying KG: {str(e)}"

@tool
def query_subgraph_for_visualization(question_text: str, user_id: str, conversation_id: str, options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Return a compact graph specification (nodes + edges) for visualization.
    Also generates a 'graph_visualization.html' file in the current directory.
    """
    driver = get_neo4j_driver()
    
    # Check if question_text is a generic request and clear it if so to show more nodes
    generic_terms = ["visualize", "show graph", "draw graph", "plot", "visualise", "graph", "see"]
    # If the text is short and contains generic terms, assume they want a general overview
    if question_text and len(question_text.split()) < 5 and any(term in question_text.lower() for term in generic_terms):
        question_text = ""
    
    # Cypher query to fetch relevant subgraph
    # We search for nodes matching the text, or return a default subgraph if text is empty
    query = """
    MATCH (n)-[r]->(m)
    WHERE ($text = '' OR toLower(n.name) CONTAINS toLower($text) OR toLower(m.name) CONTAINS toLower($text))
    RETURN n, r, m
    LIMIT 100
    """
    
    nodes = {}
    edges = []
    
    try:
        with driver.session() as session:
            result = session.run(query, text=question_text or "")
            for record in result:
                n = record["n"]
                m = record["m"]
                r = record["r"]
                
                # Helper to safely extract ID and labels
                def process_node(node):
                    node_id = str(node.element_id) if hasattr(node, 'element_id') else str(node.id)
                    # Try to get a label (Name > title > id)
                    label_text = node.get("name") or node.get("title") or list(node.labels)[0] if node.labels else node_id
                    
                    # Filter out embeddings to save space/tokens
                    props = {k: v for k, v in dict(node).items() if "embedding" not in k.lower()}
                    
                    return {
                        "id": node_id,
                        "label": str(label_text),
                        "group": list(node.labels)[0] if node.labels else "Node",
                        "title": json.dumps(props, indent=2, default=str) # Tooltip with safe serialization
                    }

                n_data = process_node(n)
                m_data = process_node(m)
                
                nodes[n_data["id"]] = n_data
                nodes[m_data["id"]] = m_data
                
                # Filter out embeddings from edges too
                edge_props = {k: v for k, v in dict(r).items() if "embedding" not in k.lower()}
                
                edges.append({
                    "from": n_data["id"],
                    "to": m_data["id"],
                    "label": r.type,
                    "title": json.dumps(edge_props, indent=2, default=str), # Tooltip with safe serialization
                    "arrows": "to"
                })
                
        data = {
            "nodes": list(nodes.values()),
            "edges": edges
        }
        
        # Generator HTML visualization
        html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <title>Graphiti Knowledge Graph</title>
    <script type="text/javascript" src="https://unpkg.com/vis-network/standalone/umd/vis-network.min.js"></script>
    <style type="text/css">
        body {{ font-family: sans-serif; margin: 0; padding: 20px; background: #f0f2f5; }}
        #mynetwork {{
            width: 100%;
            height: 85vh;
            border: 1px solid #ddd;
            background: white;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        h2 {{ color: #333; }}
        .controls {{ margin-bottom: 10px; color: #666; }}
    </style>
</head>
<body>
    <h2>Knowledge Graph Visualization</h2>
    <div class="controls">Interactive graph. Scroll to zoom, drag to pan, click nodes for details.</div>
    <div id="mynetwork"></div>
    <script type="text/javascript">
        var nodes = new vis.DataSet({json.dumps(data['nodes'], default=str)});
        var edges = new vis.DataSet({json.dumps(data['edges'], default=str)});
        var container = document.getElementById('mynetwork');
        var data = {{
            nodes: nodes,
            edges: edges
        }};
        var options = {{
            nodes: {{
                shape: 'dot',
                size: 20,
                font: {{
                    size: 14,
                    face: 'Segoe UI, Roboto, Helvetica, Arial, sans-serif'
                }},
                borderWidth: 2,
                shadow: true
            }},
            edges: {{
                width: 1.5,
                smooth: {{
                    type: 'continuous'
                }},
                color: {{ color: '#848484', highlight: '#d62d20' }},
                font: {{ align: 'middle', size: 10 }}
            }},
            physics: {{
                stabilization: false,
                barnesHut: {{
                    gravitationalConstant: -20000,
                    springConstant: 0.04,
                    springLength: 120
                }}
            }},
            layout: {{
                randomSeed: 2
            }}
        }};
        var network = new vis.Network(container, data, options);
    </script>
</body>
</html>
        """
        
        # Write to file
        output_path = os.path.join(os.getcwd(), "graph_visualization.html")
        with open(output_path, "w") as f:
            f.write(html_content)
            
        return data
        
    except Exception as e:
        return {"error": str(e), "nodes": [], "edges": []}
