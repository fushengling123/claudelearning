"""订单流程接口测试 — 创建订单、查看订单列表。"""
from core.assertions import assert_code


class TestOrder:
    """订单管理 — 需登录 + 关联购物车"""

    def test_create_order(self, client):
        """正向：将购物车商品转为订单，先加购再下单"""
        user = client(role="user_normal")
        user.post("/api/cart/items", json={"productId": 101, "quantity": 1})
        resp = user.post("/api/orders", json={
            "productIds": [101], "addressId": 1,
        })
        assert_code(resp, 0)

    def test_list_orders(self, client):
        """正向：已登录用户查询自己的订单列表"""
        user = client(role="user_normal")
        resp = user.get("/api/orders")
        assert_code(resp, 0)
