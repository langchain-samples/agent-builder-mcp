"""
Simple search agent that uses Tavily to search the web and answer questions.
"""
from typing import TypedDict, Annotated
from operator import add
from langchain.agents import create_agent 
from langchain_community.tools.tavily_search import TavilySearchResults
from langchain_openai import ChatOpenAI


# Initialize tools
search_tool = TavilySearchResults(max_results=3)
tools = [search_tool]

# Initialize LLM with tools
llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)

system_prompt = """
You are a helpful assistant that can search the web for information.
Use the web search tool to answer the given question. Do not overuse this tool, call it twice at most.

Output your answer in plain text with no formatting.
"""

agent = create_agent(
    model=llm,
    tools=tools,
    system_prompt=system_prompt
)
