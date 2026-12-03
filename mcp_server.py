"""Tally tools for Claude Desktop (chat on your Claude Pro plan, no API key needed).

Claude Desktop starts this file itself; see README "Use it from Claude chat".
"""
import json

from mcp.server.mcpserver import MCPServer

import agent
import tally

server = MCPServer(
    "Tally Agent",
    instructions="Live TallyPrime data for an accounting firm. Several companies are open in Tally: call "
    "list_companies first and use the exact name. If it is unclear which company the user means, ask. Never mix "
    "figures from different companies. 'receivable' is what the client owes the firm (negative = the firm owes the "
    "client). Amounts are in Indian rupees. Never invent figures.",
)


@server.tool()
def list_companies() -> str:
    """Names of the companies currently open in Tally. Use these exact names in the other tools."""
    return json.dumps(tally.get_companies(), ensure_ascii=False)


@server.tool()
def find_clients(company: str, search: str = "") -> str:
    """Clients (Sundry Debtors) of one Tally company with email, phone, GSTIN, address and amount receivable.

    Args:
        company: Exact company name as returned by list_companies.
        search: Part of the client name to filter by, case-insensitive. Empty string returns all clients.
    """
    s = search.lower()
    return json.dumps([c for c in tally.get_clients(company) if s in c["name"].lower()], default=str, ensure_ascii=False)


@server.tool()
def sync_clients_to_onedrive() -> str:
    """For every company open in Tally, overwrite its client Excel file in OneDrive. Returns one line per company."""
    return agent.sync_clients()


if __name__ == "__main__":
    server.run()
