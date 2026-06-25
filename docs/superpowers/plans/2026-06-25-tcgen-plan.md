# TCGen Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a test case generator (tcgen) — Python core library + Claude Code Skill — that reads PRD/TRD docs, extracts features & APIs, generates structured test cases, and outputs XMind mind-map files.

**Architecture:** Python package `tcgen` with three layers: parsers (docs → unified Markdown), analyzers (Markdown → FeaturePoints/ApiEndpoints → Scenarios), generators (Scenarios → TestCases → .xmind). Claude Code Skill wraps the Python CLI with interactive Q&A and iteration. Code is read only for validation (flagging spec/code mismatches), never to drive test generation.

**Tech Stack:** Python 3.11+, click (CLI), python-docx + PyPDF2 (document parsing), xmind (mind-map output), pytest (testing). Skill layer: plain .md file in `.claude/skills/`.

## Global Constraints

- Python ≥ 3.11
- XMind output format must be `.xmind` (native format, not free-mind XML)
- Code is read only for validation — MUST NOT drive test case generation
- All document parsers MUST output unified Markdown intermediate format
- Test case IDs MUST follow `TC_{module}_{seq}` pattern
- Priorities: P0 (core path), P1 (important), P2 (normal), P3 (edge)
- Single run (standard PRD+TRD) MUST complete ≤ 3 minutes

---

### Task 1: Project scaffold and data models

**Files:**
- Create: `tcgen/pyproject.toml`
- Create: `tcgen/__init__.py`
- Create: `tcgen/models/__init__.py`
- Create: `tcgen/models/enums.py`
- Create: `tcgen/models/feature.py`
- Create: `tcgen/models/api_spec.py`
- Create: `tcgen/models/test_case.py`

**Interfaces:**
- Produces: `Priority`, `CaseType`, `ResultType` enums; `FeaturePoint`, `BusinessRule`, `ApiEndpoint`, `Parameter`, `StateTransition`, `TestScenario`, `TestCase`, `TestStep`, `ValidationReport` dataclasses

- [ ] **Step 1: Create project directory and pyproject.toml**

```bash
mkdir -p tcgen/tcgen/models tcgen/tcgen/parsers tcgen/tcgen/analyzer tcgen/tcgen/generator/templates tcgen/tests
```

Write `tcgen/pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=68.0"]
build-backend = "setuptools.backends._legacy:_Backend"

[project]
name = "tcgen"
version = "1.0.0"
description = "Test case generator from PRD/TRD documents"
requires-python = ">=3.11"
dependencies = [
    "click>=8.1",
    "python-docx>=1.1",
    "PyPDF2>=3.0",
    "xmind>=1.2.0",
    "requests>=2.31",
]
[project.scripts]
tcgen = "tcgen.cli:main"

[tool.setuptools]
package-dir = {"" = "."}
packages = ["tcgen", "tcgen.models", "tcgen.parsers", "tcgen.analyzer", "tcgen.generator"]

[tool.pytest.ini_options]
testpaths = ["tests"]
```

- [ ] **Step 2: Write enums.py**

Write `tcgen/tcgen/models/enums.py`:

```python
from enum import Enum


class Priority(Enum):
    P0 = "P0"  # core business path — system unusable if broken
    P1 = "P1"  # important feature — major impact if broken
    P2 = "P2"  # normal path — limited impact
    P3 = "P3"  # edge case — cosmetic or rare


class CaseType(Enum):
    POSITIVE = "positive"    # happy path — expected input, expected output
    NEGATIVE = "negative"    # invalid input — error handling
    BOUNDARY = "boundary"    # edge values — empty, max, min, overflow
    STATE = "state"          # state-machine transition test


class ResultType(Enum):
    SUCCESS = "success"
    FAILURE = "failure"
```

- [ ] **Step 3: Write feature.py**

Write `tcgen/tcgen/models/feature.py`:

```python
from dataclasses import dataclass, field
from tcgen.models.enums import Priority


@dataclass
class BusinessRule:
    description: str
    conditions: list[str] = field(default_factory=list)


@dataclass
class FeaturePoint:
    id: str
    name: str
    description: str
    rules: list[BusinessRule] = field(default_factory=list)
    priority: Priority = Priority.P2
    source_section: str = ""  # which heading in the PRD this came from
```

- [ ] **Step 4: Write api_spec.py**

Write `tcgen/tcgen/models/api_spec.py`:

```python
from dataclasses import dataclass, field


@dataclass
class Parameter:
    name: str
    type: str             # string, number, boolean, object, array
    required: bool = False
    location: str = "body"  # query, path, body, header
    description: str = ""
    constraints: dict = field(default_factory=dict)
    # constraints examples: {"min_length": 1, "max_length": 50, "enum": ["A","B"]}


@dataclass
class StateTransition:
    from_status: str
    to_status: str
    trigger: str          # the action that causes this transition
    is_legal: bool = True


@dataclass
class ApiEndpoint:
    path: str             # e.g. "/api/users/login"
    method: str           # GET, POST, PUT, DELETE
    summary: str
    parameters: list[Parameter] = field(default_factory=list)
    request_body: dict | None = None  # JSON Schema-like structure
    responses: dict = field(default_factory=dict)  # status_code -> description
    state_transitions: list[StateTransition] = field(default_factory=list)
    requires_auth: bool = True
    requires_admin: bool = False
    source_section: str = ""  # which heading in the TRD this came from
```

- [ ] **Step 5: Write test_case.py**

Write `tcgen/tcgen/models/test_case.py`:

```python
from dataclasses import dataclass, field
from tcgen.models.enums import Priority, CaseType


@dataclass
class TestStep:
    step_number: int
    action: str           # what the tester does
    expected: str         # what the system should do in response


@dataclass
class TestCase:
    id: str               # TC_{module}_{seq}, e.g. TC_LOGIN_001
    title: str
    priority: Priority
    case_type: CaseType
    preconditions: list[str] = field(default_factory=list)
    steps: list[TestStep] = field(default_factory=list)
    expected_result: str = ""
    api_endpoint: str | None = None  # linked API, null for E2E scenarios


@dataclass
class TestScenario:
    id: str
    name: str
    description: str
    test_cases: list[TestCase] = field(default_factory=list)
    category: str = ""    # "api_test", "e2e_scenario", "edge_case"


@dataclass
class ValidationReport:
    """Output of code_validator — differences between spec and code."""
    missing_in_code: list[str] = field(default_factory=list)
    # APIs/features in spec but NOT found in code
    missing_in_spec: list[str] = field(default_factory=list)
    # APIs/features found in code but NOT described in spec
    warnings: list[str] = field(default_factory=list)
    # other issues (e.g. parameter mismatch)
```

- [ ] **Step 6: Write models/__init__.py**

Write `tcgen/tcgen/models/__init__.py`:

```python
from tcgen.models.enums import Priority, CaseType, ResultType
from tcgen.models.feature import FeaturePoint, BusinessRule
from tcgen.models.api_spec import ApiEndpoint, Parameter, StateTransition
from tcgen.models.test_case import TestScenario, TestCase, TestStep, ValidationReport

__all__ = [
    "Priority", "CaseType", "ResultType",
    "FeaturePoint", "BusinessRule",
    "ApiEndpoint", "Parameter", "StateTransition",
    "TestScenario", "TestCase", "TestStep",
    "ValidationReport",
]
```

- [ ] **Step 7: Smoke-test the models**

```bash
cd tcgen && python -c "from tcgen.models import Priority, FeaturePoint, ApiEndpoint, TestScenario, TestCase, TestStep; print('Models OK')"
```

Expected: `Models OK`

- [ ] **Step 8: Commit**

```bash
git add tcgen/
git commit -m "feat(tcgen): project scaffold and data models"
```

---

### Task 2: BaseParser and MarkdownParser

**Files:**
- Create: `tcgen/tcgen/parsers/__init__.py`
- Create: `tcgen/tcgen/parsers/base.py`
- Create: `tcgen/tcgen/parsers/markdown.py`
- Create: `tcgen/tests/test_markdown_parser.py`

**Interfaces:**
- Produces: `BaseParser` ABC with `parse(source) -> str` and `can_handle(source) -> bool`; `MarkdownParser` implementation

- [ ] **Step 1: Write BaseParser ABC**

Write `tcgen/tcgen/parsers/base.py`:

```python
from abc import ABC, abstractmethod


class BaseParser(ABC):
    """Abstract parser — all parsers convert input to unified Markdown."""

    @abstractmethod
    def parse(self, source: str) -> str:
        """Convert source to unified Markdown string.

        Args:
            source: A file path, URL, or raw text content.

        Returns:
            Unified Markdown string.
        """
        ...

    @abstractmethod
    def can_handle(self, source: str) -> bool:
        """Return True if this parser can handle the given source.

        Args:
            source: A file path, URL, or raw text content.

        Returns:
            True if this parser should be used for this source.
        """
        ...
```

- [ ] **Step 2: Write MarkdownParser**

Write `tcgen/tcgen/parsers/markdown.py`:

```python
import os
from tcgen.parsers.base import BaseParser


class MarkdownParser(BaseParser):
    """Parser for .md files and raw Markdown text."""

    def parse(self, source: str) -> str:
        if os.path.isfile(source):
            with open(source, "r", encoding="utf-8") as f:
                return f.read()
        # Treat as raw markdown text
        return source

    def can_handle(self, source: str) -> bool:
        return source.endswith(".md") or source.startswith("#") or source.startswith("---")
```

- [ ] **Step 3: Write parsers/__init__.py**

Write `tcgen/tcgen/parsers/__init__.py`:

```python
from tcgen.parsers.base import BaseParser
from tcgen.parsers.markdown import MarkdownParser

__all__ = ["BaseParser", "MarkdownParser"]
```

- [ ] **Step 4: Write test**

Write `tcgen/tests/test_markdown_parser.py`:

```python
from tcgen.parsers.markdown import MarkdownParser


class TestMarkdownParser:
    def test_parse_file(self, tmp_path):
        p = tmp_path / "test.md"
        p.write_text("# Title\n\ncontent", encoding="utf-8")
        parser = MarkdownParser()
        result = parser.parse(str(p))
        assert result == "# Title\n\ncontent"

    def test_parse_raw_text(self):
        parser = MarkdownParser()
        result = parser.parse("# Hello\nworld")
        assert result == "# Hello\nworld"

    def test_can_handle_md_file(self):
        parser = MarkdownParser()
        assert parser.can_handle("doc.md") is True

    def test_can_handle_markdown_text(self):
        parser = MarkdownParser()
        assert parser.can_handle("# heading") is True

    def test_cannot_handle_docx(self):
        parser = MarkdownParser()
        assert parser.can_handle("doc.docx") is False
```

- [ ] **Step 5: Run tests**

```bash
cd tcgen && python -m pytest tests/test_markdown_parser.py -v
```

Expected: 5 passed

- [ ] **Step 6: Commit**

```bash
git add tcgen/
git commit -m "feat(tcgen): BaseParser ABC and MarkdownParser"
```

---

### Task 3: DocxParser and Merger

