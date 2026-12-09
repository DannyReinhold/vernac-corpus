# Warm run abort note (2026-12-09, ~02:15 MEZ)

The warm evaluation (--warm --repair-turns 1, persistent ScenarioCli MCP session
per implementation/repair ticket, docker-based daemon.mcp_argv) was deliberately
ABORTED by Danny Reinhold after 7 graded tickets in block 1 (001-007) and 6 in
block 2 (026-031). Reason: runtime (~2.3 min/ticket was on track for roughly
another hour) was deemed too long for the value of the remaining tickets.

Partial results at abort:
- Block 1 (7 tickets): 001 fail, 002 fail, 003 pass, 004 fail, 005 pass,
  006 fail, 007 pass -> 3/7 warm vs 4/7 cold on the same tickets.
- Block 2 (6 tickets): 026-029 fail, 030 fail, 031 fail -> 0/6 warm vs 1/6
  cold (030 passed cold only via its repair turn; the warm repair failed).

Early indication (NOT a complete measurement): the persistent warm MCP session
did not help and may have hurt - 006 and 030 flipped from cold pass to warm
fail. The repair turn inside the warm session failed to recover 001, 002, 004,
030 (daemon diagnostics provided). Raw captures of every attempted ticket are
committed under raw/qwen4-ft6-warm-repair1/ including in-progress files for
tickets cut off mid-flight (they may lack grade fields).

The cold run (16/50) remains the canonical Gen-6 acceptance measurement.
