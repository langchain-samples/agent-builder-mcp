#!/usr/bin/env python3
"""
Consolidated script to test LangGraph agents via the API
"""
import requests
import json
import os
import sys
import argparse
from typing import Optional, Dict, Any
from dotenv import load_dotenv

load_dotenv()

# Configuration
BASE_URL = os.getenv("LANGSMITH_BASE_URL", "http://127.0.0.1:2024")
API_KEY = os.getenv("LANGSMITH_API_KEY", "")

def print_json(data):
    """Pretty print JSON"""
    print(json.dumps(data, indent=2))

def make_request(method: str, endpoint: str, data: Optional[Dict] = None) -> Any:
    """Make HTTP request to the API"""
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json"
    }
    if API_KEY:
        headers["X-Api-Key"] = API_KEY

    url = f"{BASE_URL}{endpoint}"

    try:
        if method.upper() == "GET":
            response = requests.get(url, headers=headers, timeout=30)
        elif method.upper() == "POST":
            response = requests.post(url, headers=headers, json=data or {}, timeout=30)
        else:
            raise ValueError(f"Unsupported method: {method}")

        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Error: {e}")
        if hasattr(e, 'response') and e.response is not None:
            print(f"Response: {e.response.text}")
        sys.exit(1)

def list_assistants():
    """List all available assistants"""
    print("=" * 80)
    print("Available Assistants")
    print("=" * 80)
    assistants = make_request("POST", "/assistants/search", {})
    print_json(assistants)
    return assistants

def invoke_agent(assistant_id: str, input_data: Dict) -> Dict:
    """Invoke an agent and get streaming response"""
    print("\n" + "=" * 80)
    print(f"Invoking assistant: {assistant_id}")
    print("=" * 80)
    print(f"Input: {json.dumps(input_data, indent=2)}")
    print("\nResponse:")
    print("-" * 80)

    # Create a thread
    thread_response = make_request("POST", "/threads", {"metadata": {}})
    thread_id = thread_response["thread_id"]

    # Run the agent
    run_data = {
        "assistant_id": assistant_id,
        "input": input_data,
        "stream_mode": ["values"]
    }

    headers = {
        "Content-Type": "application/json",
        "Accept": "text/event-stream"
    }
    if API_KEY:
        headers["X-Api-Key"] = API_KEY

    url = f"{BASE_URL}/threads/{thread_id}/runs/stream"

    try:
        response = requests.post(url, headers=headers, json=run_data, stream=True, timeout=60)
        response.raise_for_status()

        result = None
        current_event_type = None

        for line in response.iter_lines():
            if line:
                line_str = line.decode('utf-8')

                # Parse SSE format
                if line_str.startswith('event: '):
                    current_event_type = line_str[7:].strip()
                elif line_str.startswith('data: '):
                    data = line_str[6:]
                    try:
                        event_data = json.loads(data)

                        # Handle different event types
                        if current_event_type == 'values':
                            result = event_data
                            print("\nOutput:")
                            print_json(result)
                        elif current_event_type == 'end':
                            print("\n[Run completed successfully]")
                    except json.JSONDecodeError:
                        pass
                elif line_str == '':
                    # Empty line resets the event type
                    current_event_type = None

        return result
    except requests.exceptions.RequestException as e:
        print(f"Error: {e}")
        if hasattr(e, 'response') and e.response is not None:
            print(f"Response: {e.response.text}")
        sys.exit(1)

def test_summarizer(assistants: list):
    """Test the summarizer agent"""
    summarizer = next((a for a in assistants if a['graph_id'] == 'summarizer'), None)
    assert summarizer is not None, "FAIL: Summarizer assistant not found"

    print("\n" + "=" * 80)
    print("Testing Summarizer Agent")
    print("=" * 80)

    test_text = """
    Artificial intelligence (AI) is intelligence demonstrated by machines, in contrast to the
    natural intelligence displayed by humans and animals. Leading AI textbooks define the field
    as the study of "intelligent agents": any device that perceives its environment and takes
    actions that maximize its chance of successfully achieving its goals.
    """

    result = invoke_agent(summarizer['assistant_id'], {
        "text": test_text
    })

    # Assertions
    assert result is not None, "FAIL: No result returned from summarizer"
    assert 'summary' in result, "FAIL: No summary field in result"
    assert len(result['summary']) > 0, "FAIL: Summary is empty"
    print("\nPASSED: Summarizer agent test")

    return result

def test_search(assistants: list):
    """Test the search agent"""
    search = next((a for a in assistants if a['graph_id'] == 'search'), None)
    assert search is not None, "FAIL: Search assistant not found"

    print("\n" + "=" * 80)
    print("Testing Search Agent")
    print("=" * 80)

    result = invoke_agent(search['assistant_id'], {
        "messages": [{"role": "user", "content": "What is 2+2?"}]
    })

    # Assertions
    assert result is not None, "FAIL: No result returned from search"
    assert 'messages' in result, "FAIL: No messages field in result"
    assert len(result['messages']) > 1, "FAIL: No response messages"
    # Check that the last message is from AI
    last_msg = result['messages'][-1]
    assert last_msg.get('type') == 'ai', "FAIL: Last message is not from AI"
    assert len(last_msg.get('content', '')) > 0, "FAIL: AI response is empty"
    print("\nPASSED: Search agent test")

    return result

def main():
    parser = argparse.ArgumentParser(description='Test LangGraph agents')
    parser.add_argument('--list', action='store_true', help='List available assistants')
    parser.add_argument('--test-summarizer', action='store_true', help='Test the summarizer agent')
    parser.add_argument('--test-search', action='store_true', help='Test the search agent')
    parser.add_argument('--test-all', action='store_true', help='Test all agents')
    parser.add_argument('--base-url', type=str, help='Base URL for the API (overrides env var)')

    args = parser.parse_args()

    # Override base URL if provided
    global BASE_URL
    if args.base_url:
        BASE_URL = args.base_url

    print(f"Using API endpoint: {BASE_URL}")
    print(f"API Key configured: {'Yes' if API_KEY else 'No (optional for local dev)'}")
    print()

    # Check server health
    try:
        health = make_request("GET", "/ok")
        assert health.get('ok') == True, "FAIL: Server health check failed"
        print("PASSED: Server is healthy\n")
    except Exception as e:
        print(f"FAIL: Server health check failed: {e}\n")
        sys.exit(1)

    # List assistants
    assistants = list_assistants()
    assert len(assistants) >= 2, f"FAIL: Expected at least 2 assistants, got {len(assistants)}"
    print(f"PASSED: Found {len(assistants)} assistants\n")

    if args.list:
        return

    # Run tests
    try:
        if args.test_all or (not args.test_summarizer and not args.test_search):
            test_summarizer(assistants)
            test_search(assistants)
        else:
            if args.test_summarizer:
                test_summarizer(assistants)
            if args.test_search:
                test_search(assistants)

        print("\n" + "=" * 80)
        print("ALL TESTS PASSED")
        print("=" * 80)
    except AssertionError as e:
        print(f"\n{e}")
        sys.exit(1)
    except Exception as e:
        print(f"\nFAIL: Unexpected error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
