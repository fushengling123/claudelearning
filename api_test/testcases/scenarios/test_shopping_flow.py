"""端到端购物场景 — 覆盖访客浏览、管理员登录、用户加购下单全流程。"""
import pytest
from core.assertions import assert_code, assert_jsonpath


class TestShoppingFlow:
    """端到端业务场景 — 多接口串联验证"""

    @pytest.mark.p0
    @pytest.mark.smoke
    def test_browse_products_as_guest(self, client):
        """P0冒烟：访客浏览商品列表和分类树，无需登录"""
        anon = client(role=None)
        resp = anon.get("/api/products")
        assert_code(resp, 0)
        resp = anon.get("/api/categories/tree")
        assert_code(resp, 0)

    @pytest.mark.p0
    @pytest.mark.smoke
    def test_admin_login_and_view(self, client):
        """P0冒烟：管理员后门登录后获取个人信息，验证角色为 ADMIN"""
        admin = client(role="admin")
        resp = admin.get("/api/users/me")
        assert_code(resp, 0)
        assert_jsonpath(resp, "$.data.role", "ADMIN")

    @pytest.mark.p1
    def test_complete_shopping_flow(self, client):
        """P1：完整购物链路 — 访客浏览→用户登录→加购→查看购物车"""
        # 访客浏览商品
        anon = client(role=None)
        resp = anon.get("/api/products")
        assert_code(resp, 0)

        # 用户登录后获取信息
        user = client(role="user_normal")
        me = user.get("/api/users/me")
        assert_code(me, 0)

        # 将商品加入购物车
        resp = user.post("/api/cart/items", json={"productId": 101, "quantity": 1})
        assert_code(resp, 0)

        # 查看购物车确认商品已添加
        resp = user.get("/api/cart/items")
        assert_code(resp, 0)
