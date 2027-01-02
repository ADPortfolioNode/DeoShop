"""Next-touch Jan 1 gaps (Deo): dynamic WiFi SBA PR #42 pattern,
recursive container MCP spider, scrolling timestamped thread.
Guard tests only — counts dynamic from the actual tree/lists.
"""
import json
import subprocess
from pathlib import Path

from backend import containers

REPO = Path(__file__).resolve().parent.parent


def read(rel):
    return (REPO / rel).read_text()


def node(script):
    r = subprocess.run(["node", "--input-type=module", "-e", script],
                       capture_output=True, text=True, cwd=REPO)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_private_lan_same_origin_ignores_baked_and_backend_host():
    uri = json.dumps((REPO / "frontend/src/api.js").as_uri())
    out = node(f"""
import {{ isPrivateLanHost, resolveApiUrl }} from {uri};
const baked = {{ bakedApiBase: "http://127.0.0.1:5009",
                 backendHost: "127.0.0.1:5009" }};
console.log(JSON.stringify({{
  lan192: resolveApiUrl("/api/health", {{ hostname: "192.168.1.169", ...baked }}),
  lan10: resolveApiUrl("/api/items", {{ hostname: "10.0.0.5", ...baked }}),
  lan172: resolveApiUrl("/api/items", {{ hostname: "172.31.0.5", ...baked }}),
  notLan172: isPrivateLanHost("172.32.0.5"),
  priv: ["192.168.1.1", "10.1.2.3", "172.16.0.1"].map(isPrivateLanHost),
  loopbackBakedOnPublic: resolveApiUrl("/api/health",
    {{ hostname: "shop.example.com", ...baked }}),
  noBaked: resolveApiUrl("/api/health", {{ hostname: "192.168.1.169" }}),
  remoteBakedOffLan: resolveApiUrl("/api/health",
    {{ hostname: "shop.example.com",
       bakedApiBase: "https://api.example.com/" }}),
}}));
""")
    assert out["lan192"] == "/api/health"
    assert out["lan10"] == out["lan172"] == "/api/items"
    assert out["notLan172"] is False
    assert out["priv"] == [True, True, True]
    assert out["loopbackBakedOnPublic"] == "/api/health"
    assert out["noBaked"] == "/api/health"
    assert out["remoteBakedOffLan"] == "https://api.example.com/api/health"
    app = read("frontend/src/App.jsx")
    assert app.count("fetch(apiUrl(path)") == 2  # api + adminApi
    assert "fetch(path" not in app


def test_nginx_prod_server_name_no_store_and_dockerignore():
    nginx = read("frontend/nginx.prod.conf")
    assert "server_name _;" in nginx
    assert "listen 3009;" in nginx
    assert "location = /index.html" in nginx
    assert 'add_header Cache-Control "no-store"' in nginx
    assert "proxy_pass http://backend:5009;" in nginx
    dockerfile = read("frontend/Dockerfile")
    assert "FROM nginx:alpine" in dockerfile
    assert "frontend/nginx.prod.conf" in dockerfile
    assert "/usr/share/nginx/html" in dockerfile
    ignore = read(".dockerignore")
    assert "frontend/.env*" in ignore and ".env" in ignore
    vite = read("frontend/vite.config.js")
    assert vite.count('"Cache-Control": "no-store"') == 2
    assert 'proxy: { "/api":' in vite


