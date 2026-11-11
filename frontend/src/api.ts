import type {
  BatchPreviewResponse,
  DemoPackInfo,
  FulfillResult,
  MappingEntry,
  SandboxConfirmResponse,
} from "./types";

async function parseErrorMessage(resp: Response): Promise<string> {
  try {
    const data = await resp.json();
    if (typeof data?.detail === "string") return data.detail;
    if (typeof data?.message === "string") return data.message;
  } catch {
    // ignore json error
  }
  return `请求失败（HTTP ${resp.status}）`;
}

export async function fetchDemoPacks(): Promise<DemoPackInfo[]> {
  const resp = await fetch("/api/demos");
  if (!resp.ok) throw new Error(await parseErrorMessage(resp));
  return resp.json();
}

export async function loadDemoPack(packId: string): Promise<BatchPreviewResponse> {
  const resp = await fetch(`/api/batches/demo/${encodeURIComponent(packId)}`, {
    method: "POST",
  });
  if (!resp.ok) throw new Error(await parseErrorMessage(resp));
  return resp.json();
}

export async function uploadBatchFiles(params: {
  templateFile: File;
  tableFile: File;
  filenamePattern?: string;
  collisionPolicy: "auto_suffix" | "block";
}): Promise<BatchPreviewResponse> {
  const form = new FormData();
  form.append("template", params.templateFile);
  form.append("table", params.tableFile);
  form.append("collision_policy", params.collisionPolicy);
  if (params.filenamePattern?.trim()) {
    form.append("filename_pattern", params.filenamePattern.trim());
  }

  const resp = await fetch("/api/batches", {
    method: "POST",
    body: form,
  });
  if (!resp.ok) throw new Error(await parseErrorMessage(resp));
  return resp.json();
}

export async function fetchBatch(batchId: string): Promise<BatchPreviewResponse> {
  const resp = await fetch(`/api/batches/${encodeURIComponent(batchId)}`);
  if (!resp.ok) throw new Error(await parseErrorMessage(resp));
  return resp.json();
}

export async function updateBatchConfig(
  batchId: string,
  payload: {
    mappings: MappingEntry[];
    filename_pattern: string;
    collision_policy: "auto_suffix" | "block";
  }
): Promise<BatchPreviewResponse> {
  const resp = await fetch(`/api/batches/${encodeURIComponent(batchId)}/config`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!resp.ok) throw new Error(await parseErrorMessage(resp));
  return resp.json();
}

export async function requestSkillFulfill(params: {
  batchId: string;
  planType: "single_batch" | "monthly_pass";
  paymentProof?: string | null;
}): Promise<FulfillResult> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };
  if (params.paymentProof) {
    headers["X-Payment-Proof"] = params.paymentProof;
  }

  const resp = await fetch("/api/v1/skill/fulfill", {
    method: "POST",
    headers,
    body: JSON.stringify({
      batch_id: params.batchId,
      plan_type: params.planType,
      caller_agent: "web-console",
    }),
  });

  if (resp.status === 402) {
    const payload = await resp.json();
    return { kind: "402", payload };
  }
  if (!resp.ok) {
    throw new Error(await parseErrorMessage(resp));
  }
  const payload = await resp.json();
  return { kind: "200", payload };
}

export async function sandboxConfirmOrder(
  orderNo: string
): Promise<SandboxConfirmResponse> {
  const resp = await fetch(
    `/api/payments/orders/${encodeURIComponent(orderNo)}/sandbox-confirm`,
    { method: "POST" }
  );
  if (!resp.ok) throw new Error(await parseErrorMessage(resp));
  return resp.json();
}
