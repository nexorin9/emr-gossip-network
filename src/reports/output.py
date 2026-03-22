"""Multi-format Report Output Module.

This module handles exporting gossip reports to various formats:
- JSON: structured data for programmatic access
- Markdown: human-readable text format
- HTML: styled web report with collapsible sections
- Console: colored terminal output using rich
- GEXF: graph format for Gephi visualization
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich.tree import Tree


# ---------------------------------------------------------------------------
# JSON Output
# ---------------------------------------------------------------------------

def output_json(report: Dict[str, Any], path: Union[str, Path]) -> None:
    """Output report as JSON format.

    Args:
        report: Report dictionary from GossipReportGenerator
        path: Output file path
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------------------
# Markdown Output
# ---------------------------------------------------------------------------

def output_markdown(report: Dict[str, Any], path: Union[str, Path]) -> None:
    """Output report as Markdown format.

    Args:
        report: Report dictionary from GossipReportGenerator
        path: Output file path
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    lines = []

    # Determine report type and format accordingly
    if "patient_id" in report and "contradictions" in report:
        lines.extend(_format_patient_markdown(report))
    elif "department" in report:
        lines.extend(_format_department_markdown(report))
    elif "total_patients" in report:
        lines.extend(_format_global_markdown(report))
    else:
        lines.append("# 八卦报告\n")
        lines.append(report.get("gossip", str(report)))

    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def _format_patient_markdown(report: Dict[str, Any]) -> List[str]:
    """Format a patient gossip report as Markdown."""
    lines = []
    patient_id = report.get("patient_id", "Unknown")

    lines.append(f"# 患者八卦报告: {patient_id}")
    lines.append("")
    lines.append(f"**生成时间**: {report.get('timestamp', datetime.now().isoformat())}")
    lines.append("")

    # Summary
    lines.append("## 八卦摘要")
    lines.append("")
    lines.append(report.get("gossip", ""))
    lines.append("")

    # Statistics
    total = report.get("total_contradictions", 0)
    critical = report.get("critical_count", 0)
    warning = report.get("warning_count", 0)

    if total > 0:
        lines.append("## 矛盾统计")
        lines.append("")
        lines.append(f"- 总矛盾数: {total}")
        lines.append(f"- 严重: {critical}")
        lines.append(f"- 警告: {warning}")
        lines.append("")

        # By type
        type_counts = report.get("contradiction_types", {})
        if type_counts:
            lines.append("### 按类型分布")
            lines.append("")
            for ctype, count in type_counts.items():
                lines.append(f"- {ctype}: {count}")
            lines.append("")
    else:
        lines.append("✅ 未发现任何矛盾！")
        lines.append("")

    # Conversations
    conversations = report.get("conversations", [])
    if conversations:
        lines.append("## 八卦详情")
        lines.append("")
        for i, conv in enumerate(conversations, 1):
            lines.append(f"### 八卦 #{i}")
            lines.append("")
            lines.append("```")
            lines.append(conv)
            lines.append("```")
            lines.append("")

    # Raw contradictions
    contradictions = report.get("contradictions", [])
    if contradictions:
        lines.append("## 原始矛盾数据")
        lines.append("")
        for i, contr in enumerate(contradictions, 1):
            lines.append(f"### 矛盾 #{i}")
            lines.append("")
            lines.append(f"- **类型**: {contr.get('type', 'unknown')}")
            lines.append(f"- **严重程度**: {contr.get('severity', 'unknown')}")
            lines.append(f"- **描述**: {contr.get('description', '')}")
            lines.append("")
            # Add type-specific fields
            for key, value in contr.items():
                if key not in ("type", "severity", "description", "patient_id") and value:
                    lines.append(f"- **{key}**: {value}")
            lines.append("")

    return lines


def _format_department_markdown(report: Dict[str, Any]) -> List[str]:
    """Format a department gossip report as Markdown."""
    lines = []
    dept = report.get("department", "Unknown")

    lines.append(f"# 科室八卦报告: {dept}")
    lines.append("")
    lines.append(f"**生成时间**: {report.get('timestamp', datetime.now().isoformat())}")
    lines.append("")

    lines.append("## 八卦摘要")
    lines.append("")
    lines.append(report.get("gossip", ""))
    lines.append("")

    lines.append(f"**总矛盾数**: {report.get('total_contradictions', 0)}")
    lines.append(f"**涉及患者数**: {report.get('affected_patients', 0)}")
    lines.append("")

    patients = report.get("patients", [])
    if patients:
        lines.append("## 患者详情")
        lines.append("")
        for p in patients:
            lines.append(f"### {p.get('patient_id', 'Unknown')}")
            lines.append("")
            lines.append(p.get("gossip", ""))
            lines.append("")
            lines.append(f"详情: {p.get('details', '')}")
            lines.append("")

    return lines


def _format_global_markdown(report: Dict[str, Any]) -> List[str]:
    """Format a global gossip report as Markdown."""
    lines = []

    lines.append("# 全局八卦报告")
    lines.append("")
    lines.append(f"**生成时间**: {report.get('timestamp', datetime.now().isoformat())}")
    lines.append("")

    lines.append("## 八卦摘要")
    lines.append("")
    # gossip field may contain multiline text
    gossip_text = report.get("gossip", "")
    if isinstance(gossip_text, str):
        lines.append(gossip_text)
    else:
        lines.append(str(gossip_text))
    lines.append("")

    # Statistics
    total_patients = report.get("total_patients", 0)
    total_contradictions = report.get("total_contradictions", 0)

    lines.append("## 统计概览")
    lines.append("")
    lines.append(f"- 分析患者数: {total_patients}")
    lines.append(f"- 发现矛盾总数: {total_contradictions}")
    lines.append("")

    # By severity
    by_severity = report.get("by_severity", {})
    if by_severity:
        lines.append("### 按严重程度")
        lines.append("")
        lines.append(f"- 严重 (Critical): {by_severity.get('critical', 0)}")
        lines.append(f"- 警告 (Warning): {by_severity.get('warning', 0)}")
        lines.append(f"- 信息 (Info): {by_severity.get('info', 0)}")
        lines.append("")

    # By type
    by_type = report.get("by_type", {})
    if by_type:
        lines.append("### 按类型分布")
        lines.append("")
        for ctype, count in by_type.items():
            lines.append(f"- {ctype}: {count}")
        lines.append("")

    # Top patients
    top_patients = report.get("top_patients", [])
    if top_patients:
        lines.append("### 高风险患者")
        lines.append("")
        lines.append("| 患者ID | 风险评分 |")
        lines.append("|--------|----------|")
        for p in top_patients:
            lines.append(f"| {p.get('patient_id', 'Unknown')} | {p.get('score', 0)} |")
        lines.append("")

    # Top departments
    top_departments = report.get("top_departments", [])
    if top_departments:
        lines.append("### 高矛盾科室")
        lines.append("")
        lines.append("| 科室 | 矛盾数 |")
        lines.append("|------|--------|")
        for d in top_departments:
            lines.append(f"| {d.get('department', 'Unknown')} | {d.get('count', 0)} |")
        lines.append("")

    return lines


# ---------------------------------------------------------------------------
# HTML Output
# ---------------------------------------------------------------------------

def output_html(report: Dict[str, Any], path: Union[str, Path]) -> None:
    """Output report as HTML format with styles and collapsible sections.

    Args:
        report: Report dictionary from GossipReportGenerator
        path: Output file path
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    html_content = _build_html_report(report)

    with open(path, "w", encoding="utf-8") as f:
        f.write(html_content)