**Files:**
- Create: `tcgen/tcgen/parsers/docx_parser.py`
- Create: `tcgen/tcgen/parsers/merger.py`
- Create: `tcgen/tests/test_docx_parser.py`
- Modify: `tcgen/tcgen/parsers/__init__.py`

**Interfaces:**
- Consumes: `BaseParser` from Task 2
- Produces: `DocxParser(source) -> str`, `merge_documents(docs: list[str]) -> str`

- [ ] **Step 1: Write DocxParser**

Write `tcgen/tcgen/parsers/docx_parser.py`:

```python
import os
from tcgen.parsers.base import BaseParser


class DocxParser(BaseParser):
    """Parser for .docx (Word) files. Converts to Markdown."""

    def parse(self, source: str) -> str:
        from docx import Document

        if not os.path.isfile(source):
            raise FileNotFoundError(f"File not found: {source}")

        doc = Document(source)
        lines: list[str] = []

        for para in doc.paragraphs:
            text = para.text.strip()
            if not text:
                lines.append("")
                continue

            style = para.style.name if para.style else ""
            if "Heading 1" in style or "heading 1" in style:
                lines.append(f"# {text}")
            elif "Heading 2" in style or "heading 2" in style:
                lines.append(f"## {text}")
            elif "Heading 3" in style or "heading 3" in style:
                lines.append(f"### {text}")
            elif "Heading 4" in style or "heading 4" in style:
                lines.append(f"#### {text}")
            else:
                lines.append(text)

        # Convert tables
        for table in doc.tables:
            lines.append("")
            header_cells = [cell.text.strip() for cell in table.rows[0].cells]
            lines.append("| " + " | ".join(header_cells) + " |")
            lines.append("| " + " | ".join(["---"] * len(header_cells)) + " |")
            for row in table.rows[1:]:
                cells = [cell.text.strip() for cell in row.cells]
                lines.append("| " + " | ".join(cells) + " |")
            lines.append("")

        return "\n".join(lines)

    def can_handle(self, source: str) -> bool:
        return source.endswith(".docx")
```

- [ ] **Step 2: Write Merger**

Write `tcgen/tcgen/parsers/merger.py`:

```python
def merge_documents(docs: list[str], titles: list[str] | None = None) -> str:
    """Merge multiple Markdown documents into one, with section headers.

    Args:
        docs: List of Markdown strings.
        titles: Optional labels for each doc (e.g. "PRD", "TRD").
                If None, no extra headers are added.

    Returns:
        Single merged Markdown string.
    """
    parts: list[str] = []
    for i, doc in enumerate(docs):
        if titles and i < len(titles):
            parts.append(f"\n\n## {titles[i]}\n\n")
        parts.append(doc.strip())
    return "\n\n".join(parts)
```

- [ ] **Step 3: Update parsers/__init__.py**

```python
from tcgen.parsers.base import BaseParser
from tcgen.parsers.markdown import MarkdownParser
from tcgen.parsers.docx_parser import DocxParser
from tcgen.parsers.merger import merge_documents

__all__ = ["BaseParser", "MarkdownParser", "DocxParser", "merge_documents"]
```

- [ ] **Step 4: Write DocxParser test**

Write `tcgen/tests/test_docx_parser.py`:

```python
import pytest
from tcgen.parsers.docx_parser import DocxParser


class TestDocxParser:
    def test_can_handle_docx(self):
        parser = DocxParser()
        assert parser.can_handle("spec.docx") is True

    def test_cannot_handle_md(self):
        parser = DocxParser()
        assert parser.can_handle("spec.md") is False

    def test_file_not_found(self):
        parser = DocxParser()
        with pytest.raises(FileNotFoundError):
            parser.parse("nonexistent.docx")

    def test_parse_simple_docx(self, tmp_path):
        """Create a minimal .docx and verify structure extraction."""
        from docx import Document
        p = tmp_path / "test.docx"
        doc = Document()
        doc.add_heading("Login Feature", level=1)
        doc.add_paragraph("Users can log in with phone and password.")
        doc.add_heading("API", level=2)
        doc.add_paragraph("POST /api/users/login")
        doc.save(str(p))

        parser = DocxParser()
        result = parser.parse(str(p))
        assert "# Login Feature" in result
        assert "Users can log in" in result
        assert "## API" in result
        assert "POST /api/users/login" in result

    def test_parse_docx_with_table(self, tmp_path):
        from docx import Document
        p = tmp_path / "test_table.docx"
        doc = Document()
        doc.add_heading("Parameters", level=2)
        table = doc.add_table(rows=3, cols=3)
        table.rows[0].cells[0].text = "Name"
        table.rows[0].cells[1].text = "Type"
        table.rows[0].cells[2].text = "Required"
        table.rows[1].cells[0].text = "phone"
        table.rows[1].cells[1].text = "string"
        table.rows[1].cells[2].text = "Yes"
        table.rows[2].cells[0].text = "password"
        table.rows[2].cells[1].text = "string"
        table.rows[2].cells[2].text = "Yes"
        doc.save(str(p))

        parser = DocxParser()
        result = parser.parse(str(p))
        assert "| Name | Type | Required |" in result
        assert "| phone | string | Yes |" in result
```

- [ ] **Step 5: Run tests**

```bash
cd tcgen && python -m pytest tests/test_docx_parser.py -v
```

Expected: 5 passed

- [ ] **Step 6: Commit**

```bash
git add tcgen/
git commit -m "feat(tcgen): DocxParser and document merger"
```

---

### Task 4: Feishu and Yuque parsers

**Files:**
- Create: `tcgen/tcgen/parsers/feishu.py`
- Create: `tcgen/tcgen/parsers/yuque.py`
- Create: `tcgen/tests/test_feishu_parser.py`
- Modify: `tcgen/tcgen/parsers/__init__.py`

**Interfaces:**
- Consumes: `BaseParser` from Task 2
- Produces: `FeishuParser(source) -> str`, `YuqueParser(source) -> str`

- [ ] **Step 1: Write FeishuParser**

Write `tcgen/tcgen/parsers/feishu.py`:

```python
import re
from tcgen.parsers.base import BaseParser


class FeishuParser(BaseParser):
    """Parser for Feishu (Lark) wiki documents.
    Expects source to be the wiki page URL.
    Uses requests to fetch the page content.
    """

    FEISHU_WIKI_PATTERN = re.compile(
        r"https?://[\w.-]+\.feishu\.cn/wiki/\w+"
    )

    def parse(self, source: str) -> str:
        import requests

        resp = requests.get(
            source,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=30,
        )
        resp.raise_for_status()

        html = resp.text
        return self._html_to_markdown(html)

    def can_handle(self, source: str) -> bool:
        return bool(self.FEISHU_WIKI_PATTERN.search(source))

    def _html_to_markdown(self, html: str) -> str:
        """Convert Feishu page HTML to Markdown.
        Attempts to use markdownify if available; falls back to basic extraction.
        """
        try:
            from markdownify import markdownify
            return markdownify(html, heading_style="ATX")
        except ImportError:
            return self._basic_html_extract(html)

    def _basic_html_extract(self, html: str) -> str:
        """Fallback: strip tags, preserve headings and paragraphs."""
        import re
        # Convert heading tags
        for level in range(1, 7):
            pattern = rf"<h{level}[^>]*>(.*?)</h{level}>"
            replacement = "#" * level + r" \1\n\n"
            html = re.sub(pattern, replacement, html, flags=re.DOTALL | re.IGNORECASE)
        # Convert paragraphs
        html = re.sub(r"<p[^>]*>(.*?)</p>", r"\1\n\n", html, flags=re.DOTALL | re.IGNORECASE)
        # Convert line breaks
        html = re.sub(r"<br\s*/?>", "\n", html, flags=re.IGNORECASE)
        # Remove remaining tags
        html = re.sub(r"<[^>]+>", "", html)
        # Decode common entities
        html = html.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
        html = html.replace("&quot;", '"').replace("&#39;", "'")
        # Collapse excessive newlines
        html = re.sub(r"\n{3,}", "\n\n", html)
        return html.strip()
```

- [ ] **Step 2: Write YuqueParser**

Write `tcgen/tcgen/parsers/yuque.py`:

```python
import re
from tcgen.parsers.base import BaseParser


class YuqueParser(BaseParser):
    """Parser for Yuque (语雀) documents.
    Expects source to be the document URL or share link.
    """

    YUQUE_PATTERN = re.compile(
        r"https?://[\w.-]+\.yuque\.com/[\w/-]+"
    )

    def parse(self, source: str) -> str:
        import requests

        resp = requests.get(
            source,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=30,
        )
        resp.raise_for_status()

        html = resp.text
        return self._html_to_markdown(html)

    def can_handle(self, source: str) -> bool:
        return bool(self.YUQUE_PATTERN.search(source))

    def _html_to_markdown(self, html: str) -> str:
        """Convert Yuque page HTML to Markdown."""
        try:
            from markdownify import markdownify
            return markdownify(html, heading_style="ATX")
        except ImportError:
            return self._basic_html_extract(html)

    def _basic_html_extract(self, html: str) -> str:
        import re
        for level in range(1, 7):
            pattern = rf"<h{level}[^>]*>(.*?)</h{level}>"
            replacement = "#" * level + r" \1\n\n"
            html = re.sub(pattern, replacement, html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r"<p[^>]*>(.*?)</p>", r"\1\n\n", html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r"<br\s*/?>", "\n", html, flags=re.IGNORECASE)
        html = re.sub(r"<[^>]+>", "", html)
        html = html.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
        html = html.replace("&quot;", '"').replace("&#39;", "'")
        html = re.sub(r"\n{3,}", "\n\n", html)
        return html.strip()
```

- [ ] **Step 3: Update parsers/__init__.py**

```python
from tcgen.parsers.base import BaseParser
from tcgen.parsers.markdown import MarkdownParser
from tcgen.parsers.docx_parser import DocxParser
from tcgen.parsers.feishu import FeishuParser
from tcgen.parsers.yuque import YuqueParser
from tcgen.parsers.merger import merge_documents

__all__ = [
    "BaseParser", "MarkdownParser", "DocxParser",
    "FeishuParser", "YuqueParser", "merge_documents",
]
```

- [ ] **Step 4: Write test**

Write `tcgen/tests/test_feishu_parser.py`:

```python
from tcgen.parsers.feishu import FeishuParser


class TestFeishuParser:
    def test_can_handle_feishu_url(self):
        parser = FeishuParser()
        assert parser.can_handle(
            "https://example.feishu.cn/wiki/YTmXwsht8iKWSPkhJqTcIa1VnI6"
        ) is True

    def test_cannot_handle_non_feishu_url(self):
        parser = FeishuParser()
        assert parser.can_handle("https://example.com/doc") is False

    def test_cannot_handle_markdown(self):
        parser = FeishuParser()
        assert parser.can_handle("doc.md") is False

    def test_basic_html_extract_paragraphs(self):
        parser = FeishuParser()
        html = "<h1>Title</h1><p>Content here.</p><p>More content.</p>"
        result = parser._basic_html_extract(html)
        assert "# Title" in result
        assert "Content here." in result
        assert "More content." in result

    def test_basic_html_extract_removes_tags(self):
        parser = FeishuParser()
        html = "<div><span>Hello</span> <b>World</b></div>"
        result = parser._basic_html_extract(html)
        assert "Hello World" in result
```

