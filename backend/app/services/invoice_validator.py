
def validate_invoice(invoice: dict) -> list[dict]:
    errors = []

    required_fields = {
        "invoice_number": "Invoice number is missing.",
        "invoice_date": "Invoice date is missing.",
        "supplier_name": "Supplier name is missing.",
        "customer_name": "Customer name is missing.",
        "total": "Invoice total is missing."
    }

    for field, message in required_fields.items():
        if not invoice.get(field):
            errors.append({
                "field": field,
                "type": "missing_field",
                "message": message
            })

    subtotal = invoice.get("subtotal")
    tax = invoice.get("tax")
    total = invoice.get("total")

    for field in ("subtotal", "tax", "total"):
        value = invoice.get(field)

        if value is not None and value < 0:
            errors.append({
                "field": field,
                "type": "invalid_value",
                "message": f"{field} cannot be negative."
            })

    if subtotal is not None and tax is not None and total is not None:
        calculated_total = round(subtotal + tax, 2)

        if abs(calculated_total - total) > 0.02:
            errors.append({
                "field": "total",
                "type": "calculation_mismatch",
                "message": (
                    f"Subtotal ({subtotal}) + tax ({tax}) "
                    f"does not match total ({total})."
                )
            })

    line_items = invoice.get("line_items") or []

    for index, item in enumerate(line_items):
        quantity = item.get("quantity")
        unit_price = item.get("unit_price")
        amount = item.get("amount")

        if quantity is not None and quantity < 0:
            errors.append({
                "field": f"line_items[{index}].quantity",
                "type": "invalid_value",
                "message": "Quantity cannot be negative."
            })

        if unit_price is not None and unit_price < 0:
            errors.append({
                "field": f"line_items[{index}].unit_price",
                "type": "invalid_value",
                "message": "Unit price cannot be negative."
            })

        if amount is not None and amount < 0:
            errors.append({
                "field": f"line_items[{index}].amount",
                "type": "invalid_value",
                "message": "Line item amount cannot be negative."
            })

        if (
            quantity is not None
            and unit_price is not None
            and amount is not None
        ):
            expected = round(quantity * unit_price, 2)

            if abs(expected - amount) > 0.02:
                errors.append({
                    "field": f"line_items[{index}].amount",
                    "type": "calculation_mismatch",
                    "message": "Quantity multiplied by unit price does not match amount."
                })

    return errors
