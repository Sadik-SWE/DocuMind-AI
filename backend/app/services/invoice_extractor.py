
import csv
import io
import re

from app.schemas.invoice import InvoiceData


def clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", str(value)).strip(" :\t")


def find_value(text: str, patterns: list[str]) -> str | None:
    for pattern in patterns:
        match = re.search(
            pattern,
            text,
            flags=re.IGNORECASE | re.MULTILINE
        )

        if match:
            return clean_text(match.group(1))

    return None


def parse_amount(value: str | None) -> float | None:
    if value is None or str(value).strip() == "":
        return None

    cleaned = re.sub(r"[^\d.,\-]", "", str(value))

    if not cleaned:
        return None

    if "," in cleaned and "." in cleaned:
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")

    elif "," in cleaned:
        parts = cleaned.split(",")

        if len(parts[-1]) == 2:
            cleaned = "".join(parts[:-1]) + "." + parts[-1]
        else:
            cleaned = "".join(parts)

    try:
        return float(cleaned)
    except ValueError:
        return None


def normalize_header(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def extract_csv_invoices(text: str) -> list[dict] | None:
    """
    Extract multiple invoice records from CSV text.
    """

    try:
        reader = csv.DictReader(io.StringIO(text.strip()))

        if not reader.fieldnames:
            return None

        headers = {
            normalize_header(header): header
            for header in reader.fieldnames
            if header
        }

        aliases = {
            "invoice_number": [
                "invoice",
                "invoicenumber",
                "invoiceno",
                "invoiceid",
                "billnumber",
                "billno"
            ],
            "customer_name": [
                "customer",
                "customername",
                "client",
                "clientname",
                "buyer"
            ],
            "supplier_name": [
                "supplier",
                "suppliername",
                "vendor",
                "vendorname",
                "seller"
            ],
            "invoice_date": [
                "date",
                "invoicedate",
                "billdate"
            ],
            "total": [
                "grandtotal",
                "invoicetotal",
                "totaldue",
                "amountdue",
                "total",
                "amount"
            ],
            "subtotal": [
                "subtotal",
                "subamount"
            ],
            "tax": [
                "tax",
                "vat",
                "gst"
            ]
        }

        selected = {}

        for field, names in aliases.items():
            for name in names:
                if name in headers:
                    selected[field] = headers[name]
                    break

        if (
            "invoice_number" not in selected
            or "total" not in selected
        ):
            return None

        invoices = []

        for row in reader:
            if not row:
                continue

            invoice_number = clean_text(
                row.get(selected["invoice_number"], "") or ""
            )

            if not invoice_number:
                continue

            customer = (
                clean_text(
                    row.get(selected["customer_name"], "") or ""
                )
                if "customer_name" in selected
                else None
            )

            supplier = (
                clean_text(
                    row.get(selected["supplier_name"], "") or ""
                )
                if "supplier_name" in selected
                else None
            )

            invoice_date = (
                clean_text(
                    row.get(selected["invoice_date"], "") or ""
                )
                if "invoice_date" in selected
                else None
            )

            total = parse_amount(
                row.get(selected["total"], "")
            )

            subtotal = (
                parse_amount(row.get(selected["subtotal"], ""))
                if "subtotal" in selected
                else None
            )

            tax = (
                parse_amount(row.get(selected["tax"], ""))
                if "tax" in selected
                else None
            )

            invoice = InvoiceData(
                invoice_number=invoice_number,
                invoice_date=invoice_date or None,
                supplier_name=supplier or None,
                customer_name=customer or None,
                subtotal=subtotal,
                tax=tax,
                total=total,
                currency=None,
                line_items=[]
            )

            invoices.append(invoice.model_dump())

        return invoices or None

    except (csv.Error, TypeError, ValueError):
        return None


def extract_invoices_from_records(
    records: list[dict]
) -> list[dict] | None:
    """
    Extract invoices directly from structured spreadsheet records.
    """

    if not records or not isinstance(records, list):
        return None

    first_row = records[0]

    if not isinstance(first_row, dict):
        return None

    headers = {
        normalize_header(key): key
        for key in first_row.keys()
    }

    aliases = {
        "invoice_number": [
            "invoice",
            "invoicenumber",
            "invoiceno",
            "invoiceid",
            "billnumber",
            "billno"
        ],
        "customer_name": [
            "customer",
            "customername",
            "client",
            "clientname",
            "buyer"
        ],
        "supplier_name": [
            "supplier",
            "suppliername",
            "vendor",
            "vendorname",
            "seller"
        ],
        "invoice_date": [
            "date",
            "invoicedate",
            "billdate"
        ],
        "total": [
            "grandtotal",
            "invoicetotal",
            "totaldue",
            "amountdue",
            "total",
            "amount"
        ],
        "subtotal": [
            "subtotal",
            "subamount"
        ],
        "tax": [
            "tax",
            "vat",
            "gst"
        ]
    }

    selected = {}

    for field, names in aliases.items():
        for name in names:
            if name in headers:
                selected[field] = headers[name]
                break

    if (
        "invoice_number" not in selected
        or "total" not in selected
    ):
        return None

    invoices = []

    for row in records:
        if not isinstance(row, dict):
            continue

        invoice_number = clean_text(
            str(row.get(selected["invoice_number"]) or "")
        )

        if not invoice_number:
            continue

        customer = (
            clean_text(
                str(row.get(selected["customer_name"]) or "")
            )
            if "customer_name" in selected
            else None
        )

        supplier = (
            clean_text(
                str(row.get(selected["supplier_name"]) or "")
            )
            if "supplier_name" in selected
            else None
        )

        invoice_date = (
            clean_text(
                str(row.get(selected["invoice_date"]) or "")
            )
            if "invoice_date" in selected
            else None
        )

        total = parse_amount(
            row.get(selected["total"])
        )

        subtotal = (
            parse_amount(row.get(selected["subtotal"]))
            if "subtotal" in selected
            else None
        )

        tax = (
            parse_amount(row.get(selected["tax"]))
            if "tax" in selected
            else None
        )

        invoice = InvoiceData(
            invoice_number=invoice_number,
            invoice_date=invoice_date or None,
            supplier_name=supplier or None,
            customer_name=customer or None,
            subtotal=subtotal,
            tax=tax,
            total=total,
            currency=None,
            line_items=[]
        )

        invoices.append(invoice.model_dump())

    return invoices or None


def extract_invoice_data(extracted_text: str) -> dict:
    """
    Extract a single invoice from unstructured document text.
    """

    text = extracted_text or ""

    invoice_number = find_value(text, [
        r"(?:invoice\s*(?:number|no\.?|#|id))\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-\/]+)",
        r"\b(INV[-\/]?[A-Z0-9\-\/]+)\b"
    ])

    invoice_date = find_value(text, [
        r"(?:invoice\s*date|date)\s*[:\-]?\s*(\d{1,4}[\/\-.]\d{1,2}[\/\-.]\d{1,4})",
        r"(?:invoice\s*date|date)\s*[:\-]?\s*([A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4})"
    ])

    supplier_name = find_value(text, [
        r"(?:supplier|vendor|seller|from)\s*[:\-]\s*([^\n]+)"
    ])

    customer_name = find_value(text, [
        r"(?:customer|client|bill\s*to|ship\s*to)\s*[:\-]\s*([^\n]+)"
    ])

    subtotal_text = find_value(text, [
        r"(?:sub\s*total|subtotal)\s*[:\-]?\s*([$€£৳]?\s*[\d,]+(?:\.\d{1,2})?)"
    ])

    tax_text = find_value(text, [
        r"(?:tax|vat|gst)\s*[:\-]?\s*([$€£৳]?\s*[\d,]+(?:\.\d{1,2})?)"
    ])

    # Match specific total labels before the generic total label.
    total_text = find_value(text, [
        r"(?:grand\s*total|invoice\s*total|total\s*due|amount\s*due)\s*[:\-]?\s*([$€£৳]?\s*[\d,]+(?:\.\d{1,2})?)",
        r"(?<!sub)\btotal\b\s*[:\-]?\s*([$€£৳]?\s*[\d,]+(?:\.\d{1,2})?)"
    ])

    currency = None

    currency_match = re.search(
        r"(BDT|USD|EUR|GBP|INR|৳|\$|€|£)",
        text,
        flags=re.IGNORECASE
    )

    if currency_match:
        currency_map = {
            "৳": "BDT",
            "$": "USD",
            "€": "EUR",
            "£": "GBP"
        }

        symbol = currency_match.group(1)
        currency = currency_map.get(symbol, symbol.upper())

    invoice = InvoiceData(
        invoice_number=invoice_number,
        invoice_date=invoice_date,
        supplier_name=supplier_name,
        customer_name=customer_name,
        subtotal=parse_amount(subtotal_text),
        tax=parse_amount(tax_text),
        total=parse_amount(total_text),
        currency=currency,
        line_items=[]
    )

    return invoice.model_dump()


def extract_invoice_records(
    extracted_text: str,
    records: list[dict] | None = None
) -> list[dict]:
    """
    Prefer structured spreadsheet records.
    Fall back to CSV text parsing and normal text extraction.
    """

    if records:
        record_invoices = extract_invoices_from_records(records)

        if record_invoices:
            return record_invoices

    text = extracted_text or ""

    csv_invoices = extract_csv_invoices(text)

    if csv_invoices:
        return csv_invoices

    return [extract_invoice_data(text)]
