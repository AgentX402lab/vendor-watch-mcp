from __future__ import annotations

import os
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP
from x402.client import x402ClientSync
from x402.http import x402HTTPClientSync
from x402.mechanisms.svm.exact import register_exact_svm_client
from x402.mechanisms.svm.signers import KeypairSigner

DEFAULT_BASE_URL = "https://vendor-watch-production.up.railway.app"
DEFAULT_SOLANA_RPC_URL = "https://api.mainnet-beta.solana.com"

# Kept explicit for clarity/documentation of the tool contract.
VW_HEALTHZ_INPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "base_url": {"type": "string"},
    },
    "required": ["base_url"],
}

VW_LIST_MONITORS_INPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "base_url": {"type": "string"},
        "owner_id": {"type": "string"},
        "limit": {"type": "integer"},
    },
    "required": ["base_url"],
}

VW_CREATE_MONITOR_INPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "base_url": {"type": "string"},
        "url": {"type": "string"},
        "name": {"type": "string"},
        "interval_minutes": {"type": "integer"},
        "profile_mode": {"type": "string"},
        "destinations": {"type": "array"},
        "x_payment": {"type": "string"},
        "x_x402_receipt": {"type": "string"},
    },
    "required": ["url", "name", "interval_minutes"],
}

VW_GET_REPORTS_INPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "base_url": {"type": "string"},
        "monitor_id": {"type": "string"},
        "limit": {"type": "integer"},
        "x_payment": {"type": "string"},
        "x_x402_receipt": {"type": "string"},
    },
    "required": ["monitor_id"],
}

mcp = FastMCP("vendor-watch-mcp")


def resolve_base_url(base_url: str | None) -> str:
    configured = os.getenv("VW_BASE_URL", "").strip()
    resolved = (base_url or configured or DEFAULT_BASE_URL).strip()
    return resolved or DEFAULT_BASE_URL


def build_x402_http_client_from_env() -> x402HTTPClientSync:
    private_key = os.getenv("VW_WALLET_PRIVATE_KEY", "").strip()
    if not private_key:
        raise ValueError("VW_WALLET_PRIVATE_KEY is required for x402 auto-payment")

    rpc_url = os.getenv("VW_SOLANA_RPC_URL", "").strip() or DEFAULT_SOLANA_RPC_URL
    signer = KeypairSigner.from_base58(private_key)

    client = x402ClientSync()
    register_exact_svm_client(client, signer=signer, rpc_url=rpc_url)
    return x402HTTPClientSync(client)


@mcp.tool(name="vw_healthz")
async def vw_healthz(base_url: str | None = None) -> dict[str, Any]:
    resolved_base_url = resolve_base_url(base_url)
    url = f"{resolved_base_url.rstrip('/')}/healthz"

    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.get(url)

    try:
        body: Any = response.json()
    except ValueError:
        body = response.text

    return {
        "status_code": response.status_code,
        "body": body,
    }


@mcp.tool(name="vw_list_monitors")
async def vw_list_monitors(
    base_url: str | None = None,
    owner_id: str | None = None,
    limit: int | None = None,
) -> dict[str, Any]:
    resolved_base_url = resolve_base_url(base_url)
    url = f"{resolved_base_url.rstrip('/')}/monitors"

    params: dict[str, Any] = {}
    if owner_id:
        params["owner_id"] = owner_id
    if limit is not None:
        params["limit"] = limit

    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.get(url, params=params or None)

    try:
        body: Any = response.json()
    except ValueError:
        body = response.text

    return {
        "status_code": response.status_code,
        "body": body,
    }


@mcp.tool(name="vw_create_monitor")
async def vw_create_monitor(
    url: str,
    name: str,
    interval_minutes: int,
    base_url: str | None = None,
    profile_mode: str | None = None,
    destinations: list[dict[str, Any]] | None = None,
    x_payment: str | None = None,
    x_x402_receipt: str | None = None,
) -> dict[str, Any]:
    resolved_base_url = resolve_base_url(base_url)
    endpoint = f"{resolved_base_url.rstrip('/')}/monitors"

    payload: dict[str, Any] = {
        "url": url,
        "name": name,
        "interval_minutes": interval_minutes,
    }
    if profile_mode:
        payload["profile_mode"] = profile_mode
    if destinations is not None:
        payload["destinations"] = destinations

    headers: dict[str, str] = {}
    if x_payment:
        headers["X-Payment"] = x_payment
    if x_x402_receipt:
        headers["X-X402-Receipt"] = x_x402_receipt

    response: httpx.Response
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(endpoint, json=payload, headers=headers or None)
        if response.status_code == 402 and not x_payment and not x_x402_receipt:
            try:
                x402_http_client = build_x402_http_client_from_env()
                payment_headers, _ = x402_http_client.handle_402_response(
                    dict(response.headers),
                    response.content,
                )
                retry_headers = {**headers, **payment_headers}
                response = await client.post(endpoint, json=payload, headers=retry_headers)
            except Exception as exc:
                return {
                    "status_code": 500,
                    "body": {
                        "error": "x402_autopay_failed",
                        "message": str(exc),
                    },
                }

    try:
        body: Any = response.json()
    except ValueError:
        body = response.text

    return {
        "status_code": response.status_code,
        "body": body,
    }


@mcp.tool(name="vw_get_reports")
async def vw_get_reports(
    monitor_id: str,
    base_url: str | None = None,
    limit: int | None = None,
    x_payment: str | None = None,
    x_x402_receipt: str | None = None,
) -> dict[str, Any]:
    resolved_base_url = resolve_base_url(base_url)
    endpoint = f"{resolved_base_url.rstrip('/')}/reports/monitors/{monitor_id}/reports"

    params: dict[str, Any] = {}
    if limit is not None:
        params["limit"] = limit

    headers: dict[str, str] = {}
    if x_payment:
        headers["X-Payment"] = x_payment
    if x_x402_receipt:
        headers["X-X402-Receipt"] = x_x402_receipt

    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(endpoint, params=params or None, headers=headers or None)

    try:
        body: Any = response.json()
    except ValueError:
        body = response.text

    return {
        "status_code": response.status_code,
        "body": body,
    }


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()

