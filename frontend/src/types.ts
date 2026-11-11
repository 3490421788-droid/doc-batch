export interface PlaceholderLocation {
  location_type:
    | "body_paragraph"
    | "table_cell"
    | "nested_table_cell"
    | "header"
    | "footer"
    | "textbox";
  placeholders: string[];
  split_runs_detected: number;
  snippet: string;
}

export interface TemplateInspection {
  template_filename: string;
  placeholders: string[];
  occurrences_total: number;
  split_runs_repaired: number;
  locations_summary: Record<string, number>;
  location_details: PlaceholderLocation[];
}

export interface TableColumnProfile {
  name: string;
  inferred_type: string;
  non_empty_count: number;
  sample_values: string[];
}

export interface TableInspection {
  table_filename: string;
  encoding: string;
  header_row_index: number;
  total_raw_rows: number;
  data_row_count: number;
  columns: TableColumnProfile[];
}

export interface MappingEntry {
  placeholder: string;
  source_column: string | null;
  confidence: number;
  method: string;
  required: boolean;
}

export interface RenderedSnippet {
  location_type: string;
  before: string;
  after: string;
}

export interface RowValidationResult {
  row_index: number;
  raw_filename: string;
  resolved_filename: string;
  status: "ok" | "warning" | "blocked";
  issues: string[];
  collision_adjusted: boolean;
  sanitized_chars: boolean;
  rendered_snippets: RenderedSnippet[];
}

export interface ConservationLedger {
  total_input_rows: number;
  deliverable_count: number;
  blocked_count: number;
  warning_count: number;
  split_runs_repaired: number;
  balanced: boolean;
}

export interface BatchPreviewResponse {
  batch_id: string;
  created_at: string;
  config_hash: string;
  template: TemplateInspection;
  table: TableInspection;
  mappings: MappingEntry[];
  filename_pattern: string;
  collision_policy: "auto_suffix" | "block";
  conservation: ConservationLedger;
  rows: RowValidationResult[];
  preview_docs: RowValidationResult[];
  is_unlocked: boolean;
  unlocked_order_no: string | null;
  unlocked_plan: string | null;
  price_single_batch_fen: number;
  price_monthly_pass_fen: number;
}

export interface DemoPackInfo {
  id: string;
  title: string;
  template_filename: string;
  table_filename: string;
}

export interface SkillPay402Payload {
  code: string;
  message: string;
  order_no: string;
  batch_id: string;
  config_hash: string;
  plan_type: string;
  amount_fen: number;
  amount_yuan: string;
  currency: string;
  provider: string;
  short_code: string;
  payment_short_link: string;
  cashier_url: string;
  payment_needed_header: string;
  expires_at: string;
}

export interface FulfillSuccessPayload {
  status: "fulfilled";
  order_no: string;
  batch_id: string;
  config_hash: string;
  plan_type: string;
  payment_proof: string | null;
  conservation: ConservationLedger;
  download_url: string;
}

export type FulfillResult =
  | { kind: "402"; payload: SkillPay402Payload }
  | { kind: "200"; payload: FulfillSuccessPayload };

export interface SandboxConfirmResponse {
  newly_paid: boolean;
  order_no: string;
  status: string;
  trade_no: string;
  payment_proof: string;
  download_url: string;
}
