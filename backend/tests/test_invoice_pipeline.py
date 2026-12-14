
import pytest

from app.services.invoice_extractor import (
    extract_invoice_data,
    extract_invoice_records,
)
from app.services.invoice_validator import validate_invoice


SAMPLE_TEXT = """
Invoice Number: INV-2026-001
Invoice Date: 12/12/2026
Supplier: ABC Technologies Ltd
Customer: XYZ Company
Subtotal: 1000.00
Tax: 150.00
Grand Total: 1150.00
Currency: BDT
"""


def test_extract_invoice_fields():
    invoice = extract_invoice_data(SAMPLE_TEXT)

    assert invoice["invoice_number"] == "INV-2026-001"
    assert invoice["supplier_name"] == "ABC Technologies Ltd"
    assert invoice["customer_name"] == "XYZ Company"
    assert invoice["subtotal"] == 1000.0
    assert invoice["tax"] == 150.0
    assert invoice["total"] == 1150.0


def test_valid_invoice_has_no_errors():
    invoice = extract_invoice_data(SAMPLE_TEXT)

    errors = validate_invoice(invoice)

    assert errors == []


def test_extract_multiple_csv_invoices():
    records = [
        {
            "Invoice": "INV-001",
            "Customer": "ABC Ltd",
            "Amount": "1500",
        },
        {
            "Invoice": "INV-002",
            "Customer": "XYZ Ltd",
            "Amount": "2500",
        },
    ]

    invoices = extract_invoice_records("", records=records)

    assert len(invoices) == 2
    assert invoices[0]["invoice_number"] == "INV-001"
    assert invoices[0]["total"] == 1500.0
    assert invoices[1]["invoice_number"] == "INV-002"
    assert invoices[1]["total"] == 2500.0


def test_invalid_invoice_requires_review():
    invoice = {
        "invoice_number": None,
        "invoice_date": None,
        "supplier_name": None,
        "customer_name": None,
        "subtotal": None,
        "tax": None,
        "total": None,
        "currency": None,
        "line_items": [],
    }

    errors = validate_invoice(invoice)

    assert len(errors) > 0