- [ ] **Step 5: Run tests**

```bash
cd tcgen && python -m pytest tests/test_feishu_parser.py -v
```

Expected: 5 passed

- [ ] **Step 6: Commit**

```bash
git add tcgen/
git commit -m "feat(tcgen): Feishu and Yuque parsers"
```

---

### Task 5: PRD Analyzer

**Files:**
- Create: `tcgen/tcgen/analyzer/__init__.py`
- Create: `tcgen/tcgen/analyzer/prd_analyzer.py`
- Create: `tcgen/tests/test_prd_analyzer.py`

**Interfaces:**
- Consumes: `FeaturePoint`, `BusinessRule`, `Priority` from Task 1 models
- Produces: `PRDAnalyzer` class with `analyze(markdown: str) -> list[FeaturePoint]`

- [ ] **Step 1: Write PRD Analyzer**

Write `tcgen/tcgen/analyzer/prd_analyzer.py`:

```python
"""PRD Analyzer — extracts feature points and business rules from PRD documents."""

import re
from tcgen.models.feature import FeaturePoint, BusinessRule
from tcgen.models.enums import Priority


class PRDAnalyzer:
    """Analyzes PRD (Product Requirements Document) Markdown.

    Extracts feature points, business rules, and priorities
    from structured PRD content.
    """

    # Patterns for identifying feature sections
    FEATURE_HEADING = re.compile(
        r"^#{1,4}\s*(?:功能|需求|特性|Feature)\s*[:：]?\s*(.+)",
        re.IGNORECASE | re.MULTILINE,
    )
    RULE_PATTERN = re.compile(
        r"^[-*]\s*(?:规则|Rule|业务规则)[:：]?\s*(.+)",
        re.IGNORECASE | re.MULTILINE,
    )
    PRIORITY_PATTERN = re.compile(
        r"(P[0123])\s*[:：]?\s*(.+)",
        re.IGNORECASE,
    )

    def analyze(self, markdown: str) -> list[FeaturePoint]:
        """Extract feature points from PRD Markdown.

        Args:
            markdown: Unified Markdown string from a parser.

        Returns:
            List of FeaturePoint objects.
        """
        features: list[FeaturePoint] = []
        lines = markdown.split("\n")
        seq = 1

        current_feature: FeaturePoint | None = None
        current_section = ""

        for line in lines:
            line = line.strip()

            # Track section context
            heading_match = re.match(r"^#{1,4}\s+(.+)", line)
            if heading_match:
                current_section = heading_match.group(1)

            # Detect feature heading
            feature_match = self.FEATURE_HEADING.match(line)
            if feature_match:
                if current_feature:
                    features.append(current_feature)
                current_feature = FeaturePoint(
                    id=f"FP_{seq:03d}",
                    name=feature_match.group(1).strip(),
                    description="",
                    source_section=current_section,
                )
                seq += 1
                continue

            # Collect description for current feature
            if current_feature and line and not line.startswith("#"):
                if current_feature.description:
                    current_feature.description += " " + line
                else:
                    current_feature.description = line

            # Detect business rule
            rule_match = self.RULE_PATTERN.match(line)
            if rule_match and current_feature:
                rule = BusinessRule(description=rule_match.group(1).strip())
                current_feature.rules.append(rule)

            # Detect priority
            priority_match = self.PRIORITY_PATTERN.match(line)
            if priority_match and current_feature:
                try:
                    current_feature.priority = Priority(priority_match.group(1).upper())
                except ValueError:
                    pass  # keep default P2

        # Append last feature
        if current_feature:
            features.append(current_feature)

        return features
```

- [ ] **Step 2: Write analyzer/__init__.py**

```python
from tcgen.analyzer.prd_analyzer import PRDAnalyzer

__all__ = ["PRDAnalyzer"]
```

- [ ] **Step 3: Write test**

Write `tcgen/tests/test_prd_analyzer.py`:

```python
from tcgen.analyzer.prd_analyzer import PRDAnalyzer
from tcgen.models.enums import Priority


SAMPLE_PRD = """
# 用户登录功能

## 功能：手机号登录
用户通过手机号和密码登录系统。登录成功后返回JWT token。
- 规则：密码错误超过5次锁定账户30分钟
- P0

## 功能：用户注册
新用户通过手机号注册账号，密码长度6-20位。
- 规则：手机号需唯一
- 规则：密码必须包含字母和数字
- P1

## 功能：退出登录
用户退出后token加入黑名单。
- P2
"""


class TestPRDAnalyzer:
    def test_extract_three_features(self):
        analyzer = PRDAnalyzer()
        features = analyzer.analyze(SAMPLE_PRD)
        assert len(features) == 3

    def test_feature_names(self):
        analyzer = PRDAnalyzer()
        features = analyzer.analyze(SAMPLE_PRD)
        names = [f.name for f in features]
        assert "手机号登录" in names
        assert "用户注册" in names
        assert "退出登录" in names

    def test_extracts_rules(self):
        analyzer = PRDAnalyzer()
        features = analyzer.analyze(SAMPLE_PRD)
        login_feature = features[0]
        assert any("锁定账户" in r.description for r in login_feature.rules)

        register_feature = features[1]
        assert len(register_feature.rules) == 2

    def test_extracts_priority(self):
        analyzer = PRDAnalyzer()
        features = analyzer.analyze(SAMPLE_PRD)
        assert features[0].priority == Priority.P0
        assert features[1].priority == Priority.P1
        assert features[2].priority == Priority.P2

    def test_generates_ids(self):
        analyzer = PRDAnalyzer()
        features = analyzer.analyze(SAMPLE_PRD)
        assert features[0].id == "FP_001"
        assert features[1].id == "FP_002"

    def test_empty_input(self):
        analyzer = PRDAnalyzer()
        features = analyzer.analyze("")
        assert features == []
```

- [ ] **Step 4: Run tests**

```bash
cd tcgen && python -m pytest tests/test_prd_analyzer.py -v
```

Expected: 6 passed

- [ ] **Step 5: Commit**

```bash
git add tcgen/
git commit -m "feat(tcgen): PRD Analyzer — extract features and rules"
```

---

### Task 6: TRD Analyzer

**Files:**
- Create: `tcgen/tcgen/analyzer/trd_analyzer.py`
- Create: `tcgen/tests/test_trd_analyzer.py`
- Modify: `tcgen/tcgen/analyzer/__init__.py`

**Interfaces:**
- Consumes: `ApiEndpoint`, `Parameter`, `StateTransition` from Task 1 models
- Produces: `TRDAnalyzer` class with `analyze(markdown: str) -> list[ApiEndpoint]`

- [ ] **Step 1: Write TRD Analyzer**

Write `tcgen/tcgen/analyzer/trd_analyzer.py`:

```python
"""TRD Analyzer — extracts API endpoints, parameters, and state machines."""

import re
import json
from tcgen.models.api_spec import ApiEndpoint, Parameter, StateTransition


class TRDAnalyzer:
    """Analyzes TRD (Technical Requirements Document) Markdown.

    Extracts API endpoints, parameters, request/response schemas,
    and state transitions from structured TRD content.
    """

    # Pattern: METHOD /path
    API_LINE = re.compile(
        r"(GET|POST|PUT|DELETE|PATCH)\s+(/[\w/{}_-]+)",
        re.IGNORECASE,
    )
    # Pattern: parameter definition like "- phone: string, required, 手机号"
    PARAM_LINE = re.compile(
        r"^[-*]\s+`?(\w+)`?\s*[:：]\s*(\w+)\s*,?\s*(.*)",
        re.IGNORECASE,
    )
    # Pattern: status code response
    RESPONSE_LINE = re.compile(
        r"(\d{3})\s*[:：]\s*(.+)",
    )
    # Pattern: state transition like "PENDING_PAYMENT -> PAID: 付款"
    TRANSITION_LINE = re.compile(
        r"(\w+)\s*->\s*(\w+)\s*[:：]?\s*(.*)",
    )

    def analyze(self, markdown: str) -> list[ApiEndpoint]:
        """Extract API endpoints from TRD Markdown.

        Args:
            markdown: Unified Markdown string from a parser.

        Returns:
            List of ApiEndpoint objects.
        """
        endpoints: list[ApiEndpoint] = []
        lines = markdown.split("\n")

        current_api: ApiEndpoint | None = None
        in_params = False
        in_responses = False
        in_transitions = False
        current_section = ""
        requires_auth = True
        requires_admin = False

        for line in lines:
            stripped = line.strip()

            # Track section context
            heading_match = re.match(r"^#{1,4}\s+(.+)", stripped)
            if heading_match:
                current_section = heading_match.group(1)
                # Heuristic: admin API sections
                if re.search(r"admin|管理|后台", current_section, re.IGNORECASE):
                    requires_admin = True
                else:
                    requires_admin = False
                # Heuristic: public API sections
                if re.search(r"public|公开|无需登录|no.?auth", current_section, re.IGNORECASE):
                    requires_auth = False
                else:
                    requires_auth = True

            # Detect API endpoint
            api_match = self.API_LINE.search(stripped)
            if api_match:
                if current_api:
                    endpoints.append(current_api)
                current_api = ApiEndpoint(
                    method=api_match.group(1).upper(),
                    path=api_match.group(2),
                    summary="",
                    requires_auth=requires_auth,
                    requires_admin=requires_admin,
                    source_section=current_section,
                )
                in_params = False
                in_responses = False
                in_transitions = False
                continue

            if current_api is None:
                continue

            # Track parameter/response/transition sections
            if re.match(r"^#{2,4}\s*(?:参数|请求参数|Parameters|Request)", stripped, re.IGNORECASE):
                in_params = True
                in_responses = False
                in_transitions = False
                continue
            if re.match(r"^#{2,4}\s*(?:响应|返回|Response|返回码)", stripped, re.IGNORECASE):
                in_responses = True
                in_params = False
                in_transitions = False
                continue
            if re.match(r"^#{2,4}\s*(?:状态|流程|状态机|State)", stripped, re.IGNORECASE):
                in_transitions = True
                in_params = False
                in_responses = False
                continue

            # Parse parameter
            if in_params:
                param_match = self.PARAM_LINE.match(stripped)
                if param_match:
                    param = Parameter(
                        name=param_match.group(1),
                        type=param_match.group(2).lower(),
                        required="required" in param_match.group(3).lower()
                                 or "必填" in param_match.group(3),
                        description=param_match.group(3).strip(),
                    )
                    current_api.parameters.append(param)

            # Parse response
            if in_responses:
                resp_match = self.RESPONSE_LINE.match(stripped)
                if resp_match:
                    current_api.responses[resp_match.group(1)] = resp_match.group(2).strip()

            # Parse state transition
            if in_transitions:
                trans_match = self.TRANSITION_LINE.match(stripped)
                if trans_match:
                    transition = StateTransition(
                        from_status=trans_match.group(1),
                        to_status=trans_match.group(2),
                        trigger=trans_match.group(3).strip(),
                        is_legal=True,  # transitions in spec are legal by default
                    )
                    current_api.state_transitions.append(transition)

            # Fill summary from the line after the API path
            if not current_api.summary and stripped and not stripped.startswith("#"):
                if not self.PARAM_LINE.match(stripped):
                    current_api.summary = stripped

        # Append last API
        if current_api:
            endpoints.append(current_api)

        return endpoints
```

