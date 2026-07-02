"""退款业务场景 — 管理员查看退款列表。"""
import pytest
from core.assertions import assert_code


class TestRefundFlow:
    """退款流程 — 管理员审核场景"""

    @pytest.mark.p1
    def test_admin_views_refunds(self, client):
        """P1：管理员查看退款申请列表，验证接口可正常访问"""
        admin = client(role="admin")
        resp = admin.get("/api/admin/refunds")
        assert_code(resp, 0)
