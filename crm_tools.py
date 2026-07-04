"""OptimoCRM (HighLevel API v2) tool definitions and JSON-RPC dispatch, shared by the stdio and HTTP MCP transports."""
import json
import os
import urllib.request
import urllib.error
import urllib.parse

API_BASE = "https://services.leadconnectorhq.com"
API_VERSION = "2021-07-28"


def load_dotenv():
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.exists(env_path):
        return
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip())


load_dotenv()

TOKEN = os.environ.get("OPTIMOCRM_API_KEY")
LOCATION_ID = os.environ.get("OPTIMOCRM_LOCATION_ID")


def api_request(method, path, query=None, body=None):
    if not TOKEN:
        raise RuntimeError("OPTIMOCRM_API_KEY is not set")
    url = API_BASE + path
    if query:
        clean = {k: v for k, v in query.items() if v is not None}
        if clean:
            url += "?" + urllib.parse.urlencode(clean)
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {TOKEN}")
    req.add_header("Version", API_VERSION)
    req.add_header("Accept", "application/json")
    req.add_header("User-Agent", "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) optimocrm-mcp/0.1.0")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        try:
            payload = json.loads(e.read().decode())
        except Exception:
            payload = {"error": str(e)}
        return e.code, payload


def require_location(args):
    loc = args.get("location_id") or LOCATION_ID
    if not loc:
        raise RuntimeError("location_id not provided and OPTIMOCRM_LOCATION_ID not set")
    return loc


# ---- tool implementations ----

def tool_search_contacts(args):
    body = {"locationId": require_location(args), "pageLimit": args.get("page_limit", 20)}
    if args.get("query"):
        body["query"] = args["query"]
    if args.get("filters"):
        body["filters"] = args["filters"]
    return api_request("POST", "/contacts/search", body=body)


def tool_get_contact(args):
    return api_request("GET", f"/contacts/{args['contact_id']}")


def tool_create_contact(args):
    body = {"locationId": require_location(args)}
    for key in ("firstName", "lastName", "email", "phone"):
        if args.get(key):
            body[key] = args[key]
    if args.get("tags"):
        body["tags"] = args["tags"]
    return api_request("POST", "/contacts/", body=body)


def tool_update_contact(args):
    body = {}
    for key in ("firstName", "lastName", "email", "phone"):
        if args.get(key):
            body[key] = args[key]
    if args.get("tags"):
        body["tags"] = args["tags"]
    return api_request("PUT", f"/contacts/{args['contact_id']}", body=body)


def tool_list_pipelines(args):
    return api_request("GET", "/opportunities/pipelines", query={"locationId": require_location(args)})


def tool_search_opportunities(args):
    query = {
        "location_id": require_location(args),
        "q": args.get("query"),
        "pipeline_id": args.get("pipeline_id"),
        "pipeline_stage_id": args.get("pipeline_stage_id"),
        "contact_id": args.get("contact_id"),
        "status": args.get("status"),
    }
    return api_request("GET", "/opportunities/search", query=query)


def tool_get_opportunity(args):
    return api_request("GET", f"/opportunities/{args['opportunity_id']}")


def tool_create_opportunity(args):
    body = {
        "locationId": require_location(args),
        "pipelineId": args["pipeline_id"],
        "name": args["name"],
        "status": args.get("status", "open"),
        "contactId": args["contact_id"],
    }
    if args.get("pipeline_stage_id"):
        body["pipelineStageId"] = args["pipeline_stage_id"]
    if args.get("monetary_value") is not None:
        body["monetaryValue"] = args["monetary_value"]
    if args.get("assigned_to"):
        body["assignedTo"] = args["assigned_to"]
    return api_request("POST", "/opportunities/", body=body)


def tool_update_opportunity(args):
    body = {}
    for src, dst in (
        ("name", "name"), ("status", "status"), ("pipeline_id", "pipelineId"),
        ("pipeline_stage_id", "pipelineStageId"), ("monetary_value", "monetaryValue"),
        ("assigned_to", "assignedTo"),
    ):
        if args.get(src) is not None:
            body[dst] = args[src]
    return api_request("PUT", f"/opportunities/{args['opportunity_id']}", body=body)


def tool_highlevel_request(args):
    return api_request(
        args["method"].upper(),
        args["path"],
        query=args.get("query"),
        body=args.get("body"),
    )


