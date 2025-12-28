"""
Simple summarizer graph that takes input text and returns a summary.
"""
from typing import TypedDict
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI


llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
prompt = """
Please provide a concise summary of the following text:

{text}

Summary:"""

class SummarizerState(TypedDict):
    """State for the summarizer graph."""
    text: str
    summary: str

def summarize(state: SummarizerState) -> SummarizerState:
    """Summarize the input text using an LLM."""
    text = state['text']
    response = llm.invoke(prompt.format(text=text))
    return {"summary": response.content}


# Build the graph
graph = StateGraph(SummarizerState)

# Add the summarize node
graph.add_node("summarize", summarize)
graph.set_entry_point("summarize")
graph.add_edge("summarize", END)

agent = graph.compile()
