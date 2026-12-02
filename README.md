# Accounts Agent — Phase 1 (Tally → OneDrive + ask the agent)

Runs on the **Windows PC where TallyPrime is installed**.

- `python agent.py sync`: for **every company open in Tally**, pulls its clients (Sundry Debtors) and writes
  `Accounts Agent/<Company name>/Clients (from Tally).xlsx` to OneDrive. If one company fails, the others still sync. Uses no AI, so it's free to run on a schedule.
- `python agent.py "which clients owe more than 50,000?"`: Claude answers using live Tally data,
  and can refresh the OneDrive sheet when you ask it to.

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
setx ANTHROPIC_API_KEY "<key from console.anthropic.com>"
```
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