- [ ] **Step 2: Write test**

Write `tcgen/tests/test_trd_analyzer.py`:

```python
from tcgen.analyzer.trd_analyzer import TRDAnalyzer


SAMPLE_TRD = """
# 用户接口

## 公开接口

POST /api/users/login
用户登录接口，返回JWT token。

### 请求参数
- phone: string, required, 手机号11位
- password: string, required, 密码6-20位

### 响应
200: 登录成功
401: 密码错误

POST /api/users/register
用户注册接口。

### 请求参数
- phone: string, required
- password: string, required
- username: string, optional, 昵称

### 响应
200: 注册成功
400: 参数错误

## 订单状态机

### 状态流转
PENDING_PAYMENT -> PAID: 用户付款
PAID -> SHIPPED: 管理员发货
SHIPPED -> COMPLETED: 用户确认收货
PENDING_PAYMENT -> CANCELLED: 用户取消
"""


class TestTRDAnalyzer:
    def test_extracts_apis(self):
        analyzer = TRDAnalyzer()
        apis = analyzer.analyze(SAMPLE_TRD)
        assert len(apis) >= 2
        login_api = [a for a in apis if a.path == "/api/users/login"][0]
        assert login_api.method == "POST"

    def test_extracts_parameters(self):
        analyzer = TRDAnalyzer()
        apis = analyzer.analyze(SAMPLE_TRD)
        login_api = [a for a in apis if a.path == "/api/users/login"][0]
        assert len(login_api.parameters) == 2
        assert login_api.parameters[0].name == "phone"
        assert login_api.parameters[0].required is True

    def test_extracts_responses(self):
        analyzer = TRDAnalyzer()
        apis = analyzer.analyze(SAMPLE_TRD)
        login_api = [a for a in apis if a.path == "/api/users/login"][0]
        assert "200" in login_api.responses
        assert "401" in login_api.responses

    def test_public_api_no_auth(self):
        analyzer = TRDAnalyzer()
        apis = analyzer.analyze(SAMPLE_TRD)
        login_api = [a for a in apis if a.path == "/api/users/login"][0]
        assert login_api.requires_auth is False

    def test_extracts_state_transitions(self):
        analyzer = TRDAnalyzer()
        apis = analyzer.analyze(SAMPLE_TRD)
        assert any(
            t.from_status == "PENDING_PAYMENT" and t.to_status == "PAID"
            for a in apis
            for t in a.state_transitions
        )

    def test_empty_input(self):
        analyzer = TRDAnalyzer()
        apis = analyzer.analyze("")
        assert apis == []
```

- [ ] **Step 3: Update analyzer/__init__.py**

```python
from tcgen.analyzer.prd_analyzer import PRDAnalyzer
from tcgen.analyzer.trd_analyzer import TRDAnalyzer

__all__ = ["PRDAnalyzer", "TRDAnalyzer"]
```

- [ ] **Step 4: Run tests**

```bash
cd tcgen && python -m pytest tests/test_trd_analyzer.py -v
```

Expected: 6 passed

- [ ] **Step 5: Commit**

```bash
git add tcgen/
git commit -m "feat(tcgen): TRD Analyzer — extract APIs, params, state machines"
```

---

### Task 7: Scenario Builder

**Files:**
- Create: `tcgen/tcgen/analyzer/scenario_builder.py`
- Create: `tcgen/tests/test_scenario_builder.py`
- Modify: `tcgen/tcgen/analyzer/__init__.py`

**Interfaces:**
- Consumes: `FeaturePoint`, `ApiEndpoint`, `TestScenario`, `TestCase`, `TestStep`, `CaseType`, `Priority` from Task 1
- Produces: `ScenarioBuilder` class with `build(features: list[FeaturePoint], apis: list[ApiEndpoint]) -> list[TestScenario]`

- [ ] **Step 1: Write Scenario Builder**

Write `tcgen/tcgen/analyzer/scenario_builder.py`:

```python
"""Scenario Builder — combines features and API specs into test scenarios."""

from tcgen.models.feature import FeaturePoint
from tcgen.models.api_spec import ApiEndpoint, StateTransition
from tcgen.models.test_case import TestScenario
from tcgen.models.enums import Priority


class ScenarioBuilder:
    """Builds test scenarios from PRD features and TRD API specs.

    Generates three categories:
    - api_test: Per-endpoint positive/negative/boundary scenarios
    - e2e_scenario: Cross-endpoint business workflows
    - edge_case: State machine, concurrency, security edge cases
    """

    def build(
        self,
        features: list[FeaturePoint],
        apis: list[ApiEndpoint],
    ) -> list[TestScenario]:
        scenarios: list[TestScenario] = []
        scenarios.extend(self._build_api_scenarios(apis))
        scenarios.extend(self._build_e2e_scenarios(features, apis))
        scenarios.extend(self._build_edge_scenarios(apis))
        return scenarios

    def _build_api_scenarios(self, apis: list[ApiEndpoint]) -> list[TestScenario]:
        """Generate positive, negative, and boundary scenarios per API."""
        scenarios: list[TestScenario] = []
        for api in apis:
            api_scenarios: list[TestScenario] = []

            # Positive scenario
            api_scenarios.append(TestScenario(
                id=f"API_{api.method}_{api.path.replace('/', '_')}_POS",
                name=f"{api.method} {api.path} — 正向测试",
                description=f"验证 {api.summary or api.path} 的正常调用路径",
                category="api_test",
            ))

            # Negative scenarios for each required parameter
            for param in api.parameters:
                if param.required:
                    api_scenarios.append(TestScenario(
                        id=f"API_{api.method}_{api.path.replace('/', '_')}_NEG_{param.name}",
                        name=f"{api.method} {api.path} — 缺少 {param.name}",
                        description=f"验证缺少必填参数 {param.name} 时返回错误",
                        category="api_test",
                    ))

            # Boundary scenarios for typed parameters
            for param in api.parameters:
                if param.type in ("string", "number"):
                    api_scenarios.append(TestScenario(
                        id=f"API_{api.method}_{api.path.replace('/', '_')}_BND_{param.name}",
                        name=f"{api.method} {api.path} — {param.name} 边界值",
                        description=f"验证 {param.name} 的边界值（空值/超长/负数/SQL注入）",
                        category="api_test",
                    ))

            # State machine scenarios
            if api.state_transitions:
                api_scenarios.append(TestScenario(
                    id=f"API_{api.method}_{api.path.replace('/', '_')}_STATE",
                    name=f"{api.method} {api.path} — 状态机测试",
                    description="验证所有合法状态流转及非法流转拒绝",
                    category="api_test",
                ))

            scenarios.extend(api_scenarios)
        return scenarios

    def _build_e2e_scenarios(
        self,
        features: list[FeaturePoint],
        apis: list[ApiEndpoint],
    ) -> list[TestScenario]:
        """Generate E2E business scenarios from feature points."""
        scenarios: list[TestScenario] = []
        for feat in features:
            scenario = TestScenario(
                id=f"E2E_{feat.id}",
                name=f"端到端 — {feat.name}",
                description=feat.description or f"验证 {feat.name} 的完整业务流程",
                category="e2e_scenario",
            )
            scenarios.append(scenario)
        return scenarios

    def _build_edge_scenarios(self, apis: list[ApiEndpoint]) -> list[TestScenario]:
        """Generate edge-case scenarios: auth, concurrency, limits."""
        scenarios: list[TestScenario] = []

        # Authentication/permission scenarios
        auth_apis = [a for a in apis if a.requires_auth]
        if auth_apis:
            scenarios.append(TestScenario(
                id="EDGE_AUTH_001",
                name="权限校验 — 未登录访问",
                description="验证所有需认证接口在未携带Token时返回401",
                category="edge_case",
            ))

        admin_apis = [a for a in apis if a.requires_admin]
        if admin_apis:
            scenarios.append(TestScenario(
                id="EDGE_AUTH_002",
                name="权限校验 — 普通用户越权",
                description="验证普通用户Token访问管理员接口返回403",
                category="edge_case",
            ))

        # Concurrency scenarios for write operations
        write_apis = [a for a in apis if a.method in ("POST", "PUT", "DELETE")]
        if write_apis:
            scenarios.append(TestScenario(
                id="EDGE_CONC_001",
                name="并发 — 重复请求",
                description="验证同一请求并发发送时不产生重复数据",
                category="edge_case",
            ))

        # State machine edge: illegal transitions
        state_apis = [a for a in apis if a.state_transitions]
        if state_apis:
            scenarios.append(TestScenario(
                id="EDGE_STATE_001",
                name="状态机 — 非法状态流转",
                description="验证所有非法状态流转被正确拒绝",
                category="edge_case",
            ))

        return scenarios
```

- [ ] **Step 2: Write test**

Write `tcgen/tests/test_scenario_builder.py`:

```python
from tcgen.analyzer.scenario_builder import ScenarioBuilder
from tcgen.models.feature import FeaturePoint
from tcgen.models.api_spec import ApiEndpoint, Parameter, StateTransition
from tcgen.models.enums import Priority


def make_login_api():
    return ApiEndpoint(
        method="POST",
        path="/api/users/login",
        summary="用户登录",
        parameters=[
            Parameter(name="phone", type="string", required=True),
            Parameter(name="password", type="string", required=True),
        ],
        responses={"200": "成功", "401": "密码错误"},
        requires_auth=False,
    )


def make_feature():
    return FeaturePoint(
        id="FP_001",
        name="用户登录",
        description="手机号+密码登录，返回token",
        priority=Priority.P0,
    )


class TestScenarioBuilder:
    def test_generates_api_scenarios(self):
        builder = ScenarioBuilder()
        scenarios = builder.build([], [make_login_api()])
        api_scenarios = [s for s in scenarios if s.category == "api_test"]
        # Positive + 2 negative (phone/password missing) + 2 boundary + 0 state
        assert len(api_scenarios) >= 3

    def test_generates_e2e_scenarios(self):
        builder = ScenarioBuilder()
        scenarios = builder.build([make_feature()], [])
        e2e = [s for s in scenarios if s.category == "e2e_scenario"]
        assert len(e2e) == 1
        assert "用户登录" in e2e[0].name

    def test_edge_auth_scenario(self):
        builder = ScenarioBuilder()
        login_api = make_login_api()
        login_api.requires_auth = True
        scenarios = builder.build([], [login_api])
        edge_auth = [s for s in scenarios if "未登录" in s.name]
        assert len(edge_auth) == 1

    def test_state_machine_edge_scenario(self):
        builder = ScenarioBuilder()
        api = make_login_api()
        api.state_transitions = [
            StateTransition(from_status="LOGGED_OUT", to_status="LOGGED_IN", trigger="登录")
        ]
        scenarios = builder.build([], [api])
        edge_state = [s for s in scenarios if "状态" in s.name]
        assert len(edge_state) >= 1
```

