from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

DEFAULT_API_URL = os.getenv("DOCBATCH_API_URL", "http://127.0.0.1:8010").rstrip("/")


def _encode_multipart(files: list[tuple[str, Path]], fields: dict[str, str]) -> tuple[bytes, str]:
    boundary = f"----DocBatchBoundary{uuid.uuid4().hex}"
    chunks: list[bytes] = []
    for key, value in fields.items():
        chunks.append(
            (
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="{key}"\r\n\r\n'
                f"{value}\r\n"
            ).encode("utf-8")
        )
    for field_name, path in files:
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        chunks.append(
            (
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="{field_name}"; filename="{path.name}"\r\n'
                f"Content-Type: {mime}\r\n\r\n"
            ).encode("utf-8")
        )
        chunks.append(path.read_bytes())
        chunks.append(b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


def cmd_inspect(args: argparse.Namespace) -> int:
    tpl_path = Path(args.template)
    tbl_path = Path(args.table)
    if not tpl_path.is_file() or not tbl_path.is_file():
        print(json.dumps({"error": "模板或数据文件不存在"}, ensure_ascii=False), file=sys.stderr)
        return 1

    fields: dict[str, str] = {"collision_policy": args.collision_policy}
    if args.pattern:
        fields["filename_pattern"] = args.pattern

    body, content_type = _encode_multipart(
        [("template", tpl_path), ("table", tbl_path)], fields
    )
    req = urllib.request.Request(
        f"{args.api_url}/api/batches",
        data=body,
        headers={"Content-Type": content_type},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        print(err.read().decode("utf-8", errors="replace"), file=sys.stderr)
        return 1

    summary = {
        "batch_id": data["batch_id"],
        "config_hash": data["config_hash"],
        "placeholders": data["template"]["placeholders"],
        "split_runs_repaired": data["template"]["split_runs_repaired"],
        "filename_pattern": data["filename_pattern"],
        "conservation": data["conservation"],
        "sample_filenames": [r["resolved_filename"] for r in data["rows"][:5]],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def cmd_fulfill(args: argparse.Namespace) -> int:
    payload = json.dumps(
        {
            "batch_id": args.batch_id,
            "plan_type": args.plan,
            "caller_agent": args.agent,
        }
    ).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/zip",
    }
    if args.proof:
        headers["X-Payment-Proof"] = args.proof

    req = urllib.request.Request(
        f"{args.api_url}/api/v1/skill/fulfill",
        data=payload,
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            zip_bytes = resp.read()
            out_dir = Path(args.out)
            out_dir.mkdir(parents=True, exist_ok=True)
            out_zip = out_dir / f"DocBatch_{args.batch_id}.zip"
            out_zip.write_bytes(zip_bytes)
            print(
                json.dumps(
                    {
                        "status": "fulfilled",
                        "batch_id": args.batch_id,
                        "order_no": resp.headers.get("X-Fulfilled-Order"),
                        "saved_zip": str(out_zip.resolve()),
                        "size_bytes": len(zip_bytes),
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0
    except urllib.error.HTTPError as err:
        raw_err = err.read().decode("utf-8", errors="replace")
        if err.code == 402:
            body = json.loads(raw_err)
            payment_needed = err.headers.get("Payment-Needed", "")
            decoded_bill = None
            if payment_needed:
                pad = "=" * (-len(payment_needed) % 4)
                decoded_bill = json.loads(
                    base64.urlsafe_b64decode(payment_needed + pad).decode("utf-8")
                )
            print(
                json.dumps(
                    {
                        "http_status": 402,
                        "payment_required": True,
                        "order_no": body["order_no"],
                        "amount_yuan": body["amount_yuan"],
                        "payment_short_link": body["payment_short_link"],
                        "cashier_url": body["cashier_url"],
                        "payment_needed_decoded": decoded_bill,
                        "next_step": "请用户通过上述链接完成支付后，使用 poll 查询凭证并携带 --proof 重试 fulfill",
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 2
        print(raw_err, file=sys.stderr)
        return 1


def cmd_poll(args: argparse.Namespace) -> int:
    req = urllib.request.Request(
        f"{args.api_url}/api/payments/orders/{args.order_no}",
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        print(err.read().decode("utf-8", errors="replace"), file=sys.stderr)
        return 1
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="名书 · DocBatch Skill Pay 客户端")
    parser.add_argument("--api-url", default=DEFAULT_API_URL)
    sub = parser.add_subparsers(dest="command", required=True)

    p_inspect = sub.add_parser("inspect", help="上传模板与花名册获取免费诊断")
    p_inspect.add_argument("--template", required=True)
    p_inspect.add_argument("--table", required=True)
    p_inspect.add_argument("--pattern", default=None)
    p_inspect.add_argument(
        "--collision-policy", default="auto_suffix", choices=["auto_suffix", "block"]
    )
    p_inspect.set_defaults(func=cmd_inspect)

    p_fulfill = sub.add_parser("fulfill", help="触发 Skill Pay 402 履约并下载交付 ZIP")
    p_fulfill.add_argument("--batch-id", required=True)
    p_fulfill.add_argument(
        "--plan", default="single_batch", choices=["single_batch", "monthly_pass"]
    )
    p_fulfill.add_argument("--proof", default=None)
    p_fulfill.add_argument("--agent", default="cli-skill-agent")
    p_fulfill.add_argument("--out", default="./docbatch_output")
    p_fulfill.set_defaults(func=cmd_fulfill)

    p_poll = sub.add_parser("poll", help="查询订单状态与 Payment-Proof 凭证")
    p_poll.add_argument("--order-no", required=True)
    p_poll.set_defaults(func=cmd_poll)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
