"""退款流程接口测试 — 管理员查看退款列表。"""
from core.assertions import assert_code


class TestRefund:
    """退款管理 — 管理员审核退款"""

    def test_view_refunds(self, client):
        """正向：管理员查看退款申请列表"""
        admin = client(role="admin")
        resp = admin.get("/api/admin/refunds")
        assert_code(resp, 0)
