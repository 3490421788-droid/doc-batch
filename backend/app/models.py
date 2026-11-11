from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


LocationType = Literal[
    "body_paragraph",
    "table_cell",
    "nested_table_cell",
    "header",
    "footer",
    "textbox",
]


class PlaceholderLocation(BaseModel):
    location_type: LocationType
    placeholders: list[str]
    split_runs_detected: int
    snippet: str


class TemplateInspection(BaseModel):
    template_filename: str
    placeholders: list[str]
    occurrences_total: int
    split_runs_repaired: int
    locations_summary: dict[str, int]
    location_details: list[PlaceholderLocation]


class TableColumnProfile(BaseModel):
    name: str
    inferred_type: str
    non_empty_count: int
    sample_values: list[str]


class TableInspection(BaseModel):
    table_filename: str
    encoding: str
    header_row_index: int
    total_raw_rows: int
    data_row_count: int
    columns: list[TableColumnProfile]


class MappingEntry(BaseModel):
    placeholder: str
    source_column: str | None = None
    confidence: float = 0.0
    method: str = "unmapped"
    required: bool = True


class BatchConfigUpdate(BaseModel):
    mappings: list[MappingEntry]
    filename_pattern: str = "{序号:03d}_{姓名}"
    collision_policy: Literal["auto_suffix", "block"] = "auto_suffix"


class RenderedSnippet(BaseModel):
    location_type: str
    before: str
    after: str


class RowValidationResult(BaseModel):
    row_index: int
    raw_filename: str
    resolved_filename: str
    status: Literal["ok", "warning", "blocked"]
    issues: list[str] = Field(default_factory=list)
    collision_adjusted: bool = False
    sanitized_chars: bool = False
    rendered_snippets: list[RenderedSnippet] = Field(default_factory=list)


class ConservationLedger(BaseModel):
    total_input_rows: int
    deliverable_count: int
    blocked_count: int
    warning_count: int
    split_runs_repaired: int
    balanced: bool


class BatchPreviewResponse(BaseModel):
    batch_id: str
    created_at: str
    config_hash: str
    template: TemplateInspection
    table: TableInspection
    mappings: list[MappingEntry]
    filename_pattern: str
    collision_policy: Literal["auto_suffix", "block"]
    conservation: ConservationLedger
    rows: list[RowValidationResult]
    preview_docs: list[RowValidationResult]
    is_unlocked: bool = False
    unlocked_order_no: str | None = None
    unlocked_plan: str | None = None
    price_single_batch_fen: int
    price_monthly_pass_fen: int


class SkillFulfillRequest(BaseModel):
    batch_id: str
    plan_type: Literal["single_batch", "monthly_pass"] = "single_batch"
    caller_agent: str = "web-console"


class SkillPay402Response(BaseModel):
    code: str = "PAYMENT_REQUIRED"
    message: str
    order_no: str
    batch_id: str
    config_hash: str
    plan_type: str
    amount_fen: int
    amount_yuan: str
    currency: str = "CNY"
    provider: str
    short_code: str
    payment_short_link: str
    cashier_url: str
    payment_needed_header: str
    expires_at: str


class OrderStatusResponse(BaseModel):
    order_no: str
    batch_id: str
    config_hash: str
    plan_type: str
    amount_fen: int
    amount_yuan: str
    status: Literal["pending", "paid", "failed", "refunded"]
    provider: str
    short_code: str
    payment_short_link: str
    payment_proof: str | None = None
    paid_at: str | None = None
    trade_no: str | None = None
    download_url: str | None = None
