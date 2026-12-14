"""Request and response shapes (Pydantic)."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Category = Literal["food", "transport", "housing", "health", "fun", "other"]

# Money uses Decimal in the API and whole cents in the database,
# so 0.1 + 0.2 style float errors can never appear in totals.
Money = Decimal


class ExpenseIn(BaseModel):
    """Body of POST /expenses."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    title: str = Field(min_length=1, max_length=120)
    amount: Money = Field(gt=0, max_digits=12, decimal_places=2)
    category: Category = "other"
    spent_on: date
    note: str | None = Field(default=None, max_length=500)


class ExpensePatch(BaseModel):
    """Body of PATCH /expenses/{id}: send only the fields you want to change."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=120)
    amount: Money | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    category: Category | None = None
    spent_on: date | None = None
    note: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def _no_null_for_required(self) -> "ExpensePatch":
        # Only `note` may be cleared with null; other fields cannot be empty.
        for name in self.model_fields_set - {"note"}:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        if not self.model_fields_set:
            raise ValueError("Send at least one field to change")
        return self


class ExpenseOut(BaseModel):
    """What the API returns for one expense."""

    id: int
    title: str
    amount: Money
    category: Category
    spent_on: date
    note: str | None


class CategoryTotal(BaseModel):
    category: Category
    count: int
    total: Money


class Summary(BaseModel):
    grand_total: Money
    by_category: list[CategoryTotal]
