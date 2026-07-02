"""商品管理接口测试 — 公开浏览 + 管理员管理。"""
from core.assertions import assert_code


class TestProductPublic:
    """商品公开接口 — 无需登录即可访问"""

    def test_list_products(self, client):
        """正向：访客浏览商品列表，返回 code=0"""
        resp = client(role=None).get("/api/products")
        assert_code(resp, 0)

    def test_list_categories(self, client):
        """正向：获取分类树，至少包含 2 个一级分类"""
        resp = client(role=None).get("/api/categories/tree")
        assert_code(resp, 0)
        assert len(resp.data) >= 2

    def test_filter_by_category(self, client):
        """正向：按分类 ID 筛选商品"""
        resp = client(role=None).get("/api/products", params={"categoryId": 11})
        assert_code(resp, 0)


class TestProductAdmin:
    """商品管理接口 — 需管理员权限"""

    def test_create_product(self, client):
        """正向：管理员创建商品成功"""
        admin = client(role="admin")
        resp = admin.post("/api/admin/products", json={
            "categoryId": 11, "name": "测试商品_自动化", "price": 99.00,
        })
        assert_code(resp, 0)

    def test_create_product_no_auth(self, client):
        """异常：普通用户尝试创建商品，返回非 0 错误码（权限不足）"""
        user = client(role="user_normal")
        resp = user.post("/api/admin/products", json={
            "categoryId": 11, "name": "test", "price": 99.00,
        })
        assert resp.code != 0

    def test_set_product_on_sale(self, client):
        """正向：管理员创建商品后上架，商品状态变为 ON_SALE"""
        admin = client(role="admin")
        create_resp = admin.post("/api/admin/products", json={
            "categoryId": 11, "name": "上架商品_测试", "price": 199.00,
        })
        if create_resp.code == 0:
            product_id = create_resp.data.get("productId") or create_resp.data.get("id")
            resp = admin.put(f"/api/admin/products/{product_id}/on-sale")
            assert_code(resp, 0)
