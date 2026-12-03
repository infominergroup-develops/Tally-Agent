"""OneDrive for Business via Microsoft Graph, signed in once with a device code (delegated Files.ReadWrite)."""
import os
import sys
from urllib.parse import quote

import msal
import requests

SCOPES = ["Files.ReadWrite"]  # MSAL adds offline_access itself
# The cache holds the refresh token: treat it like a password, keep it on this PC only.
CACHE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ms_token_cache.json")


def _token() -> str:
    cache = msal.SerializableTokenCache()
    if os.path.exists(CACHE_FILE):
        with open(CACHE_FILE) as f:
            cache.deserialize(f.read())
    app = msal.PublicClientApplication(
        os.environ["MS_CLIENT_ID"],
        authority=f"https://login.microsoftonline.com/{os.environ['MS_TENANT_ID']}",
        token_cache=cache,
    )
    accounts = app.get_accounts()
    result = app.acquire_token_silent(SCOPES, account=accounts[0]) if accounts else None
    if not result:
        flow = app.initiate_device_flow(scopes=SCOPES)
        if "user_code" not in flow:
            raise RuntimeError(f"Microsoft sign-in failed: {flow.get('error_description', flow)}")
        # stderr: under Claude Desktop, stdout carries the MCP protocol. "Go to microsoft.com/devicelogin, enter code ..."
        print(flow["message"], file=sys.stderr, flush=True)
        result = app.acquire_token_by_device_flow(flow)
    if "access_token" not in result:
        raise RuntimeError(f"Microsoft sign-in failed: {result.get('error_description', result)}")
    if cache.has_state_changed:
        with open(CACHE_FILE, "w") as f:
            f.write(cache.serialize())
    return result["access_token"]


def upload(path: str, data: bytes) -> str:
    """Create or overwrite a file in the signed-in user's OneDrive. Returns its web URL."""
    # shortcut: single PUT; Graph caps simple uploads (~250 MB), far above a client sheet.
    url = f"https://graph.microsoft.com/v1.0/me/drive/root:/{quote(path.strip('/'))}:/content"
    r = requests.put(url, data=data, headers={"Authorization": f"Bearer {_token()}"}, timeout=120)
    if r.status_code == 423:
        raise RuntimeError(f"'{path}' is locked in OneDrive (someone has it open for editing). Close it and retry.")
    r.raise_for_status()
    return r.json()["webUrl"]
