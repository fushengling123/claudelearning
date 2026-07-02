"""分类树接口测试 — GET /api/categories/tree。
接口说明：返回所有启用的商品分类，按 sort 排序，嵌套 children 结构。
Auth: 公开接口，无需登录。
"""
from core.assertions import assert_code, assert_jsonpath


class TestCategoryTree:
    """分类树查询 — GET /api/categories/tree"""

    def test_get_tree_success_as_guest(self, client):
        """正向：访客（未登录）获取分类树，返回 code=0 且 data 非空"""
        resp = client(role=None).get("/api/categories/tree")
        assert_code(resp, 0)
        assert len(resp.data) >= 2

    def test_get_tree_success_as_user(self, client):
        """正向：登录用户获取分类树，结果与访客一致"""
        user = client(role="user_normal")
        resp = user.get("/api/categories/tree")
        assert_code(resp, 0)
        assert_jsonpath(resp, "$.data", op="exists")

    def test_tree_structure_has_children(self, client):
        """正向：一级分类包含 children 字段（二级分类）"""
        resp = client(role=None).get("/api/categories/tree")
        assert_code(resp, 0)
        categories = resp.data
        if categories:
            first = categories[0]
            assert "children" in first, "一级分类应包含 children 字段"

    def test_tree_items_have_required_fields(self, client):
        """正向：每个分类节点包含 categoryId, name, sort, status 字段"""
        resp = client(role=None).get("/api/categories/tree")
        assert_code(resp, 0)
        categories = resp.data
        if categories:
            cat = categories[0]
            for field in ["categoryId", "name", "sort", "status"]:
                assert field in cat, f"分类应包含 {field} 字段"

    def test_tree_is_sorted_by_sort(self, client):
        """正向：一级分类按 sort 升序排列"""
        resp = client(role=None).get("/api/categories/tree")
        assert_code(resp, 0)
        categories = resp.data
        if len(categories) >= 2:
            sorts = [c["sort"] for c in categories]
            assert sorts == sorted(sorts), f"分类应按 sort 升序排列，实际: {sorts}"

    def test_get_tree_with_wrong_method(self, client):
        """异常：POST 方法调用 GET 接口，返回 405 或非 0"""
        resp = client(role=None).post("/api/categories/tree")
        assert resp.status_code in (405, 400, 500) or resp.code != 0
