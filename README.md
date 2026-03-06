# Vendor Watch MCP Server

## What this is

This is a minimal MCP server for Vendor Watch. It provides MCP tools that let an MCP host call Vendor Watch API endpoints over stdio transport.

## x402 Payment Setup

This MCP server can pay x402-gated endpoints using a Solana wallet.

Configure:

- `VW_WALLET_PRIVATE_KEY` (base58 secret key)
- `VW_SOLANA_RPC_URL` (optional; defaults to a public RPC if omitted)
- `VW_BASE_URL` (optional; defaults to your Railway URL)


## Requirements

- Python virtual environment (`.venv`) recommended
- Install dependency:

```bash
pip install "mcp>=1.0.0"
```

## Run (stdio)

```bash
python -m mcp_vendor_watch.server
```


## Paid tools (x402): caller-provided proof

If a tool returns `402`, look in `body.upstream` for payment requirements.

The caller must generate x402 proof and rerun the tool including:

- `x402.payment_signature`
- `x402.payment_payload`
- `x402.payment_address`

The MCP wrapper forwards these values as `PAYMENT-*` headers.

## Tools

Current tools:

- `vw_healthz`
- `vw_list_monitors`
- `vw_create_monitor`
- `vw_get_reports`

### `vw_healthz`

Input example:

```json
{
  "base_url": "https://vendor-watch-production.up.railway.app"
}
```

Output example:

```json
{
  "status_code": 200,
  "body": {
    "ok": true
  }
}
```

### `vw_list_monitors`

Input example:

```json
{
  "base_url": "https://vendor-watch-production.up.railway.app",
  "owner_id": "00000000-0000-0000-0000-000000000000",
  "limit": 10
}
```

Output example:

```json
{
  "status_code": 200,
  "body": [
    {
      "id": "8a8b0932-0497-4de5-902b-598e61bebc17",
      "name": "Railway smoke test"
    }
  ]
}
```

### `vw_create_monitor`

Input example:

```json
{
  "base_url": "https://vendor-watch-production.up.railway.app",
  "url": "https://httpbin.org/uuid",
  "name": "MCP-created monitor",
  "interval_minutes": 5,
  "profile_mode": "readability",
  "x_x402_receipt": "<fresh-receipt-if-gated>"
}
```

Output example:

```json
{
  "status_code": 201,
  "body": {
    "id": "11111111-1111-1111-1111-111111111111",
    "name": "MCP-created monitor"
  }
}
```

### `vw_get_reports`

Input example:

```json
{
  "base_url": "https://vendor-watch-production.up.railway.app",
  "monitor_id": "8a8b0932-0497-4de5-902b-598e61bebc17",
  "limit": 10,
  "x_x402_receipt": "<fresh-receipt-if-gated>"
}
```

Output example:

```json
{
  "status_code": 200,
  "body": []
}
```

Note: if `base_url` is not provided, tools default to:
`https://vendor-watch-production.up.railway.app`.
For gated endpoints, pass either `x_payment` (stub mode) or `x_x402_receipt` (real mode).

## Connect from an MCP host

Configure your stdio MCP host to launch:

- Command: `.venv\Scripts\python.exe` (or system `python`)
- Args: `-m mcp_vendor_watch.server`

Use your Railway deployment URL as `base_url` in tool inputs (or rely on the default above).
