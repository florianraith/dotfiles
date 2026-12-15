# Harness reference

How to launch, configure and read each contestant harness headlessly. Model slugs go stale: list them with the command given per harness before a run.

## Claude Code (`claude`)

- **Launch**: `claude -p "$(cat prompt.md)" --model <id> --effort <level> > <name>.md 2> <name>.err`
- **Models**: Claude model ids, e.g. `claude-opus-5-5`, `claude-sonnet-5-5`.
- **MCP lane**: `--strict-mcp-config --mcp-config '{"mcpServers":{...}}'`. Strict drops the user and project servers, so list every server the task needs.
- **Permissions**: `--allowedTools <tool> ...` (a bare `mcp__<server>` allows the whole server). `--permission-mode acceptEdits` for tasks that write. A denied tool in print mode is refused silently and the agent carries on, so read its report for gaps.
- **Logs**: `~/.claude/projects/<cwd with / as ->/<session>.jsonl`.

## Codex (`codex`)

- **Launch**: `codex exec -m <slug> -c model_reasoning_effort='"<level>"' -C <dir> -o <name>.md "$(cat prompt.md)" > <name>.log 2>&1`. `-o` writes only the final message.
- **Models**: `codex debug models | grep -o '"slug":"[^"]*"'`.
- **MCP lane**: `-c 'mcp_servers.<server>.command="npx"' -c 'mcp_servers.<server>.args=["-y","<package>","<flag>"]'` overrides one server for this session.
- **Permissions**: `-s read-only` or `-s workspace-write`. `--approve-for-me` routes approval requests to an automatic reviewer, which runs as extra sessions (`approval_reviews` in the stats).
- **Logs**: `~/.codex/sessions/YYYY/MM/DD/rollout-*.jsonl`. Reviewer sessions share the main `session_id`.

## Antigravity CLI (`agy`, Gemini models)

- **Launch**: `agy -p "$(cat prompt.md)" --model <id> --settings '<json>' > <name>.md 2> <name>.err`
- **Models**: `agy models`, e.g. `gemini-4-neon-high`.
- **MCP lane**: servers come only from the global `~/.gemini/config/mcp_config.json` plus the project's MCP config. There is no session override, so Antigravity gets the default lane of every resource (e.g. the original Chrome profile) and the other contestants get copies.
- **Permissions**: `--settings '{"permissions":{"allow":[...]}}'` applies to this session only. Headless mode auto-denies anything not allowed and then **aborts with no output**: stderr reads `jetski: no output produced — a tool required the "<kind>" permission`. The exact tool is in the transcript: `grep -o 'denied permission for [^\\]*' <transcript>`. Rule forms seen: `mcp(<server>/*)`, `mcp(<server>/<tool>)`, `execute_url(<host or url>)`. Every abort costs a full rerun, so pre-grant the read-only tools of every MCP server the project offers (e.g. `mcp(laravel-boost/*)`) and `execute_url` of the app host.
- **Logs**: `~/.gemini/antigravity-cli/brain/<id>/.system_generated/logs/transcript_full.jsonl`.
