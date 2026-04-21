# test_spam_deposit_corporate.py
import asyncio
import time
import csv
from typing import Any, Dict
import httpx
import pytest
from collections import Counter

# ======= CONFIG =======
# chỉnh URL nếu khác
URL = "https://dev-api.glow-ewallet.com/api/corporate/deposit/fiat"  # <-- sửa nếu endpoint khác
AUTH_TOKEN = "Bearer 19951|DAsuJeAG5bjkxUB0tohZIe7g2UjYbKn6LO1WUr7P"  # <-- THAY TOKEN Ở ĐÂY
NUM_REQUESTS = 10000
CONCURRENCY = 10000
TIMEOUT_SECONDS = 60
OUTPUT_CSV = "spam_deposit_corporate_results.csv"
# ======================

# payload mẫu theo bạn cung cấp (sửa linked_user_id nếu muốn)
BASE_PAYLOAD = {
    "amount": 1,
    "currency": "JPY",
    "linked_user_id": "1eb6856b-5bf3-4a3d-acea-8f485567dd0d",
    "date": "2025-10-21",
    "memo": "1",
    # Nếu API cần thêm fields (ví dụ payment_type), thêm vào đây
}

# thêm header Origin/Referer nếu backend kiểm tra
COMMON_HEADERS = {
    "Authorization": AUTH_TOKEN,
    "Content-Type": "application/json",
    "Origin": "https://corporate-account-back-office-dev.infaxia.io",
    "Referer": "https://corporate-account-back-office-dev.infaxia.io/"
}


async def do_request(client: httpx.AsyncClient, idx: int) -> Dict[str, Any]:
    payload = dict(BASE_PAYLOAD)
    start = time.perf_counter()
    try:
        r = await client.post(URL, json=payload)
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        try:
            body = r.json()
        except Exception:
            body = r.text
        return {
            "index": idx,
            "status_code": r.status_code,
            "elapsed_ms": round(elapsed_ms, 2),
            "body": body
        }
    except Exception as e:
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        return {
            "index": idx,
            "status_code": None,
            "elapsed_ms": round(elapsed_ms, 2),
            "body": f"EXCEPTION: {str(e)}"
        }


async def worker_batch() -> list:
    limits = httpx.Limits(max_connections=CONCURRENCY, max_keepalive_connections=CONCURRENCY)
    timeout = httpx.Timeout(TIMEOUT_SECONDS)
    async with httpx.AsyncClient(limits=limits, timeout=timeout, headers=COMMON_HEADERS) as client:
        tasks = [asyncio.create_task(do_request(client, i + 1)) for i in range(NUM_REQUESTS)]
        results = await asyncio.gather(*tasks, return_exceptions=False)
        return results


def save_csv(rows, path=OUTPUT_CSV):
    keys = ["index", "status_code", "elapsed_ms", "body"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        import json
        for r in rows:
            b = r["body"]
            if not isinstance(b, str):
                try:
                    b = json.dumps(b, ensure_ascii=False)
                except Exception:
                    b = str(b)
            writer.writerow({
                "index": r["index"],
                "status_code": r["status_code"],
                "elapsed_ms": r["elapsed_ms"],
                "body": b
            })


async def main_async():
    print(f"Starting spam test: {NUM_REQUESTS} requests with concurrency {CONCURRENCY}")
    t0 = time.perf_counter()
    results = await worker_batch()
    t1 = time.perf_counter()
    elapsed = t1 - t0
    save_csv(results, OUTPUT_CSV)

    ok = 0
    success_detail = []
    for r in results:
        sc = r["status_code"]
        if sc and 200 <= sc < 300:
            # nếu API trả {"success": true, "data": {..., "status": "SUCCESS"}}
            b = r["body"]
            if isinstance(b, dict):
                if b.get("success") is True:
                    # optional: check returned data.status == "SUCCESS"
                    ok += 1
                    success_detail.append(b.get("data"))
            else:
                ok += 1

    fails = len(results) - ok
    codes = Counter(r["status_code"] for r in results)
    print("HTTP Status breakdown:", dict(codes))
    print("Sample responses (first 5):")
    for r in results[:5]:
        print(f"[{r['index']}] {r['status_code']} -> {r['body']}")
    print(f"\nDone in {elapsed:.2f}s - success: {ok}, failed: {fails}. Results saved to {OUTPUT_CSV}")
    return {"elapsed_s": elapsed, "success": ok, "failed": fails, "results": results}


# pytest test
@pytest.mark.asyncio
async def test_spam_deposit_corporate():
    print(" \n SẼ CÓ NHỮNG CON CHÓ PHẢI TRẢ GIÁ,\n VÀ ĐÓ LÀ NHỮNG CON CHÓ DÁM GIỠN MẶT VỚI T")
    if "PUT_YOUR_TOKEN_HERE" in AUTH_TOKEN or "PUT_YOUR_TOKEN_HERE" in COMMON_HEADERS.get("Authorization", ""):
        pytest.skip("AUTH_TOKEN not set - skip spam test")
    report = await main_async()
    # assert ít nhất 1 success — điều chỉnh theo kỳ vọng môi trường bạn test
    assert report["success"] > 0, "No successful requests (all failed) - check token/payload/endpoint"


if __name__ == "__main__":
    if "PUT_YOUR_TOKEN_HERE" in AUTH_TOKEN:
        print("Please set AUTH_TOKEN in the script before running.")
    else:
        asyncio.run(main_async())