- [ ] **Step 3: Update analyzer/__init__.py**

```python
from tcgen.analyzer.prd_analyzer import PRDAnalyzer
from tcgen.analyzer.trd_analyzer import TRDAnalyzer
from tcgen.analyzer.scenario_builder import ScenarioBuilder

__all__ = ["PRDAnalyzer", "TRDAnalyzer", "ScenarioBuilder"]
```

- [ ] **Step 4: Run tests**

```bash
cd tcgen && python -m pytest tests/test_scenario_builder.py -v
```

Expected: 4 passed

- [ ] **Step 5: Commit**

```bash
git add tcgen/
git commit -m "feat(tcgen): Scenario Builder — API + E2E + edge-case scenarios"
```

---

### Task 8: Code Validator

**Files:**
- Create: `tcgen/tcgen/analyzer/code_validator.py`
- Create: `tcgen/tests/test_code_validator.py`
- Modify: `tcgen/tcgen/analyzer/__init__.py`

**Interfaces:**
- Consumes: `FeaturePoint`, `ApiEndpoint`, `ValidationReport` from Task 1
- Produces: `CodeValidator` with `validate(features, apis, code_path) -> ValidationReport`

- [ ] **Step 1: Write Code Validator**

Write `tcgen/tcgen/analyzer/code_validator.py`:

```python
"""Code Validator — checks code against spec, finds mismatches.

IMPORTANT: This module ONLY reports differences. It does NOT
drive test case generation. Spec is the source of truth.
"""

import os
import re
from tcgen.models.feature import FeaturePoint
from tcgen.models.api_spec import ApiEndpoint
from tcgen.models.test_case import ValidationReport


class CodeValidator:
    """Scans source code for API routes and compares to TRD spec.

    Does NOT generate test cases — only produces a diff report.
    """

    # Pattern: route definitions in common frameworks
    ROUTE_PATTERNS = [
        # Spring Boot: @GetMapping("/path"), @PostMapping("/path"), etc.
        re.compile(r"@(?:Get|Post|Put|Delete|Patch)Mapping\s*\(\s*\"([^\"]+)\""),
        # JAX-RS: @Path("/path") + @GET/@POST
        re.compile(r"@Path\s*\(\s*\"([^\"]+)\"\)"),
        # Express: router.get('/path'), app.post('/path')
        re.compile(r"(?:router|app|this)\.(?:get|post|put|delete|patch)\s*\(\s*'([^']+)'"),
        # Flask/FastAPI: @app.route('/path', methods=['POST'])
        re.compile(r"@\w+\.(?:route|get|post|put|delete|patch)\s*\(\s*['\"]([^'\"]+)['\"]"),
    ]

    # Pattern: URL parameters like /api/users/{id} or /api/users/:id
    URL_PARAM = re.compile(r"[{:](\w+)\}?")

    def validate(
        self,
        features: list[FeaturePoint],
        apis: list[ApiEndpoint],
        code_path: str,
    ) -> ValidationReport:
        """Compare spec against code and return differences.

        Args:
            features: FeaturePoints extracted from PRD.
            apis: ApiEndpoints extracted from TRD.
            code_path: Root directory of source code to scan.

        Returns:
            ValidationReport with missing_in_code, missing_in_spec, warnings.
        """
        report = ValidationReport()
        code_routes = self._scan_code_routes(code_path)
        code_route_strings = {self._normalize_path(r) for r in code_routes}

        # Check each spec API against code
        for api in apis:
            normalized = self._normalize_path(api.path)
            if not self._find_matching_route(normalized, code_route_strings):
                report.missing_in_code.append(
                    f"{api.method} {api.path}: 在代码中未找到对应路由"
                )

        # Check code routes not in spec
        spec_routes = {self._normalize_path(a.path) for a in apis}
        for route in code_route_strings:
            if not self._find_matching_route(route, spec_routes):
                report.missing_in_spec.append(
                    f"代码中存在 {route}，但TRD未描述"
                )

        return report

    def _scan_code_routes(self, code_path: str) -> list[str]:
        """Walk code directory and extract all route definitions."""
        routes: list[str] = []
        extensions = {".java", ".py", ".ts", ".js", ".kt", ".go"}

        for root, _dirs, files in os.walk(code_path):
            # Skip generated files and node_modules
            if "node_modules" in root or "__pycache__" in root:
                continue
            if "target/generated" in root.replace("\\", "/"):
                continue

            for fname in files:
                if not any(fname.endswith(ext) for ext in extensions):
                    continue
                filepath = os.path.join(root, fname)
                try:
                    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                        content = f.read()
                    for pattern in self.ROUTE_PATTERNS:
                        for match in pattern.findall(content):
                            routes.append(match)
                except Exception:
                    continue
        return routes

    def _normalize_path(self, path: str) -> str:
        """Normalize path for comparison: replace {param} and :param with {param}."""
        path = re.sub(r":(\w+)", r"{\1}", path)
        # Remove trailing slash
        path = path.rstrip("/")
        return path

    def _find_matching_route(self, target: str, routes: set[str]) -> bool:
        """Check if a matching route exists in the set.
        Handles /api/users/{id} matching /api/users/{userId}.
        """
        if target in routes:
            return True
        # Pattern-based matching: replace {*} with regex wildcard
        pattern = re.escape(target)
        pattern = re.sub(r"\\\{[^}]*\\\}", r"[^/]+", pattern)
        pattern = f"^{pattern}$"
        return any(re.match(pattern, r) for r in routes)
```

- [ ] **Step 2: Write test**

Write `tcgen/tests/test_code_validator.py`:

```python
import os
from tcgen.analyzer.code_validator import CodeValidator


def make_temp_java_code(tmp_path):
    """Create a fake Java controller with known routes."""
    src = tmp_path / "src"
    src.mkdir()
    controller = src / "UserController.java"
    controller.write_text("""
@RestController
public class UserController {
    @PostMapping("/api/users/login")
    public Result login(@RequestBody LoginDto dto) { return null; }

    @GetMapping("/api/products")
    public Result listProducts() { return null; }
}
""")
    return str(tmp_path)


class TestCodeValidator:
    def test_scans_spring_routes(self, tmp_path):
        from tcgen.models.api_spec import ApiEndpoint

        code_path = make_temp_java_code(tmp_path)
        apis = [ApiEndpoint(method="POST", path="/api/users/login", summary="login")]

        validator = CodeValidator()
        report = validator.validate([], apis, code_path)
        assert len(report.missing_in_code) == 0  # found in code

    def test_finds_missing_in_code(self, tmp_path):
        from tcgen.models.api_spec import ApiEndpoint

        code_path = make_temp_java_code(tmp_path)
        apis = [
            ApiEndpoint(method="POST", path="/api/users/login", summary="login"),
            ApiEndpoint(method="DELETE", path="/api/users/999", summary="delete user"),
        ]

        validator = CodeValidator()
        report = validator.validate([], apis, code_path)
        assert len(report.missing_in_code) == 1
        assert "/api/users/999" in report.missing_in_code[0]

    def test_finds_missing_in_spec(self, tmp_path):
        from tcgen.models.api_spec import ApiEndpoint

        code_path = make_temp_java_code(tmp_path)
        apis = []  # empty spec

        validator = CodeValidator()
        report = validator.validate([], apis, code_path)
        assert len(report.missing_in_spec) >= 1
        # GET /api/products is in code but not in spec

    def test_normalize_path(self):
        validator = CodeValidator()
        assert validator._normalize_path("/api/users/:id") == "/api/users/{id}"
        assert validator._normalize_path("/api/users/{userId}") == "/api/users/{userId}"
        assert validator._normalize_path("/api/users/") == "/api/users"

    def test_find_matching_route_handles_param_variations(self):
        validator = CodeValidator()
        routes = {"/api/users/{id}", "/api/products"}
        assert validator._find_matching_route("/api/users/{userId}", routes) is True
        assert validator._find_matching_route("/api/users/{id}", routes) is True
        assert validator._find_matching_route("/api/orders/{id}", routes) is False
```

- [ ] **Step 3: Update analyzer/__init__.py**

```python
from tcgen.analyzer.prd_analyzer import PRDAnalyzer
from tcgen.analyzer.trd_analyzer import TRDAnalyzer
from tcgen.analyzer.scenario_builder import ScenarioBuilder
from tcgen.analyzer.code_validator import CodeValidator

__all__ = ["PRDAnalyzer", "TRDAnalyzer", "ScenarioBuilder", "CodeValidator"]
```

- [ ] **Step 4: Run tests**

```bash
cd tcgen && python -m pytest tests/test_code_validator.py -v
```

Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add tcgen/
git commit -m "feat(tcgen): Code Validator — flag spec/code mismatches"
```

---

### Task 9: Case Designer

**Files:**
- Create: `tcgen/tcgen/generator/__init__.py`
- Create: `tcgen/tcgen/generator/case_designer.py`
- Create: `tcgen/tests/test_case_designer.py`

**Interfaces:**
- Consumes: `TestScenario`, `TestCase`, `TestStep`, `Priority`, `CaseType` from Task 1; `ScenarioBuilder` output from Task 7
- Produces: `CaseDesigner` with `design(scenarios: list[TestScenario]) -> list[TestScenario]` (populates test_cases)

- [ ] **Step 1: Write Case Designer**

Write `tcgen/tcgen/generator/case_designer.py`:

```python
"""Case Designer — expands test scenarios into concrete test cases with steps."""

from tcgen.models.test_case import TestScenario, TestCase, TestStep
from tcgen.models.enums import Priority, CaseType


