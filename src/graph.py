from typing import Literal, Dict, Any
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.messages import SystemMessage, HumanMessage, ToolMessage
from pydantic import BaseModel, Field

from src.state import AgentState
from src.tools import update_kg, query_kg, query_subgraph_for_visualization
from src.prompts import SYSTEM_PROMPT

# Initialize LLM
llm = ChatOpenAI(model="gpt-4o", temperature=0)

# Intent Classification Model
class IntentClassification(BaseModel):
    intent: Literal["CHAT_ONLY", "UPDATE_KG", "QUERY_KG", "DRAW_GRAPH"] = Field(
        ..., description="The classification of the user's request based on the system prompt rules."
    )

classifier_llm = llm.with_structured_output(IntentClassification)

def classify_input(state: AgentState):
    """
    Classifies the user's intent based on the conversation history and system prompt.
    """
    messages = state["messages"]
    # We only need the last message for classification usually, but context helps.
    # We'll pass the system prompt instructions for classification.
    
    classification_prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT),
        ("placeholder", "{messages}"),
        ("system", "Classify the last user message into one of: CHAT_ONLY, UPDATE_KG, QUERY_KG, DRAW_GRAPH.")
    ])
    
    chain = classification_prompt | classifier_llm
    result = chain.invoke({"messages": messages})
    return {"intent": result.intent}

def handle_chat_only(state: AgentState):
    """
    Directly answers the user without KG tools.
    """
    messages = state["messages"]
    prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT),
        ("placeholder", "{messages}")
    ])
    chain = prompt | llm
    response = chain.invoke({"messages": messages})
    return {"messages": [response]}

def handle_update_kg(state: AgentState):
    """
    Calls the update_kg tool.
    """
    last_message = state["messages"][-1].content
    user_id = state.get("user_id", "default_user")
    conversation_id = state.get("conversation_id", "default_conv")
    
    # In a real app, we might use an LLM to extract args, but here we pass the whole text
    # as the tool expects 'message_text'.
    tool_result = update_kg.invoke({
        "message_text": last_message,
        "user_id": user_id,
        "conversation_id": conversation_id
    })
    
    # Create a ToolMessage to represent the result
    # Note: In a pure tool calling flow, we'd have an AIMessage with tool_calls first.
    # Here we are manually invoking. Let's just append the result as a system info or similar,
    # or just generate a response based on it.
    
    # Let's generate a response confirming the update.
    response_prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT),
        ("placeholder", "{messages}"),
        ("system", "Tool Output: {tool_output}\nSynthesize a clear, grounded answer to the user.")
    ])
    chain = response_prompt | llm
    response = chain.invoke({"messages": state["messages"], "tool_output": str(tool_result)})
    
    return {"messages": [response]}

def handle_query_kg(state: AgentState):
    """
    Calls the query_kg tool.
    """
    last_message = state["messages"][-1].content
    user_id = state.get("user_id", "default_user")
    conversation_id = state.get("conversation_id", "default_conv")
    
    tool_result = query_kg.invoke({
        "question_text": last_message,
        "user_id": user_id,
        "conversation_id": conversation_id
    })
    
    response_prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT),
        ("placeholder", "{messages}"),
        ("system", "Tool Output: {tool_output}\nSynthesize a clear, grounded answer to the user.")
    ])
    chain = response_prompt | llm
    response = chain.invoke({"messages": state["messages"], "tool_output": str(tool_result)})
    
    return {"messages": [response]}

def handle_draw_graph(state: AgentState):
    """
    Calls the query_subgraph_for_visualization tool.
    """
    last_message = state["messages"][-1].content
    user_id = state.get("user_id", "default_user")
    conversation_id = state.get("conversation_id", "default_conv")
    
    tool_result = query_subgraph_for_visualization.invoke({
        "question_text": last_message,
        "user_id": user_id,
        "conversation_id": conversation_id
    })
    
    # If tool result is a complex dict (nodes/edges), we probably don't want to dump the whole thing
    # into the context if it's huge. But for now, let's assume it's okay or summarized.
    # The visualization tool creates a file, so maybe we just say that.
    
    summary_message = "Graph visualization generated."
    if isinstance(tool_result, dict) and "error" in tool_result:
         summary_message = f"Error generating graph: {tool_result['error']}"
    
    response_prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT),
        ("placeholder", "{messages}"),
        ("system", "Tool Output: {tool_output}\nSynthesize a clear, grounded answer to the user. Clearly separate the human-friendly explanation from the machine-friendly graph specification.")
    ])
    chain = response_prompt | llm
    
    # Pass string representation safely
    response = chain.invoke({"messages": state["messages"], "tool_output": str(tool_result)})
    
    return {"messages": [response]}

# Define the graph
workflow = StateGraph(AgentState)

workflow.add_node("classify", classify_input)
workflow.add_node("chat_only", handle_chat_only)
workflow.add_node("update_kg", handle_update_kg)
workflow.add_node("query_kg", handle_query_kg)
workflow.add_node("draw_graph", handle_draw_graph)

workflow.set_entry_point("classify")

def route_intent(state: AgentState):
    intent = state["intent"]
    if intent == "UPDATE_KG":
        return "update_kg"
    elif intent == "QUERY_KG":
        return "query_kg"
    elif intent == "DRAW_GRAPH":
        return "draw_graph"
    else:
        return "chat_only"

workflow.add_conditional_edges(
    "classify",
    route_intent,
    {
        "chat_only": "chat_only",
        "update_kg": "update_kg",
        "query_kg": "query_kg",
        "draw_graph": "draw_graph"
    }
)

workflow.add_edge("chat_only", END)
workflow.add_edge("update_kg", END)
workflow.add_edge("query_kg", END)
workflow.add_edge("draw_graph", END)

graph = workflow.compile()
