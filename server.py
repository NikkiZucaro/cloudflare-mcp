import os
import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Cloudflare")

CF_API = "https://api.cloudflare.com/client/v4"
CF_TOKEN = os.getenv("CLOUDFLARE_API_TOKEN")


def headers() -> dict:
    return {
        "Authorization": f"Bearer {CF_TOKEN}",
        "Content-Type": "application/json",
    }


async def get(path: str, params: dict = None) -> dict:
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(f"{CF_API}{path}", headers=headers(), params=params or {})
        resp.raise_for_status()
    data = resp.json()
    if not data.get("success"):
        errors = "; ".join(e.get("message", "") for e in data.get("errors", []))
        raise RuntimeError(errors or "Cloudflare API error")
    return data


async def post(path: str, body: dict) -> dict:
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(f"{CF_API}{path}", headers=headers(), json=body)
        resp.raise_for_status()
    data = resp.json()
    if not data.get("success"):
        errors = "; ".join(e.get("message", "") for e in data.get("errors", []))
        raise RuntimeError(errors or "Cloudflare API error")
    return data


async def put(path: str, body: dict) -> dict:
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.put(f"{CF_API}{path}", headers=headers(), json=body)
        resp.raise_for_status()
    data = resp.json()
    if not data.get("success"):
        errors = "; ".join(e.get("message", "") for e in data.get("errors", []))
        raise RuntimeError(errors or "Cloudflare API error")
    return data


async def delete(path: str) -> dict:
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.delete(f"{CF_API}{path}", headers=headers())
        resp.raise_for_status()
    data = resp.json()
    if not data.get("success"):
        errors = "; ".join(e.get("message", "") for e in data.get("errors", []))
        raise RuntimeError(errors or "Cloudflare API error")
    return data


async def patch(path: str, body: dict) -> dict:
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.patch(f"{CF_API}{path}", headers=headers(), json=body)
        resp.raise_for_status()
    data = resp.json()
    if not data.get("success"):
        errors = "; ".join(e.get("message", "") for e in data.get("errors", []))
        raise RuntimeError(errors or "Cloudflare API error")
    return data


# ── Zones ──────────────────────────────────────────────────────────────────────

@mcp.tool()
async def list_zones() -> str:
    """List all Cloudflare zones (domains) on the account."""
    data = await get("/zones", {"per_page": 50})
    zones = data.get("result", [])
    if not zones:
        return "No zones found."
    return "\n".join(
        f"{z['name']} | id: {z['id']} | status: {z['status']} | plan: {z.get('plan', {}).get('name', 'N/A')}"
        for z in zones
    )


@mcp.tool()
async def get_zone(zone_id: str) -> str:
    """Get details about a specific Cloudflare zone."""
    data = await get(f"/zones/{zone_id}")
    z = data["result"]
    return (
        f"Name: {z['name']}\n"
        f"ID: {z['id']}\n"
        f"Status: {z['status']}\n"
        f"Plan: {z.get('plan', {}).get('name', 'N/A')}\n"
        f"Name servers: {', '.join(z.get('name_servers', []))}\n"
        f"Development mode: {z.get('development_mode', 0)}"
    )


# ── DNS Records ────────────────────────────────────────────────────────────────

@mcp.tool()
async def list_dns_records(zone_id: str) -> str:
    """List all DNS records for a zone."""
    data = await get(f"/zones/{zone_id}/dns_records", {"per_page": 100})
    records = data.get("result", [])
    if not records:
        return "No DNS records found."
    return "\n".join(
        f"{r['type']}\t{r['name']}\t{r['content']}\tTTL:{r.get('ttl','auto')}\tProxied:{r.get('proxied', False)}\tid:{r['id']}"
        for r in records
    )


@mcp.tool()
async def create_dns_record(
    zone_id: str,
    record_type: str,
    name: str,
    content: str,
    ttl: int = 1,
    proxied: bool = False,
) -> str:
    """
    Create a DNS record. record_type: A, AAAA, CNAME, MX, TXT, etc.
    TTL of 1 means automatic.
    """
    data = await post(f"/zones/{zone_id}/dns_records", {
        "type": record_type.upper(),
        "name": name,
        "content": content,
        "ttl": ttl,
        "proxied": proxied,
    })
    r = data["result"]
    return f"Created {r['type']} record '{r['name']}' → {r['content']} (id: {r['id']})"


