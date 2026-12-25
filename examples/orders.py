"""Makes the sample data of example.robot, about 1000 lines"""


def get_orders(count=10):
    names = ["Mechanical Keyboard", "USB-C Hub", "คีย์บอร์ดไร้สาย", "27-inch Monitor"]
    return {
        "requestId": f"REQ-DEMO-{count}",
        "status": {"code": 200, "message": "Success"},
        "data": {"orders": [{
            "orderId": f"ORD-2026-{n:06}",
            "customer": {
                "customerId": f"CUS-{n:05}",
                "profile": {"firstName": "Somchai", "email": f"customer{n}@example.com", "verified": n % 2 == 1},
                "address": {"province": "Bangkok", "postalCode": "10900"},
            },
            "status": ["PAID", "SHIPPED", "PENDING"][(n - 1) % 3],
            "items": [{
                "itemId": f"ITEM-{n:03}-{i}",
                "product": {"productId": f"PROD-{n * 10 + i:04}", "name": names[(n + i) % 4], "tags": ["new", "sale"]},
                "quantity": i,
                "price": 1290.5 * i,
                "discount": None,
            } for i in range(1, 7)],
        } for n in range(1, count + 1)]},
    }
