#!/usr/bin/env python3
"""HTTP (Streamable HTTP) MCP transport for remote clients (e.g. Claude/Cowork custom connectors).

The endpoint path embeds a secret token (MCP_PATH_TOKEN) since Claude's custom
connector UI only takes a URL, not a bearer token or custom header.
"""
import os
import uuid

from flask import Flask, request, jsonify, abort

from crm_tools import dispatch

app = Flask(__name__)

PATH_TOKEN = os.environ.get("MCP_PATH_TOKEN")


@app.get("/")
def health():
    return "ok"


@app.post(f"/mcp/<token>")
def mcp_endpoint(token):
    if not PATH_TOKEN or token != PATH_TOKEN:
        abort(404)

    body = request.get_json(force=True, silent=True)
    if body is None:
        return jsonify({"jsonrpc": "2.0", "error": {"code": -32700, "message": "Parse error"}}), 400

    messages = body if isinstance(body, list) else [body]
    responses = [r for r in (dispatch(m) for m in messages) if r is not None]

    resp = jsonify(responses if isinstance(body, list) else (responses[0] if responses else {}))
    if any(m.get("method") == "initialize" for m in messages):
        resp.headers["Mcp-Session-Id"] = str(uuid.uuid4())
    if not responses:
        return "", 202
    return resp


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))
