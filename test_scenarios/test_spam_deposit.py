# test_spam_deposit.py
import asyncio
import time
import csv
from typing import Any, Dict
import httpx
import pytest

# ======= CONFIG =======
URL = "https://dev-api.glow-ewallet.com/api/deposits/fiat"  # endpoint deposit
AUTH_TOKEN = "Bearer 19951|DAsuJeAG5bjkxUB0tohZIe7g2UjYbKn6LO1WUr7P"  # <-- Thay bằng token của bạn
ACCOUNT_SOURCE = "binh3@yopmail.com"  # nếu server cần
NUM_REQUESTS = 2000  # tổng request muốn gửi
CONCURRENCY = 2000   # số request chạy đồng thời (bạn có thể giảm nếu muốn)
TIMEOUT_SECONDS = 30
OUTPUT_CSV = "spam_deposit_results.csv"
# ======================

BASE_PAYLOAD = {
    "is_include_fee": False,
    "bank_type": "LOCAL",
    "currency": "USD",
    "amount": 2,
    "payment": "BANK_TRANSFER",
    "data_fee": {
        "currency": "USD",
        "minimum": "12",
        "percent": "2",
        "fixed_fee": "1",
        "method_active": "FIXED_FEE"
    }
}


async def do_deposit(client: httpx.AsyncClient, idx: int) -> Dict[str, Any]:
    payload = dict(BASE_PAYLOAD)
    # Nếu API cần đính kèm tài khoản nguồn trong body, bỏ comment dòng sau:
    # payload["from_account"] = ACCOUNT_SOURCE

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
    # Giới hạn kết nối bằng httpx.Limits
    limits = httpx.Limits(max_connections=CONCURRENCY, max_keepalive_connections=CONCURRENCY)
    headers = {
        "Authorization": AUTH_TOKEN,
        "Content-Type": "application/json",
    }
    timeout = httpx.Timeout(TIMEOUT_SECONDS)
    async with httpx.AsyncClient(limits=limits, timeout=timeout, headers=headers) as client:
        tasks = [asyncio.create_task(do_deposit(client, i + 1)) for i in range(NUM_REQUESTS)]
        results = await asyncio.gather(*tasks, return_exceptions=False)
        return results


def save_csv(rows, path=OUTPUT_CSV):
    keys = ["index", "status_code", "elapsed_ms", "body"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        for r in rows:
            b = r["body"]
            if not isinstance(b, str):
                try:
                    import json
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
    ok = sum(1 for r in results if r["status_code"] and 200 <= r["status_code"] < 300)
    fails = len(results) - ok
    print(f"Done in {elapsed:.2f}s - success: {ok}, failed: {fails}. Results saved to {OUTPUT_CSV}")
    return {"elapsed_s": elapsed, "success": ok, "failed": fails, "results": results}


# ---------- pytest test collected ----------
@pytest.mark.asyncio
async def test_spam_deposit():
    """
    Pytest will collect this test. It runs the spam test and asserts that at least
    one request succeeded. (Adjust assert to your expectations.)
    """
    print(" \n SẼ CÓ NHỮNG CON CHÓ PHẢI TRẢ GIÁ,\n VÀ ĐÓ LÀ NHỮNG CON CHÓ DÁM GIỠN MẶT VỚI T")
    if "PUT_YOUR_TOKEN_HERE" in AUTH_TOKEN:
        pytest.skip("AUTH_TOKEN not set - skip spam test")

    report = await main_async()

    assert report["success"] > 0, "No successful requests (all failed) - check token/payload/endpoint"


# ---------- standalone run ----------
if __name__ == "__main__":
    # chạy standalone nếu bạn muốn
    print(" Sẽ có những con chó phải trả giá, và đó những con chó dám giỡn mặt vs t")
    if "PUT_YOUR_TOKEN_HERE" in AUTH_TOKEN:
        print("Please set AUTH_TOKEN in the script before running.")
    else:
        asyncio.run(main_async())
