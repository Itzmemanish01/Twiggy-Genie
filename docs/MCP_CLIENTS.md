# External MCP clients

Production endpoint: `https://twiggy-api-production.up.railway.app/mcp` (Streamable HTTP).
Twiggy requires a custom `Authorization: Bearer <token>` header; there is no OAuth discovery flow. Use a client that supports custom headers. ChatGPT/Claude connector compatibility is not certified by these tests.

## Generate a guest token

From PowerShell:

```powershell
$base = "https://twiggy-api-production.up.railway.app"
$session = Invoke-RestMethod -Method Post -Uri "$base/api/eval/token" -ContentType "application/json" -Body '{"city":"Bengaluru","diet":"veg","allergens":["peanut"],"budget":2500}'
```

Each call creates an isolated user. Reuse the token for the entire task; never publish it in logs, screenshots or Git. Sessions expire after seven days. Revoke when finished:

```powershell
Invoke-RestMethod -Method Post -Uri "$base/api/logout" -Headers @{Authorization="Bearer $($session.token)"}
Remove-Variable session
```

## Reproducible Inspector and SDK check

The Phase 4 test used MCP Inspector **2.20.0** and Python MCP SDK **1.30.0**. Install the Inspector locally, outside tracked source, from the project root:

```powershell
npm.cmd install --prefix backend/.venv/mcp-inspector --save-exact @modelcontextprotocol/inspector@2.20.0
backend/.venv/Scripts/python.exe backend/scripts/verify_mcp.py --api https://twiggy-api-production.up.railway.app --inspector backend/.venv/mcp-inspector/node_modules/@modelcontextprotocol/inspector/clients/launcher/build/index.js --output docs/phase4-mcp-verification.json
```

The script checks health, missing/invalid bearer rejection, SDK initialization and all 13 typed tool schemas, then runs the real Inspector CLI's `tools/list` and `tools/call` (`view_cart`). It uses a temporary config file, captures subprocess output without logging it, deletes the config and revokes its guest token. It finally verifies revocation. The report contains no credentials. The script does not place an order; the separate ordering regression below does.

For interactive Inspector, start its launcher without `--cli`:

```powershell
node backend/.venv/mcp-inspector/node_modules/@modelcontextprotocol/inspector/clients/launcher/build/index.js
```

Open the local URL printed by the Inspector, select Streamable HTTP, enter the endpoint and add the authorization header using your guest token. Connect, list tools and invoke `view_cart` with `{}`. Use the local proxy if a direct browser connection is blocked by CORS. Keep the Inspector on loopback and close it after testing. Phase 4 verified the CLI, not a manual Inspector GUI session.

Inspector session config shape (replace the placeholder locally; never commit a real token):

```json
{
  "mcpServers": {
    "twiggy": {
      "type": "streamable-http",
      "url": "https://twiggy-api-production.up.railway.app/mcp",
      "headers": { "Authorization": "Bearer <private-token>" }
    }
  }
}
```

Invoke the launcher with `--cli --config <private-config-path> --server twiggy --method tools/list`, or `--method tools/call --tool-name view_cart`. The verification script is preferable for repeatable checks because it handles cleanup.

## VS Code configuration

Example `.vscode/mcp.json` using a secret prompt instead of embedding credentials:

```json
{
  "inputs": [
    { "id": "twiggy-token", "type": "promptString", "description": "Twiggy bearer token", "password": true }
  ],
  "servers": {
    "twiggy": {
      "type": "http",
      "url": "https://twiggy-api-production.up.railway.app/mcp",
      "headers": { "Authorization": "Bearer ${input:twiggy-token}" }
    }
  }
}
```

This is a documented configuration, not a claim that a VS Code assistant session was exercised. Existing workspace editor settings are left untouched. Review tool approvals before allowing a client to mutate carts or place simulated orders.

## Tool contract and checkout

Discovery exposes `search_restaurants`, `list_dish_names`, `get_menu`, `add_allergens`, `update_preferences`, `add_to_cart`, `edit_cart`, `view_cart`, `preview_order`, `place_order`, `list_orders`, `track_order`, `cancel_order`. Use discovery schemas for arguments. HTTP commerce endpoints use query parameters; MCP uses structured JSON arguments.

Preview the cart and show the total before requesting approval. Pass its confirmation ID to `place_order`. Above INR 2,000, the first valid call persists the first approval and returns an additional-approval error. Show that prompt; only after a second human approval call again with the same ID and `confirm_high_value=true`. Re-preview after an edit or five-minute expiry. Never treat a tool's `isError=true` result as success.

The official SDK ordering regression creates isolated diners and simulated orders, then cancels the successful order. It checks constraints, stale previews, the high-value second stage, replay rejection and user isolation:

```powershell
$env:TEST_API_URL = "https://twiggy-api-production.up.railway.app"
try {
    backend/.venv/Scripts/python.exe -m pytest backend/tests/mcp/test_connection.py -q --tb=short
    if ($LASTEXITCODE -ne 0) { throw "MCP ordering verification failed" }
} finally { Remove-Item Env:TEST_API_URL -ErrorAction SilentlyContinue }
```

## Troubleshooting

| Symptom | Check |
| --- | --- |
| 401 | Token expiry/revocation; correct bearer on every request |
| Host/origin rejection | Railway `MCP_PUBLIC_HOST`, exact endpoint and Inspector proxy |
| Tool error / 422 | Current profile, catalogue compatibility, cart version and confirmation stage |
| Old preview fails | Obtain a fresh preview after cart/profile changes or expiry |
| Connection fails | `/health`, Railway deployment, Neon availability and billing |

References: [Inspector CLI](https://github.com/modelcontextprotocol/inspector/blob/main/clients/cli/README.md), [Inspector server configuration](https://github.com/modelcontextprotocol/inspector/blob/main/docs/mcp-server-configuration.md), [VS Code MCP configuration](https://code.visualstudio.com/docs/agents/reference/mcp-configuration).