TOOLS = {
    "search_contacts": {
        "description": "Search OptimoCRM contacts by free-text query or advanced filters.",
        "schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Free-text search (name, email, phone)"},
                "filters": {"type": "array", "description": "Advanced filter objects per HighLevel search-contacts-advanced API"},
                "page_limit": {"type": "integer", "description": "Max results, default 20"},
                "location_id": {"type": "string", "description": "Override default location id"},
            },
        },
        "fn": tool_search_contacts,
    },
    "get_contact": {
        "description": "Get a single OptimoCRM contact by id.",
        "schema": {"type": "object", "properties": {"contact_id": {"type": "string"}}, "required": ["contact_id"]},
        "fn": tool_get_contact,
    },
    "create_contact": {
        "description": "Create a new OptimoCRM contact.",
        "schema": {
            "type": "object",
            "properties": {
                "firstName": {"type": "string"},
                "lastName": {"type": "string"},
                "email": {"type": "string"},
                "phone": {"type": "string"},
                "tags": {"type": "array", "items": {"type": "string"}},
                "location_id": {"type": "string"},
            },
        },
        "fn": tool_create_contact,
    },
    "update_contact": {
        "description": "Update an existing OptimoCRM contact.",
        "schema": {
            "type": "object",
            "properties": {
                "contact_id": {"type": "string"},
                "firstName": {"type": "string"},
                "lastName": {"type": "string"},
                "email": {"type": "string"},
                "phone": {"type": "string"},
                "tags": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["contact_id"],
        },
        "fn": tool_update_contact,
    },
    "list_pipelines": {
        "description": "List sales pipelines and their stages.",
        "schema": {"type": "object", "properties": {"location_id": {"type": "string"}}},
        "fn": tool_list_pipelines,
    },
    "search_opportunities": {
        "description": "Search opportunities (leads/deals) by pipeline, stage, contact, status, or text.",
        "schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "pipeline_id": {"type": "string"},
                "pipeline_stage_id": {"type": "string"},
                "contact_id": {"type": "string"},
                "status": {"type": "string", "enum": ["open", "won", "lost", "abandoned", "all"]},
                "location_id": {"type": "string"},
            },
        },
        "fn": tool_search_opportunities,
    },
    "get_opportunity": {
        "description": "Get a single opportunity by id.",
        "schema": {"type": "object", "properties": {"opportunity_id": {"type": "string"}}, "required": ["opportunity_id"]},
        "fn": tool_get_opportunity,
    },
    "create_opportunity": {
        "description": "Create a new opportunity (lead/deal) tied to a contact and pipeline.",
        "schema": {
            "type": "object",
            "properties": {
                "pipeline_id": {"type": "string"},
                "pipeline_stage_id": {"type": "string"},
                "name": {"type": "string"},
                "status": {"type": "string", "enum": ["open", "won", "lost", "abandoned"]},
                "contact_id": {"type": "string"},
                "monetary_value": {"type": "number"},
                "assigned_to": {"type": "string"},
                "location_id": {"type": "string"},
            },
            "required": ["pipeline_id", "name", "contact_id"],
        },
        "fn": tool_create_opportunity,
    },
    "update_opportunity": {
        "description": "Update fields on an existing opportunity (status, stage, value, assignee...).",
        "schema": {
            "type": "object",
            "properties": {
                "opportunity_id": {"type": "string"},
                "name": {"type": "string"},
                "status": {"type": "string", "enum": ["open", "won", "lost", "abandoned"]},
                "pipeline_id": {"type": "string"},
                "pipeline_stage_id": {"type": "string"},
                "monetary_value": {"type": "number"},
                "assigned_to": {"type": "string"},
            },
            "required": ["opportunity_id"],
        },
        "fn": tool_update_opportunity,
    },
    "highlevel_request": {
        "description": "Escape hatch: call any HighLevel API v2 endpoint directly (https://marketplace.gohighlevel.com/docs/) when no dedicated tool covers it. Auth/version headers are added automatically.",
        "schema": {
            "type": "object",
            "properties": {
                "method": {"type": "string", "enum": ["GET", "POST", "PUT", "DELETE", "PATCH"]},
                "path": {"type": "string", "description": "Path starting with /, e.g. /calendars/"},
                "query": {"type": "object"},
                "body": {"type": "object"},
            },
            "required": ["method", "path"],
        },
        "fn": tool_highlevel_request,
    },
}

SERVER_INFO = {"name": "optimocrm-mcp", "version": "0.1.0"}


def dispatch(msg):
    """Handle one JSON-RPC message, return a response dict or None (for notifications)."""
    msg_id = msg.get("id")
    method = msg.get("method")

    if method == "initialize":
        return {
            "jsonrpc": "2.0", "id": msg_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        }
    if method in ("notifications/initialized", "notifications/cancelled"):
        return None
    if method == "tools/list":
        tools = [
            {"name": name, "description": t["description"], "inputSchema": t["schema"]}
            for name, t in TOOLS.items()
        ]
        return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": tools}}
    if method == "tools/call":
        params = msg.get("params", {})
        name = params.get("name")
        args = params.get("arguments", {}) or {}
        tool = TOOLS.get(name)
        if not tool:
            return {"jsonrpc": "2.0", "id": msg_id, "result": {
                "content": [{"type": "text", "text": f"Unknown tool: {name}"}], "isError": True}}
        try:
            status, payload = tool["fn"](args)
            text = json.dumps(payload, indent=2)
            return {"jsonrpc": "2.0", "id": msg_id, "result": {
                "content": [{"type": "text", "text": f"HTTP {status}\n{text}"}],
                "isError": status >= 400,
            }}
        except Exception as e:
            return {"jsonrpc": "2.0", "id": msg_id, "result": {
                "content": [{"type": "text", "text": f"Error: {e}"}], "isError": True}}
    if msg_id is not None:
        return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}
    return None
