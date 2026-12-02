"""TallyPrime XML-over-HTTP client. TallyPrime must be running as a Server on port 9000."""
import os
import re
import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation
from xml.sax.saxutils import escape

import requests

TALLY_URL = os.environ.get("TALLY_URL", "http://localhost:9000")

COMPANIES_REQUEST = """<ENVELOPE>
 <HEADER><VERSION>1</VERSION><TALLYREQUEST>Export</TALLYREQUEST><TYPE>Collection</TYPE><ID>AgentCompanies</ID></HEADER>
 <BODY><DESC>
  <STATICVARIABLES><SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT></STATICVARIABLES>
  <TDL><TDLMESSAGE>
   <COLLECTION NAME="AgentCompanies" ISMODIFY="No"><TYPE>Company</TYPE><FETCH>Name</FETCH></COLLECTION>
  </TDLMESSAGE></TDL>
 </DESC></BODY>
</ENVELOPE>"""

# Every request names its company: with several open, Tally would otherwise use whichever one is active.
CLIENTS_REQUEST = """<ENVELOPE>
 <HEADER><VERSION>1</VERSION><TALLYREQUEST>Export</TALLYREQUEST><TYPE>Collection</TYPE><ID>AgentClients</ID></HEADER>
 <BODY><DESC>
  <STATICVARIABLES><SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT><SVCURRENTCOMPANY>{company}</SVCURRENTCOMPANY></STATICVARIABLES>
  <TDL><TDLMESSAGE>
   <COLLECTION NAME="AgentClients" ISMODIFY="No">
    <TYPE>Ledger</TYPE>
    <CHILDOF>$$GroupSundryDebtors</CHILDOF>
    <BELONGSTO>Yes</BELONGSTO>
    <FETCH>Name, Parent, ClosingBalance, Email, LedgerPhone, LedgerMobile, PartyGSTIN, Address, LedStateName, PinCode, LedMailingDetails, LedGSTRegDetails</FETCH>
   </COLLECTION>
  </TDLMESSAGE></TDL>
 </DESC></BODY>
</ENVELOPE>"""

# Tally emits control-character entities like &#4; that are illegal in XML 1.0 and break parsers.
_BAD_ENTITY = re.compile(r"&#(?:0*(?:[0-8]|1[124-9]|2[0-9]|3[01])|x0*(?:[0-8bcef]|1[0-9a-f]));", re.I)
_BAD_CHAR = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_XML_DECL = re.compile(r"^\s*<\?xml[^>]*\?>")


def parse_response(text: str) -> ET.Element:
    text = _XML_DECL.sub("", _BAD_CHAR.sub("", _BAD_ENTITY.sub("", text)))
    root = ET.fromstring(text)
    error = root.findtext(".//LINEERROR")
    if error:
        raise RuntimeError(f"Tally error: {error.strip()}")
    return root


def _post(xml: str) -> ET.Element:
    try:
        r = requests.post(TALLY_URL, data=xml.encode("utf-8"),
                          headers={"Content-Type": "text/xml;charset=utf-8"}, timeout=60)
    except requests.ConnectionError as e:
        raise RuntimeError(f"Cannot reach Tally at {TALLY_URL}. Is TallyPrime open with a company loaded "
                           "and set to act as Server on port 9000?") from e
    r.raise_for_status()
    raw = r.content
    text = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8", errors="replace")
    return parse_response(text)


def _amount(text: str | None) -> Decimal:
    """Tally amount -> Decimal. Tally's sign convention: debit is negative."""
    t = (text or "").replace(",", "").strip()
    sign = -1 if t.endswith("Dr") else 1
    t = t.removesuffix("Dr").removesuffix("Cr").strip()
    try:
        return sign * Decimal(t or "0")
    except InvalidOperation:
        raise ValueError(f"Unexpected amount from Tally: {text!r}")


def _first(el: ET.Element, tag: str) -> str:
    for e in el.iter(tag):
        if e.text and e.text.strip():
            return e.text.strip()
    return ""


def parse_clients(root: ET.Element) -> list[dict]:
    clients = []
    for led in root.iter("LEDGER"):
        # TallyPrime 3+ keeps address and GST history in .LIST blocks.
        # shortcut: assumes the last entry is the current one; switch to comparing APPLICABLEFROM if old addresses show up.
        mailing = led.findall("LEDMAILINGDETAILS.LIST")
        gst = led.findall("LEDGSTREGDETAILS.LIST")
        addr_src = mailing[-1] if mailing else led
        gst_src = gst[-1] if gst else led
        balance = _amount(led.findtext("CLOSINGBALANCE"))
        clients.append({
            "name": (led.get("NAME") or led.findtext("NAME.LIST/NAME") or "").strip(),
            "group": (led.findtext("PARENT") or "").strip(),
            "email": _first(led, "EMAIL"),
            "phone": _first(led, "LEDGERMOBILE") or _first(led, "LEDGERPHONE"),
            "gstin": _first(gst_src, "GSTIN") or _first(led, "PARTYGSTIN"),
            "address": ", ".join(a.text.strip() for a in addr_src.iter("ADDRESS") if a.text and a.text.strip()),
            "state": _first(addr_src, "STATE") or _first(led, "LEDSTATENAME"),
            "pincode": _first(addr_src, "PINCODE"),
            "receivable": -balance,  # positive = client owes us
        })
    return clients


def parse_companies(root: ET.Element) -> list[str]:
    names = ((c.get("NAME") or c.findtext("NAME") or "").strip() for c in root.iter("COMPANY"))
    return [n for n in names if n]


def get_companies() -> list[str]:
    """Names of the companies currently open in Tally."""
    return parse_companies(_post(COMPANIES_REQUEST))


def get_clients(company: str) -> list[dict]:
    """All ledgers under Sundry Debtors (including sub-groups) of one company."""
    return parse_clients(_post(CLIENTS_REQUEST.format(company=escape(company))))
