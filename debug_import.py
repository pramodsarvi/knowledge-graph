
try:
    import graphiti_core
    print("Import successful")
    from graphiti_core import GraphitiClient
    print("GraphitiClient imported")
except ImportError as e:
    print(f"ImportError: {e}")
except Exception as e:
    print(f"Other Error: {e}")
