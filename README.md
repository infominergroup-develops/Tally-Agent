# Accounts Agent — Phase 1 (Tally → OneDrive + ask the agent)

Runs on the **Windows PC where TallyPrime is installed**.

- `python agent.py sync`: for **every company open in Tally**, pulls its clients (Sundry Debtors) and writes
  `Accounts Agent/<Company name>/Clients (from Tally).xlsx` to OneDrive. If one company fails, the others still sync. Uses no AI, so it's free to run on a schedule.
- **Chat with your Tally data in Claude Desktop** on your Claude Pro plan (section 6). No API key needed.
- `python agent.py "which clients owe more than 50,000?"`: the same from Command Prompt. This needs a separate
  Claude API key, billed per use, so skip it if you use Claude Desktop.

This phase has no Tally writes and sends no emails. Those come in later phases, behind an approval step.

## 1. TallyPrime
Help (F1) → Settings → Connectivity → Client/Server configuration:
TallyPrime acts as **Server**, port **9000**. Keep every company you want synced open; the agent finds them by itself.

## 2. Microsoft 365 app (one time; needs an M365 admin)
1. entra.microsoft.com → App registrations → New registration → "Accounts Agent", Single tenant.
2. Authentication → **Allow public client flows: Yes**.
3. API permissions → Microsoft Graph → Delegated → `Files.ReadWrite`, `offline_access`, `User.Read` → **Grant admin consent**.
4. Copy the **Directory (tenant) ID** and **Application (client) ID**.

## 3. Install (Command Prompt)
```bat
cd C:\accounts-agent
py -m pip install -r requirements.txt
setx MS_TENANT_ID "<tenant id>"
setx MS_CLIENT_ID "<client id>"
```
Only for the `agent.py "<question>"` command (not needed for Claude Desktop):
`setx ANTHROPIC_API_KEY "<key from console.anthropic.com>"`

Close the window and open a new one so the variables load.

Optional settings:

| Variable | Default |
|---|---|
| `TALLY_URL` | `http://localhost:9000` |
| `ONEDRIVE_FOLDER` | `Accounts Agent` |
| `CLAUDE_MODEL` | `claude-opus-5-5`; set `claude-sonnet-5-5` to roughly halve the cost |

## 4. First run
```bat
py test_agent.py
py agent.py sync
```
The first `sync` prints a code. Open https://microsoft.com/devicelogin, enter it, and sign in with the
account that owns the client folders. The login is saved in `ms_token_cache.json`.
**Treat that file like a password.**

## 5. Run every hour automatically
```bat
schtasks /create /sc hourly /tn "Tally Client Sync" /tr "py C:\accounts-agent\agent.py sync"
```

## 6. Use it from Claude chat (Claude Pro, no API key)
Do this **after section 4**, so the Microsoft sign-in is already saved.

1. Install **Claude Desktop** from claude.ai/download on this server and sign in with your Pro account.
2. In Claude Desktop: **Settings → Developer → Edit Config**. This opens `claude_desktop_config.json`.
   Replace its contents with the following (if it already has other `mcpServers`, add only the `tally` entry):
   ```json
   {
     "mcpServers": {
       "tally": {
         "command": "py",
         "args": ["C:\\accounts-agent\\mcp_server.py"]
       }
     }
   }
   ```
3. Fully quit Claude Desktop (right-click its tray icon → Quit) and open it again.
4. Start a new chat. Under the tools / connectors button you should see **tally** with 3 tools.
5. Ask, for example: *"Which clients of Infominer owe more than 50,000?"* Claude asks permission the first
   time it uses each tool; choose **Always allow** for the read-only ones (`list_companies`, `find_clients`).

TallyPrime must be open on this server while you chat.
