"""A guarded browser for language-model agents: one Chromium per agent, started on the first
call and stopped when nobody uses it, behind a proxy that refuses every private address.

It imports nothing of any harness. What it needs from one comes through `ports`, `gate` and
`texts`, each with a default that serves on its own (`agent-browser mcp`)."""
