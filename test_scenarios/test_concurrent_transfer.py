import httpx
import asyncio
import pandas as pd
from faker import Faker
import pytest

fake = Faker()

# Cấu hình test
API_URL = "https://dev-glowwallet-user.infaxia.io/transfer"
HEADERS = {"Authorization": "Bearer 19719|1G6Lmo4SHdSgLcWhMNrUVtaT4yLiQCIuZMqTLeGU"}
ACCOUNT_SOURCE = "binh3@yopmail.com"
CONCURRENT_REQUESTS = 50  # Số request đồng thời


async def transfer_money(client):
    payload = {
        "from_account": ACCOUNT_SOURCE,
        "to_account": fake.uuid4(),
        "amount": 1.0,
        "currency": "VND"
    }
    try:
        response = await client.post(API_URL, json=payload, headers=HEADERS)
        return response.json()
    except Exception as e:
        return {"error": str(e)}


async def verify_results(client):
    # 1. Kiểm tra số dư từ API mới
    balance_url = "https://b591a5e2ac17.ngrok-free.app/api/exchanges/balances"
    balance_res = await client.get(balance_url, headers=HEADERS)

    # 2. Kiểm tra lịch sử giao dịch từ API mới
    txn_url = "https://b591a5e2ac17.ngrok-free.app/api/transaction-history?page=1&per_page=5"
    txn_res = await client.get(txn_url, headers=HEADERS)

    return {
        "balance": balance_res.json(),
        "transactions": txn_res.json()
    }


async def main():
    async with httpx.AsyncClient(timeout=30) as client:
        # 1. Lấy số dư trước khi thực hiện giao dịch
        initial_balance_res = await client.get(
            "https://b591a5e2ac17.ngrok-free.app/api/exchanges/balances",
            headers=HEADERS
        )
        initial_balance = initial_balance_res.json()
        print("Initial balance:", initial_balance)

        # 2. Gửi các request giao dịch đồng thời
        tasks = [transfer_money(client) for _ in range(CONCURRENT_REQUESTS)]
        results = await asyncio.gather(*tasks)

        # 3. Kiểm tra số dư và lịch sử giao dịch sau khi các giao dịch hoàn tất
        verification_result = await verify_results(client)
        print("Balance after all transfers:", verification_result["balance"])
        print("Transactions:", verification_result["transactions"])

        # Chuyển đổi số dư của các loại tiền tệ thành kiểu float để so sánh
        usd_initial_balance = float(initial_balance['data'][0]['amount'])  # USD balance
        eur_initial_balance = float(initial_balance['data'][1]['amount'])  # EUR balance

        usd_final_balance = float(verification_result["balance"]['data'][0]['amount'])  # USD balance
        eur_final_balance = float(verification_result["balance"]['data'][1]['amount'])  # EUR balance

        # Kiểm tra sự thay đổi số dư, sử dụng round để đảm bảo so sánh chính xác
        assert round(usd_final_balance, 2) != round(usd_initial_balance,
                                                    2), f"USD Balance did not change. Initial: {usd_initial_balance}, Final: {usd_final_balance}"
        assert round(eur_final_balance, 2) != round(eur_initial_balance,
                                                    2), f"EUR Balance did not change. Initial: {eur_initial_balance}, Final: {eur_final_balance}"

        # Đảm bảo kết quả có tính nhất quán
        df = pd.DataFrame(results)
        df.to_csv("concurrency_test_results.csv", index=False)


# Tạo hàm test với async plugin
@pytest.mark.asyncio
async def test_concurrent_transfers():
    print("Starting concurrency test...")
    await main()


# Vẫn giữ phần chạy độc lập
if __name__ == "__main__":
    print("Running as standalone script...")
    asyncio.run(main())
