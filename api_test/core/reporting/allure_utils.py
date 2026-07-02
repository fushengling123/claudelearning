"""Allure 报告增强。"""
import allure


def attach_curl(client):
    if hasattr(client, "curl_command") and client.curl_command:
        allure.attach(
            client.curl_command,
            name="curl 复现命令",
            attachment_type=allure.attachment_type.TEXT,
        )


def attach_sql(sql: str, params: dict = None):
    content = sql
    if params:
        content += f"\n-- params: {params}"
    allure.attach(
        content,
        name="SQL 查询",
        attachment_type=allure.attachment_type.TEXT,
    )


def attach_redis(key: str, value: str):
    allure.attach(
        f"GET {key}\n→ {value}",
        name="Redis 查询",
        attachment_type=allure.attachment_type.TEXT,
    )
