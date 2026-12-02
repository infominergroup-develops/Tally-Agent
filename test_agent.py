"""Offline self-check (no Tally, OneDrive or Claude needed): python test_agent.py"""
import io
from decimal import Decimal

from openpyxl import load_workbook

import tally
from agent import clients_workbook

# Two ledgers: old-style fields, and TallyPrime 3+ style with address/GST history lists.
# Includes a control-char entity (&#4;) that Tally really emits and that breaks plain XML parsers.
SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE><BODY><DATA><COLLECTION>
 <LEDGER NAME="Sharma Traders" RESERVEDNAME="">
  <PARENT TYPE="String">Sundry Debtors</PARENT>
  <CLOSINGBALANCE TYPE="Amount">-1,25,000.50</CLOSINGBALANCE>
  <EMAIL TYPE="String">accounts@sharma.example</EMAIL>
  <LEDGERMOBILE TYPE="String">9800000000</LEDGERMOBILE>
  <PARTYGSTIN TYPE="String">07AAAAA0000A1Z5</PARTYGSTIN>
  <LEDSTATENAME TYPE="String">Delhi</LEDSTATENAME>
  <ADDRESS.LIST TYPE="String"><ADDRESS>12 Main Rd&#4;</ADDRESS><ADDRESS>Karol Bagh</ADDRESS></ADDRESS.LIST>
 </LEDGER>
 <LEDGER NAME="Mehta &amp; Sons" RESERVEDNAME="">
  <PARENT TYPE="String">Mumbai Debtors</PARENT>
  <CLOSINGBALANCE TYPE="Amount">5000.00</CLOSINGBALANCE>
  <LEDMAILINGDETAILS.LIST>
   <ADDRESS.LIST TYPE="String"><ADDRESS>Old Address</ADDRESS></ADDRESS.LIST><STATE>Gujarat</STATE>
  </LEDMAILINGDETAILS.LIST>
  <LEDMAILINGDETAILS.LIST>
   <ADDRESS.LIST TYPE="String"><ADDRESS>5 Marine Dr</ADDRESS></ADDRESS.LIST><STATE>Maharashtra</STATE><PINCODE>400002</PINCODE>
  </LEDMAILINGDETAILS.LIST>
  <LEDGSTREGDETAILS.LIST><GSTIN>27BBBBB1111B1Z5</GSTIN></LEDGSTREGDETAILS.LIST>
 </LEDGER>
</COLLECTION></DATA></BODY></ENVELOPE>"""

a, b = tally.parse_clients(tally.parse_response(SAMPLE))
assert a["name"] == "Sharma Traders" and a["receivable"] == Decimal("125000.50"), a
assert a["gstin"] == "07AAAAA0000A1Z5" and a["state"] == "Delhi" and a["address"] == "12 Main Rd, Karol Bagh", a
assert a["phone"] == "9800000000" and a["email"] == "accounts@sharma.example", a
assert b["name"] == "Mehta & Sons" and b["receivable"] == Decimal("-5000.00"), b  # credit balance: we owe them
assert b["address"] == "5 Marine Dr" and b["state"] == "Maharashtra" and b["pincode"] == "400002", b
assert b["gstin"] == "27BBBBB1111B1Z5" and b["group"] == "Mumbai Debtors", b

assert tally._amount("12,500.00 Dr") == Decimal("-12500.00")
assert tally._amount("300 Cr") == Decimal("300")

try:
    tally.parse_response("<ENVELOPE><LINEERROR>Could not find Company 'X'</LINEERROR></ENVELOPE>")
    raise AssertionError("Tally error was not raised")
except RuntimeError as e:
    assert "Could not find Company" in str(e)

companies = tally.parse_companies(tally.parse_response(
    '<ENVELOPE><BODY><DATA><COLLECTION><COMPANY NAME="Infominer Services Private Limited"/>'
    '<COMPANY><NAME>MCO &amp; Co</NAME></COMPANY></COLLECTION></DATA></BODY></ENVELOPE>'))
assert companies == ["Infominer Services Private Limited", "MCO & Co"], companies

wb = load_workbook(io.BytesIO(clients_workbook("MCO & Co", [a, b])))
assert wb["About"]["B1"].value == "MCO & Co"
ws = wb["Clients"]
assert ws["A1"].value == "Client" and ws["A3"].value == "Mehta & Sons" and float(ws["I2"].value) == 125000.50

print("All checks passed")
