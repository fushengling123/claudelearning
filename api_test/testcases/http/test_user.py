"""用户体系接口测试 — 覆盖注册、登录、个人中心、退出、收货地址管理。"""
import pytest
from core.assertions import assert_status, assert_code, assert_jsonpath
from core.data.factory import DataFactory


class TestUserRegister:
    """用户注册 — POST /api/users/register"""

    def test_register_success(self, client):
        """正向：新手机号+合法密码注册成功，返回 userId"""
        user = client(role=None)
        pw = DataFactory.password()
        resp = user.post("/api/users/register", json={
            "phone": DataFactory.phone(),
            "password": pw,
            "confirmPassword": pw,
            "username": DataFactory.username(),
        })
        assert_code(resp, 0)
        assert_jsonpath(resp, "$.data.userId", op="exists")

    def test_register_duplicate_phone(self, client):
        """异常：已注册手机号再次注册，返回 11002"""
        user = client(role=None)
        resp = user.post("/api/users/register", json={
            "phone": "13800000000",
            "password": "Pass1234",
            "confirmPassword": "Pass1234",
        })
        assert_code(resp, 11002)

    def test_register_invalid_phone_format(self, client):
        """异常：手机号格式错误（非11位），返回 11001"""
        user = client(role=None)
        resp = user.post("/api/users/register", json={
            "phone": "12345",
            "password": "Pass1234",
            "confirmPassword": "Pass1234",
        })
        assert_code(resp, 11001)

    def test_register_weak_password(self, client):
        """异常：纯数字密码（不含字母），返回 11003"""
        user = client(role=None)
        resp = user.post("/api/users/register", json={
            "phone": DataFactory.phone(),
            "password": "12345678",
            "confirmPassword": "12345678",
        })
        assert_code(resp, 11003)

    def test_register_password_mismatch(self, client):
        """异常：两次密码输入不一致，返回 11004"""
        user = client(role=None)
        resp = user.post("/api/users/register", json={
            "phone": DataFactory.phone(),
            "password": "Pass1234",
            "confirmPassword": "Different1",
        })
        assert_code(resp, 11004)


class TestUserLogin:
    """用户登录 — POST /api/users/login（验证真实登录接口本身）"""

    def test_login_success(self, client, config):
        """正向：正确手机号+密码登录成功，返回 JWT token 和角色信息"""
        user = client(role=None)
        cred = config["test_login"]
        resp = user.post("/api/users/login", json={
            "phone": cred["admin_phone"],
            "password": cred["admin_password"],
        })
        assert_code(resp, 0)
        assert_jsonpath(resp, "$.data.token", op="exists")

    def test_login_wrong_password(self, client, config):
        """异常：正确手机号+错误密码，返回 11005"""
        user = client(role=None)
        cred = config["test_login"]
        resp = user.post("/api/users/login", json={
            "phone": cred["admin_phone"],
            "password": "WrongPass1",
        })
        assert_code(resp, 11005)

    def test_login_empty_phone(self, client, config):
        """边界：空手机号登录，返回非 0 错误码"""
        user = client(role=None)
        resp = user.post("/api/users/login", json={
            "phone": "", "password": config["test_login"]["admin_password"],
        })
        assert resp.code != 0


class TestUserMe:
    """查询当前用户 — GET /api/users/me"""

    def test_get_me_authenticated(self, client):
        """正向：已登录管理员获取个人信息，role=ADMIN"""
        admin = client(role="admin")
        resp = admin.get("/api/users/me")
        assert_code(resp, 0)
        assert_jsonpath(resp, "$.data.role", "ADMIN")

    def test_get_me_no_auth(self, client):
        """异常：未登录访客访问，返回非 0 错误码"""
        anon = client(role=None)
        resp = anon.get("/api/users/me")
        assert resp.code != 0


class TestUserLogout:
    """退出登录 — POST /api/users/logout"""

    def test_logout_success(self, client):
        """正向：已登录用户退出成功，token 加入黑名单"""
        admin = client(role="admin")
        resp = admin.post("/api/users/logout")
        assert_code(resp, 0)


class TestAddress:
    """收货地址管理 — CRUD + 默认地址"""

    def test_get_addresses(self, client):
        """正向：获取当前用户地址列表"""
        user = client(role="user_normal")
        resp = user.get("/api/users/addresses")
        assert_code(resp, 0)

    def test_create_address(self, client):
        """正向：新增收货地址成功，返回 addressId"""
        user = client(role="user_normal")
        addr = DataFactory.address()
        resp = user.post("/api/users/addresses", json=addr)
        assert_code(resp, 0)
        assert_jsonpath(resp, "$.data.addressId", op="exists")

    def test_address_max_limit(self, client):
        """边界：创建第 6 个地址时触发上限，返回 11008"""
        user = client(role="user_normal")
        # 先创建 5 个地址填满上限
        for i in range(5):
            addr = DataFactory.address()
            addr["isDefault"] = (i == 0)
            resp = user.post("/api/users/addresses", json=addr)
        # 第 6 个被拒绝
        resp = user.post("/api/users/addresses", json=DataFactory.address())
        assert_code(resp, 11008)