@mcp.tool()
async def update_dns_record(
    zone_id: str,
    record_id: str,
    record_type: str,
    name: str,
    content: str,
    ttl: int = 1,
    proxied: bool = False,
) -> str:
    """Update an existing DNS record."""
    data = await put(f"/zones/{zone_id}/dns_records/{record_id}", {
        "type": record_type.upper(),
        "name": name,
        "content": content,
        "ttl": ttl,
        "proxied": proxied,
    })
    r = data["result"]
    return f"Updated {r['type']} record '{r['name']}' → {r['content']}"


@mcp.tool()
async def delete_dns_record(zone_id: str, record_id: str) -> str:
    """Delete a DNS record."""
    await delete(f"/zones/{zone_id}/dns_records/{record_id}")
    return f"DNS record {record_id} deleted."


# ── Cache ──────────────────────────────────────────────────────────────────────

@mcp.tool()
async def purge_all_cache(zone_id: str) -> str:
    """Purge all cached files for a zone."""
    await post(f"/zones/{zone_id}/purge_cache", {"purge_everything": True})
    return "Cache purged successfully."


@mcp.tool()
async def purge_cache_by_urls(zone_id: str, urls: list[str]) -> str:
    """Purge cache for specific URLs."""
    await post(f"/zones/{zone_id}/purge_cache", {"files": urls})
    return f"Purged cache for {len(urls)} URL(s)."


# ── Zone Settings ──────────────────────────────────────────────────────────────

@mcp.tool()
async def toggle_development_mode(zone_id: str, enabled: bool) -> str:
    """Enable or disable development mode for a zone (bypasses cache for 3 hours)."""
    value = "on" if enabled else "off"
    await patch(f"/zones/{zone_id}/settings/development_mode", {"value": value})
    return f"Development mode {'enabled' if enabled else 'disabled'}."


@mcp.tool()
async def set_ssl_mode(zone_id: str, mode: str) -> str:
    """
    Set SSL mode for a zone.
    Modes: off, flexible, full, strict
    """
    await patch(f"/zones/{zone_id}/settings/ssl", {"value": mode})
    return f"SSL mode set to '{mode}'."


@mcp.tool()
async def get_zone_settings(zone_id: str) -> str:
    """Get key security and performance settings for a zone."""
    data = await get(f"/zones/{zone_id}/settings")
    settings = {s["id"]: s["value"] for s in data.get("result", [])}
    keys = ["ssl", "security_level", "cache_level", "minify", "http2", "development_mode", "always_use_https"]
    lines = []
    for k in keys:
        if k in settings:
            lines.append(f"{k}: {settings[k]}")
    return "\n".join(lines) if lines else "No settings found."


# ── Firewall ───────────────────────────────────────────────────────────────────

@mcp.tool()
async def list_firewall_rules(zone_id: str) -> str:
    """List firewall rules for a zone."""
    data = await get(f"/zones/{zone_id}/firewall/rules")
    rules = data.get("result", [])
    if not rules:
        return "No firewall rules found."
    return "\n".join(
        f"{r.get('action','?')}\t{r.get('filter', {}).get('expression','')}\t(id: {r['id']})"
        for r in rules
    )


# ── Analytics ─────────────────────────────────────────────────────────────────

@mcp.tool()
async def get_zone_analytics(zone_id: str, since: str = "-10080") -> str:
    """
    Get traffic analytics for a zone.
    'since' is minutes in the past (default -10080 = last 7 days).
    """
    data = await get(f"/zones/{zone_id}/analytics/dashboard", {
        "since": since,
        "until": "0",
        "continuous": "true",
    })
    totals = data.get("result", {}).get("totals", {})
    req = totals.get("requests", {})
    bw = totals.get("bandwidth", {})
    threats = totals.get("threats", {})
    return (
        f"Requests: {req.get('all', 0):,} total | {req.get('cached', 0):,} cached\n"
        f"Bandwidth: {bw.get('all', 0) // 1_000_000:,} MB total | {bw.get('cached', 0) // 1_000_000:,} MB cached\n"
        f"Threats: {threats.get('all', 0):,}"
    )


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(mcp.streamable_http_app(), host="0.0.0.0", port=port)
