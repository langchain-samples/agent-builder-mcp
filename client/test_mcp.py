#!/usr/bin/env python3
"""
Consolidated MCP endpoint testing script
Tests MCP JSON-RPC protocol endpoints and API discovery
"""
import requests
import json
import os
import sys
import argparse

# Configuration
BASE_URL = os.getenv("LANGSMITH_BASE_URL", "http://127.0.0.1:2024")
API_KEY = os.getenv("LANGSMITH_API_KEY", "")

def print_json(data):
    """Pretty print JSON"""
    print(json.dumps(data, indent=2))

def print_section(title):
    """Print section header"""
    print("\n" + "=" * 80)
    print(title)
    print("=" * 80)

def call_mcp_method(method: str, params: dict = None, request_id: int = 1):
    """
    Call MCP endpoint using JSON-RPC protocol

    Args:
        method: The MCP method to call (e.g., "initialize", "tools/list")
        params: Optional parameters for the method
        request_id: Request ID for JSON-RPC

    Returns:
        The response JSON or None on error
    """
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json"
    }
    if API_KEY:
        headers["X-Api-Key"] = API_KEY

    payload = {
        "jsonrpc": "2.0",
        "id": request_id,
        "method": method,
        "params": params or {}
    }

    print(f"\n{'-'*80}")
    print(f"Testing: {method}")
    print(f"{'-'*80}")

    try:
        response = requests.post(
            f"{BASE_URL}/mcp/",
            headers=headers,
            json=payload,
            timeout=30
        )

        if response.status_code == 200:
            result = response.json()
            print_json(result)
            return result
        else:
            print(f"Error ({response.status_code}): {response.text[:100]}")
            return None

    except Exception as e:
        print(f"\nException occurred: {e}")
        return None

def test_openapi_spec():
    """Fetch and display OpenAPI specification"""
    print_section("1. Fetching OpenAPI Specification")

    endpoints_to_try = ["/openapi.json", "/docs/openapi.json", "/api/openapi.json"]

    for endpoint in endpoints_to_try:
        try:
            headers = {}
            if API_KEY:
                headers["X-Api-Key"] = API_KEY

            response = requests.get(f"{BASE_URL}{endpoint}", headers=headers, timeout=10)
            if response.status_code == 200:
                print(f"\n✓ Found OpenAPI spec at: {endpoint}")
                spec = response.json()
                print("\nAvailable API endpoints:")
                for path in sorted(spec.get('paths', {}).keys())[:20]:  # Show first 20
                    print(f"  - {path}")
                if len(spec.get('paths', {})) > 20:
                    print(f"  ... and {len(spec.get('paths', {})) - 20} more")
                return spec
        except Exception:
            pass

    print("\n✗ Could not find OpenAPI spec")
    return None

def test_mcp_json_rpc():
    """Test MCP JSON-RPC protocol endpoints"""
    print_section("2. Testing MCP JSON-RPC Protocol")

    # Test initialize
    print("\n### Initialize")
    result = call_mcp_method(
        "initialize",
        {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {
                "name": "test-client",
                "version": "1.0.0"
            }
        }
    )
    assert result is not None, "FAIL: Initialize returned None"
    assert "result" in result, "FAIL: No result in initialize response"
    assert result["result"]["serverInfo"]["name"] == "LangGraph", "FAIL: Unexpected server name"
    print("PASSED: Initialize test")

    # Test tools/list
    print("\n### List Tools")
    result = call_mcp_method("tools/list")
    assert result is not None, "FAIL: tools/list returned None"
    assert "result" in result, "FAIL: No result in tools/list response"
    assert "tools" in result["result"], "FAIL: No tools in result"

    tools = result["result"]["tools"]
    assert len(tools) >= 2, f"FAIL: Expected at least 2 tools, got {len(tools)}"

    print(f"\n{'='*80}")
    print(f"Found {len(tools)} tool(s):")
    print(f"{'='*80}")

    tool_names = [tool['name'] for tool in tools]
    assert 'search' in tool_names, "FAIL: 'search' tool not found"
    assert 'summarizer' in tool_names, "FAIL: 'summarizer' tool not found"

    for tool in tools:
        print(f"\n  • Tool: {tool['name']}")
        print(f"    Description: {tool.get('description', 'No description')}")
        if 'inputSchema' in tool:
            print(f"    Has input schema: Yes")

    print("\nPASSED: Tools list test")

    # Test resources/list
    print("\n### List Resources")
    call_mcp_method("resources/list")

    # Test prompts/list
    print("\n### List Prompts")
    call_mcp_method("prompts/list")

    # Test tools/call - Actually invoke the agents as MCP tools
    print("\n### Call Tools (Test Agents)")

    # Call summarizer tool
    print("\n--- Testing Summarizer Tool ---")
    result = call_mcp_method(
        "tools/call",
        {
            "name": "summarizer",
            "arguments": {
                "text": "Artificial intelligence (AI) is intelligence demonstrated by machines. It is defined as the study of intelligent agents."
            }
        }
    )
    assert result is not None, "FAIL: Summarizer tool call returned None"
    assert "result" in result, "FAIL: No result in summarizer response"
    assert "content" in result["result"], "FAIL: No content in summarizer result"
    assert len(result["result"]["content"]) > 0, "FAIL: Empty content in summarizer result"
    assert "summary" in str(result["result"]["content"]), "FAIL: No summary in summarizer output"
    print("PASSED: Summarizer tool call test")

    # Call search tool
    print("\n--- Testing Search Tool ---")
    result = call_mcp_method(
        "tools/call",
        {
            "name": "search",
            "arguments": {
                "messages": [
                    {"role": "user", "content": "What is 2+2?"}
                ]
            }
        }
    )
    assert result is not None, "FAIL: Search tool call returned None"
    assert "result" in result, "FAIL: No result in search response"
    assert "content" in result["result"], "FAIL: No content in search result"
    assert len(result["result"]["content"]) > 0, "FAIL: Empty content in search result"
    # Check that the response contains a message
    content_str = str(result["result"]["content"])
    assert "messages" in content_str, "FAIL: No messages in search output"
    print("PASSED: Search tool call test")

