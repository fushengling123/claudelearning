"""购物车接口测试 — 加购、查看、未登录拦截。"""
from core.assertions import assert_code


class TestCart:
    """购物车 — 纯 Redis 实现，需登录认证"""

    def test_add_to_cart(self, client):
        """正向：已登录用户将商品加入购物车"""
        user = client(role="user_normal")
        resp = user.post("/api/cart/items", json={
            "productId": 102, "quantity": 2,
        })
        assert_code(resp, 0)

    def test_view_cart(self, client):
        """正向：已登录用户查看购物车列表"""
        user = client(role="user_normal")
        resp = user.get("/api/cart/items")
        assert_code(resp, 0)

    def test_add_to_cart_no_auth(self, client):
        """异常：未登录访客加购被拦截，返回非 0 错误码"""
        resp = client(role=None).post("/api/cart/items", json={
            "productId": 101, "quantity": 1,
        })
        assert resp.code != 0