class CaseDesigner:
    """Expands abstract TestScenarios into concrete TestCases with steps.

    Each scenario type gets specific test steps and expected results
    based on its category (api_test, e2e_scenario, edge_case).
    """

    def design(self, scenarios: list[TestScenario]) -> list[TestScenario]:
        """Populate each scenario's test_cases list with concrete cases.

        Args:
            scenarios: Scenarios from ScenarioBuilder (empty test_cases).

        Returns:
            Same scenarios with test_cases populated.
        """
        global_seq = 0
        for scenario in scenarios:
            scenario.test_cases = self._design_cases(scenario, global_seq)
            global_seq += len(scenario.test_cases)
        return scenarios

    def _design_cases(
        self,
        scenario: TestScenario,
        start_seq: int,
    ) -> list[TestCase]:
        """Generate concrete test cases for a single scenario."""
        cases: list[TestCase] = []
        seq = start_seq

        if scenario.category == "api_test":
            cases.extend(self._api_test_cases(scenario, seq))
        elif scenario.category == "e2e_scenario":
            cases.extend(self._e2e_cases(scenario, seq))
        elif scenario.category == "edge_case":
            cases.extend(self._edge_cases(scenario, seq))
        else:
            # Generic fallback
            cases.append(self._make_case(scenario, seq, CaseType.POSITIVE, Priority.P2))

        return cases

    def _api_test_cases(
        self,
        scenario: TestScenario,
        start_seq: int,
    ) -> list[TestCase]:
        """Generate API-level test cases."""
        cases: list[TestCase] = []
        name = scenario.name.lower()
        sid = scenario.id

        if "_POS" in sid:
            cases.append(TestCase(
                id=f"TC_{sid}_{start_seq + 1:03d}",
                title=f"正向 — {scenario.name}",
                priority=Priority.P1,
                case_type=CaseType.POSITIVE,
                preconditions=["系统正常运行", "测试数据已准备"],
                steps=[TestStep(1, "发送合法请求", "返回200 + 预期数据结构")],
                expected_result="HTTP 200, 响应体符合预期",
            ))
        elif "_NEG_" in sid:
            cases.append(TestCase(
                id=f"TC_{sid}_{start_seq + 1:03d}",
                title=f"异常 — {scenario.name}",
                priority=Priority.P2,
                case_type=CaseType.NEGATIVE,
                preconditions=["系统正常运行"],
                steps=[
                    TestStep(1, "发送缺少必填参数的请求", "返回400错误"),
                    TestStep(2, "验证错误信息包含参数名", "错误信息明确"),
                ],
                expected_result="HTTP 400, 包含参数校验错误信息",
            ))
        elif "_BND_" in sid:
            cases.append(TestCase(
                id=f"TC_{sid}_{start_seq + 1:03d}",
                title=f"边界 — {scenario.name}",
                priority=Priority.P2,
                case_type=CaseType.BOUNDARY,
                preconditions=["系统正常运行"],
                steps=[
                    TestStep(1, "发送空字符串参数", "返回400"),
                    TestStep(2, "发送超长字符串参数", "返回400"),
                    TestStep(3, "发送SQL注入payload", "返回400，无数据泄露"),
                    TestStep(4, "发送XSS payload", "返回400或正确转义"),
                ],
                expected_result="所有边界输入被正确拒绝或转义",
            ))
        elif "_STATE" in sid:
            cases.append(TestCase(
                id=f"TC_{sid}_{start_seq + 1:03d}",
                title=f"状态 — {scenario.name}",
                priority=Priority.P1,
                case_type=CaseType.STATE,
                preconditions=["系统正常运行"],
                steps=[
                    TestStep(1, "遍历所有合法状态流转", "每次流转成功"),
                    TestStep(2, "尝试非法状态流转", "每次返回业务错误"),
                ],
                expected_result="合法流转成功，非法流转被拒绝",
            ))

        return cases

    def _e2e_cases(
        self,
        scenario: TestScenario,
        start_seq: int,
    ) -> list[TestCase]:
        """Generate end-to-end business scenario test cases."""
        return [TestCase(
            id=f"TC_{scenario.id}_{start_seq + 1:03d}",
            title=f"端到端 — {scenario.name}",
            priority=Priority.P0,
            case_type=CaseType.POSITIVE,
            preconditions=["系统正常运行", "数据库含初始数据"],
            steps=[
                TestStep(1, f"执行 {scenario.name} 的完整流程", "每个步骤返回预期结果"),
                TestStep(2, "验证最终状态", "数据库状态与预期一致"),
                TestStep(3, "验证所有中间步骤的副作用", "库存/订单/日志等数据正确"),
            ],
            expected_result="全流程成功，数据一致性正确",
        )]

    def _edge_cases(
        self,
        scenario: TestScenario,
        start_seq: int,
    ) -> list[TestCase]:
        """Generate edge-case test cases."""
        name = scenario.name.lower()
        priority = Priority.P1 if "并发" in name else Priority.P2

        return [TestCase(
            id=f"TC_{scenario.id}_{start_seq + 1:03d}",
            title=scenario.name,
            priority=priority,
            case_type=CaseType.NEGATIVE,
            preconditions=["系统正常运行"],
            steps=[
                TestStep(1, f"执行 {scenario.name} 场景", "系统行为符合预期"),
                TestStep(2, "验证无数据异常", "数据完整性和一致性正常"),
            ],
            expected_result=scenario.description,
        )]

    def _make_case(
        self,
        scenario: TestScenario,
        seq: int,
        case_type: CaseType,
        priority: Priority,
    ) -> TestCase:
        return TestCase(
            id=f"TC_{scenario.id}_{seq + 1:03d}",
            title=scenario.name,
            priority=priority,
            case_type=case_type,
            preconditions=["系统正常运行"],
            steps=[TestStep(1, scenario.description, "预期结果正确")],
            expected_result="操作成功",
        )
```

- [ ] **Step 2: Write test**

Write `tcgen/tests/test_case_designer.py`:

```python
from tcgen.generator.case_designer import CaseDesigner
from tcgen.models.test_case import TestScenario


class TestCaseDesigner:
    def test_populates_api_positive_scenario(self):
        designer = CaseDesigner()
        scenario = TestScenario(
            id="API_POST_login_POS",
            name="POST /login — 正向测试",
            description="验证正常登录",
            category="api_test",
        )
        result = designer.design([scenario])
        assert len(result[0].test_cases) == 1
        tc = result[0].test_cases[0]
        assert "TC_" in tc.id
        assert tc.case_type.value == "positive"

    def test_populates_e2e_scenario(self):
        designer = CaseDesigner()
        scenario = TestScenario(
            id="E2E_FP_001",
            name="用户购物流程",
            description="完整购物流程",
            category="e2e_scenario",
        )
        result = designer.design([scenario])
        assert len(result[0].test_cases) == 1
        tc = result[0].test_cases[0]
        assert len(tc.steps) >= 2

    def test_multiple_scenarios(self):
        designer = CaseDesigner()
        scenarios = [
            TestScenario(id="A_001", name="S1", description="", category="api_test"),
            TestScenario(id="A_002", name="S2", description="", category="e2e_scenario"),
        ]
        result = designer.design(scenarios)
        assert len(result) == 2
        assert all(len(s.test_cases) > 0 for s in result)

    def test_unique_ids(self):
        designer = CaseDesigner()
        scenarios = [
            TestScenario(id="X_001", name="A", description="", category="api_test"),
            TestScenario(id="X_002", name="B", description="", category="api_test"),
            TestScenario(id="X_003", name="C", description="", category="api_test"),
        ]
        result = designer.design(scenarios)
        all_ids = []
        for s in result:
            for tc in s.test_cases:
                all_ids.append(tc.id)
        assert len(all_ids) == len(set(all_ids))  # all unique
```

- [ ] **Step 4: Run tests**

```bash
cd tcgen && python -m pytest tests/test_case_designer.py -v
```

Expected: 4 passed

- [ ] **Step 5: Commit**

```bash
git add tcgen/
git commit -m "feat(tcgen): Case Designer — scenarios to concrete test cases"
```

---

### Task 10: XMind Writer

**Files:**
- Create: `tcgen/tcgen/generator/xmind_writer.py`
- Create: `tcgen/tests/test_xmind_writer.py`
- Modify: `tcgen/tcgen/generator/__init__.py`

**Interfaces:**
- Consumes: `TestScenario` (with TestCases) from Task 1; `CaseDesigner` output from Task 9
- Produces: `XMindWriter` with `write(scenarios: list[TestScenario], output_path: str) -> str`

- [ ] **Step 1: Write XMind Writer**

Write `tcgen/tcgen/generator/xmind_writer.py`:

```python
"""XMind Writer — outputs test case scenarios as .xmind mind-map files."""

import xmind
from xmind.core.markerref import MarkerId
from tcgen.models.test_case import TestScenario, TestCase, TestStep
from tcgen.models.enums import CaseType, Priority


class XMindWriter:
    """Writes TestScenarios (with TestCases) to XMind .xmind files.

    Output structure:
        Root: [Module Name] 功能测试用例
        ├── 📁 接口测试 (API Tests)
        │   ├── 📋 POST /api/xxx
        │   │   ├── ✅ TC_xxx: title
        │   │   │   ├── 前置条件: ...
        │   │   │   ├── 步骤1: action → expected
        │   │   │   └── 预期结果: ...
        │   │   └── ❌ TC_yyy: title
        │   └── ...
        ├── 📁 业务场景 (E2E Scenarios)
        └── 📁 异常与边界 (Edge Cases)
    """

    # Category labels in the mind map
    CATEGORY_LABELS = {
        "api_test": "📁 接口测试",
        "e2e_scenario": "📁 业务场景",
        "edge_case": "📁 异常与边界",
    }

    # Case type icons
    TYPE_ICONS = {
        CaseType.POSITIVE: "✅ ",
        CaseType.NEGATIVE: "❌ ",
        CaseType.BOUNDARY: "🔲 ",
        CaseType.STATE: "🏷 ",
    }

    PRIORITY_MARKERS = {
        Priority.P0: MarkerId.starRed,
        Priority.P1: MarkerId.starOrange,
        Priority.P2: MarkerId.starBlue,
        Priority.P3: MarkerId.starGray,
    }

    def write(
        self,
        scenarios: list[TestScenario],
        output_path: str,
        module_name: str = "功能测试用例",
    ) -> str:
        """Write scenarios to .xmind file.

        Args:
            scenarios: TestScenarios with populated test_cases.
            output_path: File path for the .xmind output.
            module_name: Root topic name.

        Returns:
            The output path on success.
        """
        workbook = xmind.Workbook(output_path)
        sheet = workbook.getPrimarySheet()
        sheet.setTitle(module_name)

        root = sheet.getRootTopic()
        root.setTitle(f"🎯 {module_name}")

        # Group scenarios by category
        by_category: dict[str, list[TestScenario]] = {}
        for s in scenarios:
            by_category.setdefault(s.category, []).append(s)

        # Build tree
        for category, cat_scenarios in by_category.items():
            cat_label = self.CATEGORY_LABELS.get(category, f"📁 {category}")
            cat_topic = root.addSubTopic()
            cat_topic.setTitle(cat_label)

            # Group API scenarios by path
            if category == "api_test":
                by_path: dict[str, list[TestScenario]] = {}
                for s in cat_scenarios:
                    # Use scenario name as grouping key
                    key = s.name.split("—")[0].strip()
                    by_path.setdefault(key, []).append(s)

                for path, path_scenarios in by_path.items():
                    api_topic = cat_topic.addSubTopic()
                    api_topic.setTitle(f"📋 {path}")
                    for s in path_scenarios:
                        self._add_scenario_to_topic(s, api_topic)
            else:
                for s in cat_scenarios:
                    self._add_scenario_to_topic(s, cat_topic)

        xmind.save(workbook, output_path)
        return output_path

    def _add_scenario_to_topic(self, scenario: TestScenario, parent_topic):
        """Add a scenario and its test cases as subtopics."""
        for tc in scenario.test_cases:
            icon = self.TYPE_ICONS.get(tc.case_type, "")
            tc_topic = parent_topic.addSubTopic()
            tc_topic.setTitle(f"{icon}{tc.id}: {tc.title}")

            # Priority marker
            marker = self.PRIORITY_MARKERS.get(tc.priority)
            if marker:
                tc_topic.addMarker(marker)

            # Preconditions
            if tc.preconditions:
                precond_topic = tc_topic.addSubTopic()
                precond_topic.setTitle(
                    f"前置条件: {'; '.join(tc.preconditions)}"
                )

            # Steps
            for step in tc.steps:
                step_topic = tc_topic.addSubTopic()
                step_topic.setTitle(
                    f"步骤{step.step_number}: {step.action} → {step.expected}"
                )

            # Expected result
            if tc.expected_result:
                result_topic = tc_topic.addSubTopic()
                result_topic.setTitle(f"预期结果: {tc.expected_result}")
