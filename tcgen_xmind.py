#!/usr/bin/env python3
"""TCGen XMind 辅助脚本 —— 将 JSON 测试用例输出为 .xmind 文件。
XMind 文件本质是 ZIP 包含 XML，直接生成，不依赖第三方库。
用法: python tcgen_xmind.py <input.json> <output.xmind>
"""

import json
import sys
import zipfile
import os
import uuid


def _esc(text: str) -> str:
    """XML 转义"""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _gen_id() -> str:
    return uuid.uuid4().hex[:24]


def _build_topic(title: str, topics: list = None, markers: list = None) -> str:
    """构建单个 topic XML 节点"""
    tid = _gen_id()
    xml = f'<topic id="{tid}">\n<title>{_esc(title)}</title>\n'
    if markers:
        for m in markers:
            xml += f'<marker-refs><marker-ref marker-id="{m}"/></marker-refs>\n'
    if topics:
        xml += '<children>\n<topics type="attached">\n'
        for t in topics:
            xml += t
        xml += '</topics>\n</children>\n'
    xml += '</topic>\n'
    return xml


def build_content_xml(data: dict) -> str:
    """构建 content.xml"""
    sheet_id = _gen_id()
    root_id = _gen_id()

    root_title = f"🎯 {data.get('module', '功能测试用例')}"
    root_children = []

    priority_markers = {
        "P0": "priority-1",
        "P1": "priority-2",
        "P2": "priority-3",
        "P3": "priority-4",
    }

    for cat in data.get("categories", []):
        cat_children = []
        for group in cat.get("groups", []):
            group_children = []
            for case in group.get("cases", []):
                case_children = []
                # 前置条件
                preconditions = case.get("preconditions", [])
                if preconditions:
                    case_children.append(_build_topic(f"前置条件: {'; '.join(preconditions)}"))
                # 步骤
                for i, step in enumerate(case.get("steps", []), 1):
                    case_children.append(_build_topic(f"步骤{i}: {step['action']} → {step['expected']}"))
                # 预期结果
                expected = case.get("expected_result", "")
                if expected:
                    case_children.append(_build_topic(f"预期结果: {expected}"))

                # 图标前缀
                type_icons = {"positive": "✅ ", "negative": "❌ ", "boundary": "🔲 ", "state": "🏷 "}
                icon = type_icons.get(case.get("type", ""), "")

                # 优先级标记
                markers = []
                pm = priority_markers.get(case.get("priority", ""))
                if pm:
                    markers.append(pm)

                case_title = f"{icon}{case['id']}: {case['title']}"
                group_children.append(_build_topic(case_title, case_children, markers))

            group_children.append(_build_topic(group["name"], group_children))
            cat_children.extend(group_children)

        root_children.append(_build_topic(cat["name"], cat_children))

    content = f"""<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<xmap-content xmlns="urn:xmind:xmap:xmlns:content:2.0" xmlns:fo="http://www.w3.org/1999/XSL/Format" xmlns:svg="http://www.w3.org/2000/svg" xmlns:xhtml="http://www.w3.org/1999/xhtml" xmlns:xlink="http://www.w3.org/1999/xlink" version="2.0">
<sheet id="{sheet_id}">
<title>{_esc(data.get('module', '测试用例'))}</title>
<topic id="{root_id}" structure-class="org.xmind.ui.map.unbalanced">
<title>{_esc(root_title)}</title>
<children>
<topics type="attached">
{''.join(root_children)}
</topics>
</children>
</topic>
</sheet>
</xmap-content>"""
    return content


def build_styles_xml() -> str:
    """构建 styles.xml"""
    return """<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<xmap-styles xmlns="urn:xmind:xmap:xmlns:style:2.0" version="2.0">
<styles>
<style id="priority-1" type="MARKER">
<marker-refs><marker-ref marker-id="priority-1"/></marker-refs>
</style>
<style id="priority-2" type="MARKER">
<marker-refs><marker-ref marker-id="priority-2"/></marker-refs>
</style>
<style id="priority-3" type="MARKER">
<marker-refs><marker-ref marker-id="priority-3"/></marker-refs>
</style>
<style id="priority-4" type="MARKER">
<marker-refs><marker-ref marker-id="priority-4"/></marker-refs>
</style>
</styles>
</xmap-styles>"""


def build_manifest_xml() -> str:
    """构建 META-INF/manifest.xml"""
    return """<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<manifest xmlns="urn:xmind:xmap:xmlns:manifest:1.0">
<file-entry full-path="content.xml" media-type="text/xml"/>
<file-entry full-path="styles.xml" media-type="text/xml"/>
</manifest>"""


def write_xmind(data: dict, output_path: str) -> str:
    """直接构建 ZIP 格式 XMind 文件"""
    content = build_content_xml(data)
    styles = build_styles_xml()
    manifest = build_manifest_xml()

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("content.xml", content.encode("utf-8"))
        zf.writestr("styles.xml", styles.encode("utf-8"))
        zf.writestr("META-INF/manifest.xml", manifest.encode("utf-8"))

    return output_path


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("用法: python tcgen_xmind.py <input.json> <output.xmind>")
        sys.exit(1)

    with open(sys.argv[1], "r", encoding="utf-8") as f:
        data = json.load(f)

    path = write_xmind(data, sys.argv[2])
    print(f"XMind 文件已生成: {path}")
    print(f"模块: {data.get('module', 'N/A')}")
    total = sum(
        len(g.get("cases", []))
        for c in data.get("categories", [])
        for g in c.get("groups", [])
    )
    print(f"用例总数: {total}")