def test_mcp_endpoint_patterns():
    """Test various MCP endpoint patterns"""
    print_section("3. Testing MCP Endpoint Patterns")

    headers = {}
    if API_KEY:
        headers["X-Api-Key"] = API_KEY
    headers["Content-Type"] = "application/json"

    # Common MCP endpoint patterns to test
    mcp_endpoints = [
        ("/mcp/", "GET", None),
        ("/mcp/list_tools", "GET", None),
        ("/mcp/tools", "GET", None),
        ("/mcp/list_resources", "GET", None),
        ("/mcp/resources", "GET", None),
    ]

    for endpoint, method, data in mcp_endpoints:
        print(f"\n{'-'*80}")
        print(f"Testing {method} {endpoint}")
        print(f"{'-'*80}")
        try:
            if method == "GET":
                response = requests.get(f"{BASE_URL}{endpoint}", headers=headers, timeout=10)
            else:
                response = requests.post(f"{BASE_URL}{endpoint}", headers=headers, json=data, timeout=10)

            print(f"Status Code: {response.status_code}")

            if response.status_code == 200:
                print("✓ Endpoint exists")
                try:
                    print("Response:")
                    print_json(response.json())
                except:
                    print(response.text[:200])
            elif response.status_code == 404:
                print("✗ Not found")
            elif response.status_code == 405:
                print("✗ Method not allowed")
            else:
                print(f"Response: {response.text[:200]}")

        except Exception as e:
            print(f"✗ Error: {e}")

def test_assistants_api():
    """Test assistants API endpoints"""
    print_section("4. Testing Assistants API")

    headers = {"Content-Type": "application/json"}
    if API_KEY:
        headers["X-Api-Key"] = API_KEY

    try:
        # List assistants
        print("\nListing assistants...")
        response = requests.post(
            f"{BASE_URL}/assistants/search",
            headers=headers,
            json={},
            timeout=10
        )

        if response.status_code == 200:
            assistants = response.json()
            print(f"\n✓ Found {len(assistants)} assistant(s):")
            for assistant in assistants:
                print(f"\n  • {assistant['name']} (graph_id: {assistant['graph_id']})")
                print(f"    assistant_id: {assistant['assistant_id']}")
        else:
            print(f"✗ Error: {response.status_code} - {response.text}")

    except Exception as e:
        print(f"✗ Error: {e}")

def main():
    parser = argparse.ArgumentParser(description='Test MCP endpoints')
    parser.add_argument('--openapi', action='store_true', help='Test OpenAPI spec only')
    parser.add_argument('--json-rpc', action='store_true', help='Test JSON-RPC methods only')
    parser.add_argument('--endpoints', action='store_true', help='Test endpoint patterns only')
    parser.add_argument('--assistants', action='store_true', help='Test assistants API only')
    parser.add_argument('--base-url', type=str, help='Base URL for the API (overrides env var)')
    parser.add_argument('--all', action='store_true', help='Run all tests (default)')

    args = parser.parse_args()

    # Override base URL if provided
    global BASE_URL
    if args.base_url:
        BASE_URL = args.base_url

    print("=" * 80)
    print("MCP Endpoint Testing")
    print("=" * 80)
    print(f"\nAPI Endpoint: {BASE_URL}")
    print(f"API Key configured: {'Yes' if API_KEY else 'No (optional for local dev)'}")

    # Check server health
    try:
        response = requests.get(f"{BASE_URL}/ok", timeout=5)
        assert response.json().get('ok') == True, "FAIL: Server health check failed"
        print("PASSED: Server is healthy\n")
    except Exception as e:
        print(f"FAIL: Server health check failed: {e}\n")
        sys.exit(1)

    # Run tests based on arguments
    run_all = args.all or not (args.openapi or args.json_rpc or args.endpoints or args.assistants)

    try:
        if run_all or args.openapi:
            test_openapi_spec()

        if run_all or args.json_rpc:
            test_mcp_json_rpc()

        if run_all or args.endpoints:
            test_mcp_endpoint_patterns()

        if run_all or args.assistants:
            test_assistants_api()

        print("\n" + "=" * 80)
        print("ALL TESTS PASSED")
        print("=" * 80)
    except AssertionError as e:
        print(f"\n{e}")
        sys.exit(1)
    except Exception as e:
        print(f"\nFAIL: Unexpected error: {e}")
        sys.exit(1)
    print("\nFor production deployment, set environment variables:")
    print("  export LANGGRAPH_BASE_URL='https://your-deployment-url'")
    print("  export LANGSMITH_API_KEY='your-api-key'")
    print("\nUsage examples:")
    print("  python test_mcp.py --all              # Run all tests")
    print("  python test_mcp.py --json-rpc         # Test JSON-RPC methods only")
    print("  python test_mcp.py --openapi          # Fetch OpenAPI spec only")

if __name__ == "__main__":
    main()