```

- [ ] **Step 2: Write test**

Write `tcgen/tests/test_xmind_writer.py`:

```python
import os
from tcgen.generator.xmind_writer import XMindWriter
from tcgen.models.test_case import TestScenario, TestCase, TestStep
from tcgen.models.enums import Priority, CaseType


def make_sample_scenarios():
    return [
        TestScenario(
            id="API_POST_login_POS",
            name="POST /login — 正向测试",
            description="验证正常登录",
            category="api_test",
            test_cases=[
                TestCase(
                    id="TC_API_POST_login_POS_001",
                    title="正向 — 正确凭证登录",
                    priority=Priority.P1,
                    case_type=CaseType.POSITIVE,
                    preconditions=["用户已注册"],
                    steps=[
                        TestStep(1, "发送正确手机号和密码", "返回200 + token"),
                    ],
                    expected_result="HTTP 200, 响应含token和userId",
                ),
            ],
        ),
        TestScenario(
            id="E2E_FP_001",
            name="端到端 — 购物流程",
            description="完整购物流程",
            category="e2e_scenario",
            test_cases=[
                TestCase(
                    id="TC_E2E_FP_001_001",
                    title="端到端 — 从注册到确认收货",
                    priority=Priority.P0,
                    case_type=CaseType.POSITIVE,
                    preconditions=["系统正常运行"],
                    steps=[
                        TestStep(1, "用户注册", "返回200"),
                        TestStep(2, "浏览商品", "返回商品列表"),
                        TestStep(3, "加入购物车", "库存扣减"),
                    ],
                    expected_result="全流程成功",
                ),
            ],
        ),
    ]


class TestXMindWriter:
    def test_write_creates_file(self, tmp_path):
        output = str(tmp_path / "test_output.xmind")
        writer = XMindWriter()
        result = writer.write(make_sample_scenarios(), output)
        assert result == output
        assert os.path.exists(output)

    def test_output_is_valid_xmind(self, tmp_path):
        """Verify the output is a valid XMind file (ZIP with content.xml)."""
        import zipfile
        output = str(tmp_path / "test_valid.xmind")
        writer = XMindWriter()
        writer.write(make_sample_scenarios(), output)

        with zipfile.ZipFile(output, "r") as zf:
            names = zf.namelist()
            assert "content.xml" in names

    def test_empty_scenarios(self, tmp_path):
        output = str(tmp_path / "empty.xmind")
        writer = XMindWriter()
        result = writer.write([], output)
        assert os.path.exists(output)
```

- [ ] **Step 3: Update generator/__init__.py**

```python
from tcgen.generator.case_designer import CaseDesigner
from tcgen.generator.xmind_writer import XMindWriter

__all__ = ["CaseDesigner", "XMindWriter"]
```

- [ ] **Step 4: Run tests**

```bash
cd tcgen && python -m pytest tests/test_xmind_writer.py -v
```

Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add tcgen/
git commit -m "feat(tcgen): XMind Writer — output .xmind files"
```

---

### Task 11: CLI Entry Point

**Files:**
- Create: `tcgen/tcgen/cli.py`
- Modify: `tcgen/tcgen/__init__.py`
- Create: `tcgen/tests/test_cli.py`

**Interfaces:**
- Consumes: All parsers, analyzers, generators from Tasks 2-10
- Produces: `tcgen` CLI with `parse`, `analyze`, `generate`, and `full` subcommands

- [ ] **Step 1: Write CLI**

Write `tcgen/tcgen/cli.py`:

```python
"""CLI entry point for tcgen — test case generator."""

import sys
import click
from pathlib import Path

from tcgen.parsers import MarkdownParser, DocxParser, FeishuParser, YuqueParser, merge_documents
from tcgen.analyzer import PRDAnalyzer, TRDAnalyzer, ScenarioBuilder, CodeValidator
from tcgen.generator import CaseDesigner, XMindWriter


PARSERS = [MarkdownParser(), DocxParser(), FeishuParser(), YuqueParser()]


def _auto_parse(source: str) -> str:
    """Auto-detect parser for a given source."""
    for parser in PARSERS:
        if parser.can_handle(source):
            click.echo(f"  使用解析器: {parser.__class__.__name__}")
            return parser.parse(source)
    # Fallback: treat as file path
    click.echo(f"  未识别格式，作为Markdown文件处理")
    return MarkdownParser().parse(source)


@click.group()
@click.version_option(version="1.0.0")
def main():
    """tcgen — 测试用例生成器

    从 PRD/TRD 文档生成 XMind 格式的结构化测试用例。
    """
    pass


@main.command()
@click.argument("prd", required=True)
@click.argument("trd", required=True)
@click.option("--code", "-c", default=None, help="代码目录路径（可选，用于校验）")
@click.option("--output", "-o", default="testcases.xmind", help="输出文件路径")
@click.option("--module", "-m", default="功能测试用例", help="模块名称（根节点标题）")
def full(prd, trd, code, output, module):
    """完整流程：解析PRD+TRD → 分析 → 生成XMind。

    PRD: PRD文档路径或URL
    TRD: TRD文档路径或URL
    """
    click.echo("=" * 60)
    click.echo("  tcgen — 测试用例生成器 v1.0.0")
    click.echo("=" * 60)

    # Step 1: Parse documents
    click.echo("\n📥 解析文档...")
    prd_md = _auto_parse(prd)
    trd_md = _auto_parse(trd)
    unified_md = merge_documents([prd_md, trd_md], ["PRD", "TRD"])
    click.echo(f"  ✓ PRD: {len(prd_md)} 字符")
    click.echo(f"  ✓ TRD: {len(trd_md)} 字符")

    # Step 2: Analyze
    click.echo("\n🧠 分析需求...")
    prd_analyzer = PRDAnalyzer()
    features = prd_analyzer.analyze(prd_md)
    click.echo(f"  ✓ 提取 {len(features)} 个功能点")

    trd_analyzer = TRDAnalyzer()
    apis = trd_analyzer.analyze(trd_md)
    click.echo(f"  ✓ 提取 {len(apis)} 个API接口")

    # Step 3: Build scenarios
    click.echo("\n📊 构建测试场景...")
    scenario_builder = ScenarioBuilder()
    scenarios = scenario_builder.build(features, apis)
    click.echo(f"  ✓ 生成 {len(scenarios)} 个测试场景")

    # Step 4: Validate with code (optional)
    if code:
        click.echo(f"\n🔍 代码校验（路径: {code})")
        validator = CodeValidator()
        report = validator.validate(features, apis, code)
        if report.missing_in_code:
            click.echo(f"  ⚠ 需求中有但代码未实现 ({len(report.missing_in_code)}):")
            for item in report.missing_in_code:
                click.echo(f"    - {item}")
        if report.missing_in_spec:
            click.echo(f"  ⚠ 代码中有但需求未描述 ({len(report.missing_in_spec)}):")
            for item in report.missing_in_spec:
                click.echo(f"    - {item}")
        if not report.missing_in_code and not report.missing_in_spec:
            click.echo("  ✓ 代码与需求一致")

    # Step 5: Design test cases
    click.echo("\n✏️  设计测试用例...")
    case_designer = CaseDesigner()
    scenarios = case_designer.design(scenarios)
    total_cases = sum(len(s.test_cases) for s in scenarios)
    click.echo(f"  ✓ 生成 {total_cases} 条测试用例")

    # Step 6: Write XMind
    click.echo(f"\n📝 输出 XMind: {output}")
    writer = XMindWriter()
    writer.write(scenarios, output, module)

    # Summary
    api_count = sum(1 for s in scenarios if s.category == "api_test")
    e2e_count = sum(1 for s in scenarios if s.category == "e2e_scenario")
    edge_count = sum(1 for s in scenarios if s.category == "edge_case")

    click.echo("\n" + "=" * 60)
    click.echo(f"  ✓ 接口测试场景: {api_count}")
    click.echo(f"  ✓ 业务场景: {e2e_count}")
    click.echo(f"  ✓ 异常边界场景: {edge_count}")
    click.echo(f"  ✓ 总计: {total_cases} 条用例")
    click.echo(f"  ✓ 文件已保存: {output}")
    click.echo("=" * 60)


@main.command()
@click.argument("source")
def parse(source):
    """仅解析文档，输出统一Markdown。"""
    result = _auto_parse(source)
    click.echo(result)


@main.command()
@click.argument("source")
def analyze(source):
    """解析文档并分析功能点和API。"""
    md = _auto_parse(source)
    prd = PRDAnalyzer()
    features = prd.analyze(md)
    trd = TRDAnalyzer()
    apis = trd.analyze(md)

    click.echo(f"功能点 ({len(features)}):")
    for f in features:
        click.echo(f"  [{f.priority.value}] {f.id}: {f.name}")
    click.echo(f"\nAPI接口 ({len(apis)}):")
    for a in apis:
        click.echo(f"  {a.method} {a.path} — {a.summary}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Update tcgen/__init__.py**

Write `tcgen/tcgen/__init__.py`:

```python
"""tcgen — 测试用例生成器."""
__version__ = "1.0.0"
```

- [ ] **Step 3: Write CLI test**

Write `tcgen/tests/test_cli.py`:

```python
from click.testing import CliRunner
from tcgen.cli import main


def test_parse_markdown_file(tmp_path):
    runner = CliRunner()
    f = tmp_path / "test.md"
    f.write_text("# Hello\n\nWorld", encoding="utf-8")
    result = runner.invoke(main, ["parse", str(f)])
    assert result.exit_code == 0
    assert "# Hello" in result.output


def test_full_pipeline_with_markdown(tmp_path):
    prd = tmp_path / "prd.md"
    prd.write_text("""
# 用户功能
## 功能：登录
手机号密码登录。
- P0
""", encoding="utf-8")

    trd = tmp_path / "trd.md"
    trd.write_text("""
# API
POST /api/users/login
用户登录

### 请求参数
- phone: string, required
- password: string, required

### 响应
200: 成功
401: 失败
""", encoding="utf-8")

    output = str(tmp_path / "output.xmind")
    runner = CliRunner()
    result = runner.invoke(main, [
        "full", str(prd), str(trd),
        "--output", output,
    ])
    assert result.exit_code == 0
    import os
    assert os.path.exists(output)


