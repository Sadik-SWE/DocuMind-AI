
from pydantic import BaseModel, Field
from typing import Optional


class InvoiceLineItem(BaseModel):
    description: Optional[str] = None
    quantity: Optional[float] = None
    unit_price: Optional[float] = None
    amount: Optional[float] = None


class InvoiceData(BaseModel):
    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None

    supplier_name: Optional[str] = None
    customer_name: Optional[str] = None

    subtotal: Optional[float] = None
    tax: Optional[float] = None
    total: Optional[float] = None

    currency: Optional[str] = None

    line_items: list[InvoiceLineItem] = Field(
        default_factory=list
    )
from pydantic import BaseModel, Field
from typing import Optional


class InvoiceLineItem(BaseModel):
    description: Optional[str] = None
    quantity: Optional[float] = None
    unit_price: Optional[float] = None
    amount: Optional[float] = None


class InvoiceData(BaseModel):
    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None
    supplier_name: Optional[str] = None
    customer_name: Optional[str] = None
    subtotal: Optional[float] = None
    tax: Optional[float] = None
    total: Optional[float] = None
    currency: Optional[str] = None
    line_items: list[InvoiceLineItem] = Field(default_factory=list)


class InvoiceCorrectionRequest(InvoiceData):
    pass