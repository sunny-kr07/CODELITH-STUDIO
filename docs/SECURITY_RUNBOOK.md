# Security Runbook

## MCP server compromise

1. Disable the server immediately.
2. Revoke or rotate server credentials.
3. Review execution history and audit records.
4. Deny permissions for every affected agent/tool pair.
5. Investigate arguments and outputs for secret leakage.

## Test or sandbox failure

1. Cancel the run to stop new tool calls.
2. Preserve test logs and run metadata.
3. Confirm the workspace is still isolated and network-disabled.
4. Rebuild the sandbox image before retrying.

## Runaway model or repair loop

1. Cancel the run.
2. Check centralized call, token, repair and duration budgets.
3. Record the terminal reason.
4. Do not retry provider or MCP failures automatically when policy or arguments are invalid.