def test_full_with_code_validation(tmp_path):
    prd = tmp_path / "prd.md"
    prd.write_text("## 功能：登录\n手机号密码登录\n- P0", encoding="utf-8")
    trd = tmp_path / "trd.md"
    trd.write_text("POST /api/users/login\n\n### 请求参数\n- phone: string, required", encoding="utf-8")

    # Create fake code directory
    code_dir = tmp_path / "src"
    code_dir.mkdir()
    (code_dir / "Login.java").write_text(
        '@PostMapping("/api/users/login")\npublic Result login(){}',
        encoding="utf-8",
    )

    output = str(tmp_path / "output.xmind")
    runner = CliRunner()
    result = runner.invoke(main, [
        "full", str(prd), str(trd),
        "--code", str(code_dir),
        "--output", output,
    ])
    assert result.exit_code == 0
    assert "代码与需求一致" in result.output
```

- [ ] **Step 4: Run tests**

```bash
cd tcgen && python -m pytest tests/test_cli.py -v
```

Expected: 3 passed

- [ ] **Step 5: End-to-end smoke test with real data**

```bash
cd tcgen && python -m tcgen.cli full \
  --prd "# 电商功能\n## 功能：商品浏览\n用户浏览商品列表\n- P0\n## 功能：下单\n用户下单购物\n- 规则：库存不足时阻止下单\n- P1" \
  --trd "GET /api/products\n商品列表\n### 请求参数\n- categoryId: number, optional\n### 响应\n200: 成功\n\nPOST /api/orders\n创建订单\n### 请求参数\n- productIds: array, required\n- addressId: number, required\n### 响应\n200: 成功" \
  --output /tmp/test_e2e_output.xmind
```

Expected: file created, exit code 0, ≥ 5 test cases summary

- [ ] **Step 6: Commit**

```bash
git add tcgen/
git commit -m "feat(tcgen): CLI — full pipeline with click"
```

---

### Task 12: Claude Code Skill

**Files:**
- Create: `.claude/skills/tc-gen.md`

**Interfaces:**
- Consumes: tcgen CLI from Task 11
- Produces: `/tc-gen` slash command in Claude Code

- [ ] **Step 1: Write Skill file**

Write `.claude/skills/tc-gen.md`:

```markdown
---
name: tc-gen
description: 从 PRD/TRD 文档生成 XMind 格式的结构化测试用例。支持 Markdown/飞书/语雀/Word 输入格式。
---

# TCGen — Test Case Generator

基于 PRD + TRD 文档生成测试用例，输出 XMind 思维导图格式。

## Usage

```
/tc-gen <PRD路径或URL> <TRD路径或URL> [--code <代码目录>] [--output <输出路径>]
```

## Examples

```bash
# 本地 Markdown 文档
/tc-gen docs/prd.md docs/trd.md

# 飞书文档 + 代码校验
/tc-gen https://xxx.feishu.cn/wiki/abc https://xxx.feishu.cn/wiki/def --code src/

# 指定输出路径
/tc-gen prd.md trd.md --output output/user_module.xmind
```

## Process

1. 识别文档格式（Markdown/飞书/语雀/Word），自动解析为统一 Markdown
2. 从 PRD 提取功能点和业务规则
3. 从 TRD 提取 API 接口、参数、状态机
4. 构建测试场景：接口测试 + 业务场景 + 异常边界
5. 如提供 --code，扫描代码校验需求与实现一致性
6. 展开为具体测试用例（编号、步骤、预期结果、优先级）
7. 输出 .xmind 文件

## Interactive Mode

当发现需求中有模糊不清的地方时，会主动提问以明确需求：
- 参数约束不明确时
- 状态流转规则不清晰时
- 业务规则有歧义时
- 多个文档信息冲突时

## Output

生成 XMind 文件，结构如下：
```
🎯 [模块名称] 功能测试用例
├── 📁 接口测试
│   ├── 📋 POST /api/users/login
│   │   ├── ✅ TC_xxx: 正向用例
│   │   ├── ❌ TC_xxx: 异常用例
│   │   └── 🔲 TC_xxx: 边界用例
├── 📁 业务场景 (E2E)
└── 📁 异常与边界
```

## Notes

- 代码仅作为辅助校验，不驱动用例生成
- 支持多文档混合解析（PRD 用飞书，TRD 用 Markdown）
- 如未安装 `tcgen` Python 包，先执行 `pip install -e tcgen/`
```

- [ ] **Step 2: Verify skill is detected**

```bash
ls -la .claude/skills/tc-gen.md
```

Expected: file exists

- [ ] **Step 3: Commit**

```bash
git add .claude/skills/tc-gen.md
git commit -m "feat(tcgen): Claude Code Skill /tc-gen"
```

---

### Task 13: Integration test with ecommerce project

**Files:**
- Create: `tcgen/tests/test_integration_ecommerce.py`

**Interfaces:**
- Consumes: Full pipeline from Tasks 1-11
- Produces: Integration test validating end-to-end with real project data

- [ ] **Step 1: Write integration test**

Write `tcgen/tests/test_integration_ecommerce.py`:

```python
"""Integration test: run full pipeline against ecommerce project docs."""

import os
from tcgen.parsers import MarkdownParser, merge_documents
from tcgen.analyzer import PRDAnalyzer, TRDAnalyzer, ScenarioBuilder, CodeValidator
from tcgen.generator import CaseDesigner, XMindWriter


ECOMMERCE_PRD = """
# 电商演示系统 PRD

## 功能：用户注册与登录
用户通过手机号注册账号，密码长度6-20位。登录成功后返回JWT token。
- 规则：手机号必须唯一
- 规则：密码必须包含字母和数字
- 规则：密码错误超过5次锁定30分钟
- P0

## 功能：商品浏览
用户可以浏览商品列表，按分类筛选，查看商品详情。
- P0

## 功能：购物车
用户可以将商品加入购物车，修改数量，删除商品。
购物车与用户绑定。
- P1

## 功能：订单流程
用户下单→付款→商家发货→用户确认收货。
- 规则：库存不足时阻止下单
- 规则：未付款订单30分钟自动取消
- P0

## 功能：退款流程
用户可对已付款未发货的订单申请退款。
管理员审核后退款。
- 规则：已发货订单不可退款
- 规则：同一订单不可重复申请退款
- P1

## 功能：管理后台
管理员可以管理商品、订单、退款审核。
- P2
"""

ECOMMERCE_TRD = """
# 电商演示系统 TRD

## 公开接口

POST /api/users/register
用户注册。

### 请求参数
- phone: string, required, 手机号11位
- password: string, required, 6-20位
- confirmPassword: string, required
- username: string, optional

### 响应
200: 注册成功
400: 参数错误

POST /api/users/login
用户登录，返回JWT token。

### 请求参数
- phone: string, required
- password: string, required

### 响应
200: 登录成功，返回token
401: 密码错误

GET /api/products
商品列表，支持分页和分类筛选。

### 请求参数
- categoryId: number, optional
- page: number, optional
- size: number, optional

### 响应
200: 成功，返回商品列表

GET /api/categories/tree
分类树。

### 响应
200: 成功

## 需认证接口

POST /api/cart/items
加入购物车。

### 请求参数
- productId: number, required
- quantity: number, required

### 响应
200: 成功

GET /api/cart/items
查看购物车。

### 响应
200: 成功

POST /api/orders
创建订单。

### 请求参数
- productIds: array, required
- addressId: number, required

### 响应
200: 成功

## 订单状态机

### 状态流转
PENDING_PAYMENT -> PAID: 付款
PAID -> SHIPPED: 发货
SHIPPED -> COMPLETED: 确认收货
PENDING_PAYMENT -> CANCELLED: 取消订单
PAID -> REFUNDING: 申请退款
REFUNDING -> REFUNDED: 退款通过
REFUNDING -> PAID: 退款驳回

## 管理员接口

PUT /api/admin/orders/{id}/ship
管理员发货。

PUT /api/admin/refunds/{id}/approve
退款审核通过。

PUT /api/admin/refunds/{id}/reject
退款审核驳回。
"""


class TestEcommerceIntegration:
    def test_full_pipeline(self, tmp_path):
        """End-to-end: PRD + TRD → XMind for ecommerce system."""
        # Parse
        prd_md = MarkdownParser().parse(ECOMMERCE_PRD)
        trd_md = MarkdownParser().parse(ECOMMERCE_TRD)

        # Analyze
        features = PRDAnalyzer().analyze(prd_md)
        apis = TRDAnalyzer().analyze(trd_md)

        # Build scenarios
        scenarios = ScenarioBuilder().build(features, apis)
        assert len(scenarios) > 0

        # Design cases
        scenarios = CaseDesigner().design(scenarios)
        total = sum(len(s.test_cases) for s in scenarios)

        # Verify minimum coverage (spec requires ≥ 30)
        assert total >= 30, f"Expected ≥ 30 test cases, got {total}"

        # Write XMind
        output = str(tmp_path / "ecommerce_testcases.xmind")
        XMindWriter().write(scenarios, output, "电商演示系统")
        assert os.path.exists(output)

    def test_api_extraction_completeness(self):
        """Verify ≥ 90% of APIs in TRD are extracted."""
        trd_md = MarkdownParser().parse(ECOMMERCE_TRD)
        apis = TRDAnalyzer().analyze(trd_md)

        # We defined 10+ APIs in the TRD
        assert len(apis) >= 10, f"Expected ≥ 10 APIs extracted, got {len(apis)}"

    def test_code_validation_with_ecommerce(self):
        """Run code validator against actual ecommerce backend code."""
        features = PRDAnalyzer().analyze(MarkdownParser().parse(ECOMMERCE_PRD))
        apis = TRDAnalyzer().analyze(MarkdownParser().parse(ECOMMERCE_TRD))

        # Path to actual ecommerce backend code
        code_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "ecommerce", "src"
        )
        if os.path.isdir(code_path):
            report = CodeValidator().validate(features, apis, code_path)
            # Should find most routes in code
            assert len(report.missing_in_code) < len(apis), (
                "Too many unmatched routes — validator may have issues"
            )
```

- [ ] **Step 2: Run integration test**

```bash
cd tcgen && python -m pytest tests/test_integration_ecommerce.py -v
```

Expected: 2-3 passed (code validation may skip if directory not found)

- [ ] **Step 3: Run all tests**

```bash
cd tcgen && python -m pytest tests/ -v
```

Expected: all tests pass (~35+ tests)

- [ ] **Step 4: Install package in development mode**

```bash
cd tcgen && pip install -e .
tcgen --help
```

Expected: CLI help output displayed

- [ ] **Step 5: Commit**

```bash
git add tcgen/
git commit -m "test(tcgen): ecommerce integration test and final wiring"
```

---

## Verification Checklist

After all tasks complete, verify:

- [ ] `pip install -e tcgen/` succeeds
- [ ] `tcgen --help` shows all subcommands
- [ ] `tcgen full prd.md trd.md -o output.xmind` produces valid .xmind
- [ ] All tests pass: `cd tcgen && python -m pytest tests/`
- [ ] `/tc-gen` skill is available in Claude Code: `.claude/skills/tc-gen.md` exists
- [ ] Integration test generates ≥ 30 test cases from ecommerce PRD+TRD
- [ ] API extraction rate ≥ 90% for known TRD
- [ ] Code validator finds spec/code mismatches without crashing
