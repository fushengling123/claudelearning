"""飞书通知。"""
import httpx
from datetime import datetime


def send_flybook_report(
    webhook_url: str,
    total: int,
    passed: int,
    failed: int,
    duration_seconds: float,
    report_url: str = "",
):
    pass_rate = (passed / total * 100) if total > 0 else 0
    emoji = "✅" if failed == 0 else "❌"

    card = {
        "msg_type": "interactive",
        "card": {
            "header": {
                "title": {"tag": "plain_text", "content": f"{emoji} API 自动化测试报告"},
                "template": "red" if failed > 0 else "green",
            },
            "elements": [
                {"tag": "div", "text": {"tag": "lark_md", "content":
                    f"**时间：** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
                    f"**总计：** {total} 条\n"
                    f"**通过：** {passed} ✅\n"
                    f"**失败：** {failed} {'❌' if failed > 0 else ''}\n"
                    f"**通过率：** {pass_rate:.1f}%\n"
                    f"**耗时：** {duration_seconds:.1f}s"
                }},
            ],
        },
    }
    if report_url:
        card["card"]["elements"].append({
            "tag": "action",
            "actions": [{"tag": "button", "text": {"tag": "plain_text", "content": "查看报告"}, "url": report_url, "type": "default"}],
        })

    try:
        httpx.post(webhook_url, json=card, timeout=10)
    except Exception:
        pass
