from app.services.invoice_extractor import extract_invoice_data
from app.services.invoice_validator import validate_invoice


sample_text = """
Invoice Number: INV-2026-001
Invoice Date: 12/12/2026
Supplier: ABC Technologies Ltd
Customer: XYZ Company
Subtotal: 1000.00
Tax: 150.00
Grand Total: 1150.00
Currency: BDT
"""

invoice = extract_invoice_data(sample_text)
errors = validate_invoice(invoice)

print("\n===== EXTRACTED INVOICE DATA =====")
print(invoice)

print("\n===== VALIDATION ERRORS =====")
print(errors)

print("\n===== TEST RESULT =====")
if not errors:
    print("Invoice validation passed!")
else:
    print(f"Manual review required. Found {len(errors)} issue(s).")