def test_thread_appends_timestamped_fixed_labels_never_relabelled():
    uri = json.dumps((REPO / "frontend/src/concierge.js").as_uri())
    out = node(f"""
import {{ appendThread }} from {uri};
let t = appendThread([], "You", "next", "2027-01-02T00:00:00.000Z");
const first = JSON.stringify(t[0]);
t = appendThread(t, "Concierge", "Step 2 open.", "2027-01-02T00:00:05.000Z");
t = appendThread(t, "CloneXYZ", "still concierge", "2027-01-02T00:00:09.000Z");
console.log(JSON.stringify({{ t, firstUnchanged: JSON.stringify(t[0]) === first }}));
""")
    assert [e["label"] for e in out["t"]] == ["You", "Concierge", "Concierge"]
    assert [e["text"] for e in out["t"]] == [
        "next", "Step 2 open.", "still concierge"]
    assert out["t"][0]["at"] < out["t"][1]["at"] < out["t"][2]["at"]
    assert out["firstUnchanged"] is True
    app = read("frontend/src/App.jsx")
    assert 'appendThread(cur, "You", text)' in app
    assert '"Concierge", lastMsg' in app
    assert "concierge-thread" in app and "dateTime={e.at}" in app
    css = read("frontend/src/app.css")
    assert ".concierge-thread" in css and "overflow-y: auto" in css


WESTERN = "https://www.westerncontainersales.com/api/mcp"


def _tool(name, **kw):
    return {"name": name, "description": name,
            "inputSchema": {"required": []},
            "annotations": {"readOnlyHint": True}, **kw}


def recursive_transport(endpoint, payload, timeout):
    if payload["method"] == "initialize":
        return {"result": {}}
    assert payload["method"] == "tools/list"
    if endpoint == WESTERN:
        tools = [_tool("get_sale_offers"),
                 _tool("nested_parent",
                       endpoint="https://nested.example/mcp"),
                 _tool("hand_page", url="https://example.com/page")]
    elif endpoint == "https://nested.example/mcp":
        tools = [_tool("cycle_tool", endpoint=WESTERN),
                 _tool("deep_parent",
                       endpoint="https://deep.example/mcp")]
    elif endpoint == "https://deep.example/mcp":
        tools = [_tool("deep_tool")]
    elif "containersforsale" in endpoint:
        tools = [_tool("find_containers")]
    else:  # pragma: no cover - nothing invented is ever fetched
        raise AssertionError(endpoint)
    return {"result": {"tools": tools}}


def _count(nodes):
    return sum(1 + _count(n.get("children") or []) for n in nodes)


def test_spider_recursive_children_can_be_parents_path_cycle_depth():
    out = containers.spider(transport=recursive_transport, max_depth=3)
    assert out["parent_count"] == len(out["parents"]) == len(
        containers.PARENTS)
    assert out["child_count"] == sum(
        p["child_count"] for p in out["parents"])
    assert out["node_count"] == _count(out["parents"])
    western = out["parents"][0]
    assert western["path"] == "western" and western["depth"] == 0
    assert western["open_by_hand"]
    by_name = {c["name"]: c for c in western["children"]}
    nested = by_name["nested_parent"]
    assert nested["path"] == "western/nested_parent"
    assert nested["status"] == "ok"  # child walked as a parent
    assert nested["child_count"] == len(nested["children"])
    kids = {c["name"]: c for c in nested["children"]}
    assert kids["cycle_tool"]["path"] == \
        "western/nested_parent/cycle_tool"
    assert kids["cycle_tool"]["status"].startswith("cycle")
    assert kids["cycle_tool"]["children"] == []
    deep = kids["deep_parent"]
    assert deep["status"] == "ok"
    assert deep["children"][0]["path"] == \
        "western/nested_parent/deep_parent/deep_tool"
    hand = by_name["hand_page"]
    assert hand["status"] == "open-by-hand"
    assert hand["open_by_hand"] == "https://example.com/page"
    assert hand["children"] == []  # declared link, never fetched
    assert "open-by-hand" in out["note"]
    assert "nothing invented" in out["note"]
    # Depth guard: at max_depth=2 the deep parent is not walked.
    shallow = containers.spider(transport=recursive_transport,
                                max_depth=2)
    nested2 = {c["name"]: c for c in shallow["parents"][0]["children"]}
    deep2 = {c["name"]: c for c in
             nested2["nested_parent"]["children"]}["deep_parent"]
    assert deep2["status"].startswith("depth limit")
    assert deep2["children"] == []
    assert deep2["open_by_hand"] == "https://deep.example/mcp"
    app = read("frontend/src/App.jsx")
    assert "SpiderNode" in app and "open by hand" in app
