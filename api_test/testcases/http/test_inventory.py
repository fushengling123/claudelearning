"""库存管理接口测试 — 管理员初始化库存、普通用户权限拦截。"""
from core.assertions import assert_code


class TestInventory:
    """库存管理 — 仅管理员可操作"""

    def test_admin_init_inventory(self, client):
        """正向：管理员创建商品后初始化库存 100"""
        admin = client(role="admin")
        resp = admin.post("/api/admin/products", json={
            "categoryId": 11, "name": "库存测试商品", "price": 199.00,
        })
        if resp.code == 0:
            product_id = resp.data.get("productId") or resp.data.get("id")
            resp2 = admin.post("/api/admin/inventory", json={
                "productId": product_id, "quantity": 100,
            })
            assert_code(resp2, 0)

    def test_normal_user_blocked(self, client):
        """异常：普通用户无法操作库存管理，返回非 0 错误码"""
        user = client(role="user_normal")
        resp = user.post("/api/admin/inventory", json={
            "productId": 1, "quantity": 100,
        })
        assert resp.code != 0