def _build_html_report(report: Dict[str, Any]) -> str:
    """Build complete HTML report."""
    # Determine report type
    if "patient_id" in report and "contradictions" in report:
        title = f"患者八卦报告: {report.get('patient_id', 'Unknown')}"
        content = _build_patient_html(report)
    elif "department" in report:
        title = f"科室八卦报告: {report.get('department', 'Unknown')}"
        content = _build_department_html(report)
    elif "total_patients" in report:
        title = "全局八卦报告"
        content = _build_global_html(report)
    else:
        title = "八卦报告"
        content = f"<p>{report.get('gossip', str(report))}</p>"

    timestamp = report.get('timestamp', datetime.now().isoformat())

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <style>
        :root {{
            --bg-color: #f5f5f5;
            --card-bg: #ffffff;
            --text-color: #333;
            --accent-critical: #dc3545;
            --accent-warning: #ffc107;
            --accent-info: #17a2b8;
            --accent-success: #28a745;
            --border-color: #ddd;
            --shadow: 0 2px 8px rgba(0,0,0,0.1);
        }}

        * {{ box-sizing: border-box; margin: 0; padding: 0; }}

        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            background: var(--bg-color);
            color: var(--text-color);
            line-height: 1.6;
            padding: 20px;
        }}

        .container {{ max-width: 1000px; margin: 0 auto; }}

        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 12px;
            margin-bottom: 20px;
            box-shadow: var(--shadow);
        }}

        .header h1 {{ font-size: 1.8em; margin-bottom: 8px; }}
        .header .timestamp {{ opacity: 0.85; font-size: 0.9em; }}

        .card {{
            background: var(--card-bg);
            border-radius: 12px;
            padding: 24px;
            margin-bottom: 16px;
            box-shadow: var(--shadow);
        }}

        .card h2 {{
            font-size: 1.3em;
            margin-bottom: 16px;
            padding-bottom: 8px;
            border-bottom: 2px solid var(--border-color);
        }}

        .gossip-summary {{
            font-size: 1.1em;
            line-height: 1.8;
            white-space: pre-wrap;
            padding: 16px;
            background: #f8f9fa;
            border-radius: 8px;
            border-left: 4px solid #667eea;
        }}

        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 12px;
            margin-bottom: 16px;
        }}

        .stat-card {{
            padding: 16px;
            border-radius: 8px;
            text-align: center;
            font-weight: bold;
        }}

        .stat-critical {{ background: #f8d7da; color: #721c24; }}
        .stat-warning {{ background: #fff3cd; color: #856404; }}
        .stat-info {{ background: #d1ecf1; color: #0c5460; }}
        .stat-total {{ background: #e2e3e5; color: #383d41; }}

        .severity-critical {{ color: var(--accent-critical); font-weight: bold; }}
        .severity-warning {{ color: var(--accent-warning); font-weight: bold; }}
        .severity-info {{ color: var(--accent-info); font-weight: bold; }}

        .collapsible {{
            background: #f8f9fa;
            border: 1px solid var(--border-color);
            border-radius: 8px;
            margin-bottom: 8px;
            overflow: hidden;
        }}

        .collapsible-header {{
            padding: 12px 16px;
            cursor: pointer;
            display: flex;
            justify-content: space-between;
            align-items: center;
            user-select: none;
            transition: background 0.2s;
        }}

        .collapsible-header:hover {{ background: #e9ecef; }}

        .collapsible-header .type-badge {{
            display: inline-block;
            padding: 2px 8px;
            border-radius: 4px;
            font-size: 0.85em;
            margin-right: 8px;
        }}

        .badge-critical {{ background: var(--accent-critical); color: white; }}
        .badge-warning {{ background: var(--accent-warning); color: #333; }}
        .badge-info {{ background: var(--accent-info); color: white; }}

        .collapsible-header .toggle-icon {{
            transition: transform 0.2s;
        }}

        .collapsible-header.open .toggle-icon {{ transform: rotate(180deg); }}

        .collapsible-content {{
            max-height: 0;
            overflow: hidden;
            transition: max-height 0.3s ease-out;
            padding: 0 16px;
        }}

        .collapsible-content.open {{ max-height: 1000px; padding: 12px 16px; }}

        .collapsible-content .detail-row {{
            display: flex;
            padding: 6px 0;
            border-bottom: 1px solid #eee;
            font-size: 0.9em;
        }}

        .collapsible-content .detail-row:last-child {{ border-bottom: none; }}
        .collapsible-content .detail-key {{ font-weight: bold; min-width: 120px; color: #555; }}

        .timeline {{
            position: relative;
            padding-left: 24px;
            margin: 16px 0;
        }}

        .timeline::before {{
            content: '';
            position: absolute;
            left: 8px;
            top: 0;
            bottom: 0;
            width: 2px;
            background: #ddd;
        }}

        .timeline-item {{
            position: relative;
            padding-bottom: 16px;
        }}

        .timeline-item::before {{
            content: '';
            position: absolute;
            left: -20px;
            top: 6px;
            width: 10px;
            height: 10px;
            border-radius: 50%;
            background: #667eea;
            border: 2px solid white;
        }}

        .table {{
            width: 100%;
            border-collapse: collapse;
            margin: 16px 0;
        }}

        .table th, .table td {{
            padding: 10px 12px;
            text-align: left;
            border-bottom: 1px solid var(--border-color);
        }}

        .table th {{ background: #f8f9fa; font-weight: 600; }}
        .table tr:hover {{ background: #f8f9fa; }}

        .empty-state {{
            text-align: center;
            padding: 40px;
            color: var(--accent-success);
            font-size: 1.2em;
        }}

        .conversation-bubble {{
            background: #f0f0f0;
            border-radius: 16px;
            padding: 16px;
            margin: 12px 0;
            white-space: pre-wrap;
            font-size: 0.95em;
        }}

        .footer {{
            text-align: center;
            padding: 20px;
            color: #888;
            font-size: 0.85em;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>{title}</h1>
            <div class="timestamp">生成时间: {timestamp}</div>
        </div>
        {content}
        <div class="footer">
            由 EMR Gossip Network 生成 | 病历八卦网络
        </div>
    </div>
    <script>
        document.querySelectorAll('.collapsible-header').forEach(header => {{
            header.addEventListener('click', () => {{
                const content = header.nextElementSibling;
                const isOpen = content.classList.contains('open');
                content.classList.toggle('open');
                header.classList.toggle('open');
            }});
        }});
    </script>
</body>
</html>"""


def _build_patient_html(report: Dict[str, Any]) -> str:
    """Build HTML content for a patient report."""
    parts = []

    # Summary card
    parts.append('<div class="card">')
    parts.append('<h2>八卦摘要</h2>')
    parts.append(f'<div class="gossip-summary">{_escape_html(report.get("gossip", ""))}</div>')
    parts.append('</div>')

    # Stats
    total = report.get("total_contradictions", 0)
    if total > 0:
        parts.append('<div class="card">')
        parts.append('<h2>矛盾统计</h2>')
        parts.append('<div class="stats-grid">')
        parts.append(f'<div class="stat-card stat-total">总矛盾: {total}</div>')
        parts.append(f'<div class="stat-card stat-critical">严重: {report.get("critical_count", 0)}</div>')
        parts.append(f'<div class="stat-card stat-warning">警告: {report.get("warning_count", 0)}</div>')
        parts.append('</div>')

        # By type
        type_counts = report.get("contradiction_types", {})
        if type_counts:
            parts.append('<table class="table">')
            parts.append('<tr><th>类型</th><th>数量</th></tr>')
            for ctype, count in type_counts.items():
                parts.append(f'<tr><td>{ctype}</td><td>{count}</td></tr>')
            parts.append('</table>')
        parts.append('</div>')

        # Contradictions list
        contradictions = report.get("contradictions", [])
        if contradictions:
            parts.append('<div class="card">')
            parts.append('<h2>矛盾详情</h2>')
            for i, contr in enumerate(contradictions):
                severity = contr.get("severity", "info")
                badge_class = f"badge-{severity}" if severity != "info" else "badge-info"
                parts.append('<div class="collapsible">')
                parts.append(f'<div class="collapsible-header">')
                parts.append(f'<span><span class="type-badge {badge_class}">{severity.upper()}</span>{_escape_html(contr.get("description", ""))[:80]}...</span>')
                parts.append('<span class="toggle-icon">▼</span>')
                parts.append('</div>')
                parts.append('<div class="collapsible-content">')
                for key, value in contr.items():
                    if value:
                        parts.append(f'<div class="detail-row"><span class="detail-key">{key}:</span><span>{_escape_html(str(value))}</span></div>')
                parts.append('</div>')
                parts.append('</div>')
            parts.append('</div>')
    else:
        parts.append('<div class="card"><div class="empty-state">✅ 未发现任何矛盾！</div></div>')

    return "\n".join(parts)


def _build_department_html(report: Dict[str, Any]) -> str:
    """Build HTML content for a department report."""
    parts = []

    parts.append('<div class="card">')
    parts.append('<h2>八卦摘要</h2>')
    parts.append(f'<div class="gossip-summary">{_escape_html(report.get("gossip", ""))}</div>')
    parts.append('</div>')

    parts.append('<div class="card">')
    parts.append('<h2>统计</h2>')
    parts.append(f'<p>总矛盾数: <strong>{report.get("total_contradictions", 0)}</strong></p>')
    parts.append(f'<p>涉及患者: <strong>{report.get("affected_patients", 0)}</strong></p>')
    parts.append('</div>')

    patients = report.get("patients", [])
    if patients:
        parts.append('<div class="card">')
        parts.append('<h2>患者列表</h2>')
        for p in patients:
            parts.append('<div class="conversation-bubble">')
            parts.append(f'<strong>{_escape_html(p.get("patient_id", "Unknown"))}:</strong> {_escape_html(p.get("gossip", ""))}')
            parts.append(f'<br><small>{_escape_html(p.get("details", ""))}</small>')
            parts.append('</div>')
        parts.append('</div>')

    return "\n".join(parts)


def _build_global_html(report: Dict[str, Any]) -> str:
    """Build HTML content for a global report."""
    parts = []

    parts.append('<div class="card">')
    parts.append('<h2>八卦摘要</h2>')
    gossip_text = report.get("gossip", "")
    if isinstance(gossip_text, str):
        parts.append(f'<div class="gossip-summary">{_escape_html(gossip_text)}</div>')
    else:
        parts.append(f'<div class="gossip-summary">{_escape_html(str(gossip_text))}</div>')
    parts.append('</div>')

    # Stats
    parts.append('<div class="card">')
    parts.append('<h2>统计概览</h2>')
    parts.append('<div class="stats-grid">')
    parts.append(f'<div class="stat-card stat-total">患者数: {report.get("total_patients", 0)}</div>')
    parts.append(f'<div class="stat-card stat-total">矛盾总数: {report.get("total_contradictions", 0)}</div>')
    by_severity = report.get("by_severity", {})
    parts.append(f'<div class="stat-card stat-critical">严重: {by_severity.get("critical", 0)}</div>')
    parts.append(f'<div class="stat-card stat-warning">警告: {by_severity.get("warning", 0)}</div>')
    parts.append('</div>')
    parts.append('</div>')

    # By type
    by_type = report.get("by_type", {})
    if by_type:
        parts.append('<div class="card">')
        parts.append('<h2>按类型分布</h2>')
        parts.append('<table class="table">')
        parts.append('<tr><th>类型</th><th>数量</th></tr>')
        for ctype, count in by_type.items():
            parts.append(f'<tr><td>{ctype}</td><td>{count}</td></tr>')
        parts.append('</table>')
        parts.append('</div>')

    # Top patients
    top_patients = report.get("top_patients", [])
    if top_patients:
        parts.append('<div class="card">')
        parts.append('<h2>高风险患者 TOP 5</h2>')
        parts.append('<table class="table">')
        parts.append('<tr><th>患者ID</th><th>风险评分</th></tr>')
        for p in top_patients:
            parts.append(f'<tr><td>{_escape_html(p.get("patient_id", "Unknown"))}</td><td>{p.get("score", 0)}</td></tr>')
        parts.append('</table>')
        parts.append('</div>')

    # Top departments
    top_departments = report.get("top_departments", [])
    if top_departments:
        parts.append('<div class="card">')
        parts.append('<h2>高矛盾科室 TOP 5</h2>')
        parts.append('<table class="table">')
        parts.append('<tr><th>科室</th><th>矛盾数</th></tr>')
        for d in top_departments:
            parts.append(f'<tr><td>{_escape_html(d.get("department", "Unknown"))}</td><td>{d.get("count", 0)}</td></tr>')
        parts.append('</table>')
        parts.append('</div>')

    return "\n".join(parts)


def _escape_html(text: str) -> str:
    """Escape HTML special characters."""
    return (text
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#39;"))


# ---------------------------------------------------------------------------
# Console Output (Rich)
# ---------------------------------------------------------------------------

def output_console(report: Dict[str, Any]) -> None:
    """Output colored report to console using rich.

    Args:
        report: Report dictionary from GossipReportGenerator
    """
    console = Console()

    if "patient_id" in report and "contradictions" in report:
        _console_patient_report(console, report)
    elif "department" in report:
        _console_department_report(console, report)
    elif "total_patients" in report:
        _console_global_report(console, report)
    else:
        console.print(Panel(report.get("gossip", str(report)), title="八卦报告", border_style="blue"))


def _console_patient_report(console: Console, report: Dict[str, Any]) -> None:
    """Output patient report to console."""
    patient_id = report.get("patient_id", "Unknown")
    total = report.get("total_contradictions", 0)

    console.print(Panel(
        f"[bold cyan]患者:[/bold cyan] {patient_id}\n"
        f"[bold]生成时间:[/bold] {report.get('timestamp', '')}",
        title=f"患者八卦报告", border_style="blue"
    ))

    console.print()
    console.print(Panel(
        report.get("gossip", ""),
        title="[bold]八卦摘要[/bold]",
        border_style="green" if total == 0 else "yellow",
        padding=(1, 2)
    ))

    if total > 0:
        # Stats table
        table = Table(show_header=True, header_style="bold")
        table.add_column("指标", style="cyan")
        table.add_column("数量", style="magenta")
        table.add_row("总矛盾数", str(total))
        table.add_row("严重", str(report.get("critical_count", 0)), style="red")
        table.add_row("警告", str(report.get("warning_count", 0)), style="yellow")
        console.print(table)

        # Type breakdown
        type_counts = report.get("contradiction_types", {})
        if type_counts:
            console.print("\n[bold]按类型分布:[/bold]")
            for ctype, count in type_counts.items():
                console.print(f"  • {ctype}: [cyan]{count}[/cyan]")

        # Contradictions
        console.print("\n[bold]矛盾详情:[/bold]")
        contradictions = report.get("contradictions", [])
        for i, contr in enumerate(contradictions, 1):
            sev = contr.get("severity", "info")
            sev_style = "red" if sev == "critical" else ("yellow" if sev == "warning" else "blue")
            console.print(f"\n[bold cyan]#[/bold cyan] {i}. [{sev_style}]{sev.upper()}[/{sev_style}] {contr.get('description', '')}")

            # Show key details
            for key in ["type", "department_1", "department_2", "medication", "diagnosis", "days_before", "days_after_discharge", "time_difference_minutes"]:
                val = contr.get(key)
                if val:
                    console.print(f"   • {key}: {val}")
    else:
        console.print("\n[bold green]✅ 未发现任何矛盾！[/bold green]")


def _console_department_report(console: Console, report: Dict[str, Any]) -> None:
    """Output department report to console."""
    dept = report.get("department", "Unknown")

    console.print(Panel(
        f"[bold cyan]科室:[/bold cyan] {dept}",
        title="科室八卦报告", border_style="blue"
    ))

    console.print()
    console.print(Panel(
        report.get("gossip", ""),
        title="八卦摘要", border_style="green"
    ))

    console.print(f"\n总矛盾数: [cyan]{report.get('total_contradictions', 0)}[/cyan]")
    console.print(f"涉及患者: [cyan]{report.get('affected_patients', 0)}[/cyan]")

    patients = report.get("patients", [])
    if patients:
        console.print("\n[bold]患者详情:[/bold]")
        for p in patients:
            console.print(f"\n  👤 {p.get('patient_id', 'Unknown')}: {p.get('gossip', '')}")
            console.print(f"     详情: {p.get('details', '')}")


def _console_global_report(console: Console, report: Dict[str, Any]) -> None:
    """Output global report to console."""
    console.print(Panel(
        "[bold]全局八卦报告[/bold]",
        title="EMR Gossip Network", border_style="blue"
    ))

    console.print()
    gossip_text = report.get("gossip", "")
    if isinstance(gossip_text, str):
        console.print(Panel(gossip_text, title="八卦摘要", border_style="green", padding=(1, 2)))
    else:
        console.print(Panel(str(gossip_text), title="八卦摘要", border_style="green", padding=(1, 2)))

    # Stats
    console.print()
    table = Table(show_header=True, header_style="bold")
    table.add_column("指标", style="cyan")
    table.add_column("数值", style="magenta")

    by_severity = report.get("by_severity", {})
    table.add_row("分析患者数", str(report.get("total_patients", 0)))
    table.add_row("矛盾总数", str(report.get("total_contradictions", 0)))
    table.add_row("严重 (Critical)", str(by_severity.get("critical", 0)), style="red")
    table.add_row("警告 (Warning)", str(by_severity.get("warning", 0)), style="yellow")
    table.add_row("信息 (Info)", str(by_severity.get("info", 0)), style="blue")
    console.print(table)

    # By type
    by_type = report.get("by_type", {})
    if by_type:
        console.print("\n[bold]按类型分布:[/bold]")
        for ctype, count in by_type.items():
            console.print(f"  • {ctype}: [cyan]{count}[/cyan]")

    # Top patients
    top_patients = report.get("top_patients", [])
    if top_patients:
        console.print("\n[bold]高风险患者 TOP 5:[/bold]")
        for p in top_patients:
            console.print(f"  • {p.get('patient_id', 'Unknown')}: 评分 [yellow]{p.get('score', 0)}[/yellow]")

    # Top departments
    top_departments = report.get("top_departments", [])
    if top_departments:
        console.print("\n[bold]高矛盾科室 TOP 5:[/bold]")
        for d in top_departments:
            console.print(f"  • {d.get('department', 'Unknown')}: [cyan]{d.get('count', 0)}[/cyan] 条矛盾")


# ---------------------------------------------------------------------------
# GEXF Output (for Gephi)
# ---------------------------------------------------------------------------

def output_gexf(contradictions: Union[Dict[str, List[Dict[str, Any]]], List[Dict[str, Any]]], path: Union[str, Path]) -> None:
    """Output contradictions as a GEXF graph file for Gephi visualization.

    Builds a graph where:
    - Patient nodes are central
    - Contradiction details (departments, diagnoses, medications) are connected nodes
    - Edges represent relationships and carry severity/type attributes

    Args:
        contradictions: Either a dict mapping patient_ids to contradiction lists,
                       or a flat list of contradiction dicts
        path: Output file path for the GEXF file
    """
    import networkx as nx

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    G = nx.DiGraph()

    # Normalize input to a dict of patient_id -> list
    if isinstance(contradictions, list):
        # Flat list - group by patient_id
        by_patient: Dict[str, List[Dict[str, Any]]] = {}
        for contr in contradictions:
            pid = contr.get("patient_id", "Unknown")
            by_patient.setdefault(pid, []).append(contr)
        contradiction_dict = by_patient
    else:
        contradiction_dict = contradictions

    # Build nodes and edges
    for patient_id, contrs in contradiction_dict.items():
        # Add patient node
        G.add_node(patient_id, node_type="patient", label=patient_id)

        for contr in contrs:
            ctype = contr.get("type", "unknown")
            severity = contr.get("severity", "info")
            desc = contr.get("description", "")

            # Add type-specific connected nodes
            if ctype == "department_conflict":
                dept1 = contr.get("department_1", "")
                dept2 = contr.get("department_2", "")
                if dept1:
                    G.add_node(f"dept_{dept1}", node_type="department", label=dept1)
                    G.add_edge(patient_id, f"dept_{dept1}", edge_type="visited", severity=severity, description=desc)
                if dept2:
                    G.add_node(f"dept_{dept2}", node_type="department", label=dept2)
                    G.add_edge(patient_id, f"dept_{dept2}", edge_type="visited", severity=severity, description=desc)

            elif ctype == "temporal":
                med = contr.get("medication", "")
                diag = contr.get("diagnosis", "")
                if med:
                    G.add_node(f"med_{med}", node_type="medication", label=med)
                    G.add_edge(patient_id, f"med_{med}", edge_type="prescribed_before_diagnosis", severity=severity, description=desc)
                if diag:
                    G.add_node(f"diag_{diag}", node_type="diagnosis", label=diag)
                    G.add_edge(patient_id, f"diag_{diag}", edge_type="diagnosed", severity=severity, description=desc)

            elif ctype == "medication_duration":
                med = contr.get("medication", "")
                if med:
                    G.add_node(f"med_{med}", node_type="medication", label=med)
                    G.add_edge(patient_id, f"med_{med}", edge_type="duration_anomaly", severity=severity, description=desc)

            elif ctype == "repeated_diagnosis":
                pos = contr.get("positive_diagnosis", "")
                neg = contr.get("negative_diagnosis", "")
                if pos:
                    G.add_node(f"diag_{pos}", node_type="diagnosis", label=pos)
                    G.add_edge(patient_id, f"diag_{pos}", edge_type="contradiction_positive", severity=severity, description=desc)
                if neg:
                    G.add_node(f"diag_{neg}", node_type="diagnosis", label=neg)
                    G.add_edge(patient_id, f"diag_{neg}", edge_type="contradiction_negative", severity=severity, description=desc)

            # Generic fallback
            else:
                if desc:
                    desc_node = f"desc_{hash(desc) % 100000}"
                    G.add_node(desc_node, node_type="contradiction", label=desc[:50])
                    G.add_edge(patient_id, desc_node, edge_type=ctype, severity=severity, description=desc)

    # Write GEXF
    nx.write_gexf(G, path)
