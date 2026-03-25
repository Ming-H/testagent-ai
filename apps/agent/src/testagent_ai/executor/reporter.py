"""
Report generator module for test execution results
"""

from typing import Dict, List, Optional, Any
from datetime import datetime
from pathlib import Path
import logging
import json

from testagent_ai.core.models import (
    ExecutionResult,
    ExecutionStepResult,
    TestStatus,
)

logger = logging.getLogger(__name__)


class ReportGenerator:
    """
    Generates test reports in multiple formats.
    Supports HTML, JSON, Markdown, and JUnit XML.
    """

    def __init__(self, output_dir: str = "./reports"):
        """
        Initialize the report generator.

        Args:
            output_dir: Directory to save reports
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate_html_report(
        self,
        results: List[ExecutionResult],
        title: str = "Test Execution Report",
    ) -> str:
        """
        Generate an HTML report.

        Args:
            results: List of execution results
            title: Report title

        Returns:
            Path to generated HTML file
        """
        summary = self._calculate_summary(results)

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            line-height: 1.6;
            color: #333;
            background: #f5f5f5;
            padding: 20px;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            overflow: hidden;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
        }}
        .header h1 {{ font-size: 24px; margin-bottom: 10px; }}
        .header .timestamp {{ opacity: 0.8; }}
        .summary {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 20px;
            padding: 30px;
            background: #f8f9fa;
        }}
        .summary-card {{
            text-align: center;
            padding: 20px;
            background: white;
            border-radius: 8px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        }}
        .summary-card .number {{
            font-size: 36px;
            font-weight: bold;
            margin-bottom: 5px;
        }}
        .summary-card .label {{ color: #666; font-size: 14px; }}
        .passed {{ color: #28a745; }}
        .failed {{ color: #dc3545; }}
        .skipped {{ color: #ffc107; }}
        .content {{ padding: 30px; }}
        .test-result {{
            border: 1px solid #e0e0e0;
            border-radius: 8px;
            margin-bottom: 20px;
            overflow: hidden;
        }}
        .test-header {{
            padding: 15px 20px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            cursor: pointer;
        }}
        .test-header.passed {{ background: #d4edda; }}
        .test-header.failed {{ background: #f8d7da; }}
        .test-header.skipped {{ background: #fff3cd; }}
        .test-header .name {{ font-weight: 600; }}
        .test-header .status {{
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 12px;
            font-weight: 600;
        }}
        .status.passed {{ background: #28a745; color: white; }}
        .status.failed {{ background: #dc3545; color: white; }}
        .status.skipped {{ background: #ffc107; color: #333; }}
        .test-body {{
            padding: 20px;
            display: none;
            background: #fafafa;
        }}
        .test-body.active {{ display: block; }}
        .step {{
            display: flex;
            align-items: center;
            padding: 10px;
            border-bottom: 1px solid #eee;
        }}
        .step:last-child {{ border-bottom: none; }}
        .step-icon {{
            width: 24px;
            height: 24px;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            margin-right: 12px;
            font-size: 12px;
        }}
        .step-icon.passed {{ background: #28a745; color: white; }}
        .step-icon.failed {{ background: #dc3545; color: white; }}
        .step-details {{ flex: 1; }}
        .step-name {{ font-weight: 500; }}
        .step-duration {{ color: #666; font-size: 12px; }}
        .error-message {{
            background: #fff;
            border: 1px solid #dc3545;
            border-radius: 4px;
            padding: 10px;
            margin-top: 10px;
            font-family: monospace;
            font-size: 12px;
            color: #dc3545;
        }}
        .screenshot {{
            margin-top: 10px;
            max-width: 100%;
            border-radius: 4px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>{title}</h1>
            <div class="timestamp">Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</div>
        </div>

        <div class="summary">
            <div class="summary-card">
                <div class="number">{summary['total']}</div>
                <div class="label">Total Tests</div>
            </div>
            <div class="summary-card">
                <div class="number passed">{summary['passed']}</div>
                <div class="label">Passed</div>
            </div>
            <div class="summary-card">
                <div class="number failed">{summary['failed']}</div>
                <div class="label">Failed</div>
            </div>
            <div class="summary-card">
                <div class="number skipped">{summary['skipped']}</div>
                <div class="label">Skipped</div>
            </div>
            <div class="summary-card">
                <div class="number">{summary['duration']}s</div>
                <div class="label">Duration</div>
            </div>
            <div class="summary-card">
                <div class="number">{summary['pass_rate']:.1f}%</div>
                <div class="label">Pass Rate</div>
            </div>
        </div>

        <div class="content">
            {self._generate_test_results_html(results)}
        </div>
    </div>

    <script>
        document.querySelectorAll('.test-header').forEach(header => {{
            header.addEventListener('click', () => {{
                const body = header.nextElementSibling;
                body.classList.toggle('active');
            }});
        }});
    </script>
</body>
</html>"""

        # Save to file
        filepath = self.output_dir / f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
        filepath.write_text(html, encoding="utf-8")

        logger.info(f"HTML report generated: {filepath}")
        return str(filepath)

    def _generate_test_results_html(self, results: List[ExecutionResult]) -> str:
        """Generate HTML for test results"""
        html_parts = []

        for result in results:
            status_class = result.status.value
            status_text = result.status.value.upper()

            html_parts.append(f"""
            <div class="test-result">
                <div class="test-header {status_class}">
                    <span class="name">{result.testcase_id}</span>
                    <span class="status {status_class}">{status_text}</span>
                </div>
                <div class="test-body">
                    <div class="steps">
                        {self._generate_steps_html(result.step_results)}
                    </div>
                </div>
            </div>""")

        return "\n".join(html_parts)

    def _generate_steps_html(self, steps: List[ExecutionStepResult]) -> str:
        """Generate HTML for test steps"""
        html_parts = []

        for step in steps:
            icon = "+" if step.status == TestStatus.PASSED else "!"
            html_parts.append(f"""
            <div class="step">
                <div class="step-icon {step.status.value}">{icon}</div>
                <div class="step-details">
                    <div class="step-name">{step.name}</div>
                    <div class="step-duration">{step.duration}ms</div>
                    {self._generate_error_html(step.error) if step.error else ''}
                    {f'<img class="screenshot" src="{step.screenshot}" />' if step.screenshot else ''}
                </div>
            </div>""")

        return "\n".join(html_parts)

    def _generate_error_html(self, error) -> str:
        """Generate HTML for error message"""
        return f'<div class="error-message">{error.message}</div>'

    def generate_json_report(
        self,
        results: List[ExecutionResult],
    ) -> str:
        """
        Generate a JSON report.

        Args:
            results: List of execution results

        Returns:
            Path to generated JSON file
        """
        report_data = {
            "generated_at": datetime.now().isoformat(),
            "summary": self._calculate_summary(results),
            "results": [self._result_to_dict(r) for r in results],
        }

        filepath = self.output_dir / f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        filepath.write_text(json.dumps(report_data, indent=2, default=str), encoding="utf-8")

        logger.info(f"JSON report generated: {filepath}")
        return str(filepath)

    def generate_markdown_report(
        self,
        results: List[ExecutionResult],
        title: str = "Test Execution Report",
    ) -> str:
        """
        Generate a Markdown report.

        Args:
            results: List of execution results
            title: Report title

        Returns:
            Path to generated Markdown file
        """
        summary = self._calculate_summary(results)

        md_lines = [
            f"# {title}",
            "",
            f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
            "## Summary",
            "",
            f"| Metric | Value |",
            f"|--------|-------|",
            f"| Total Tests | {summary['total']} |",
            f"| Passed | {summary['passed']} |",
            f"| Failed | {summary['failed']} |",
            f"| Skipped | {summary['skipped']} |",
            f"| Duration | {summary['duration']}s |",
            f"| Pass Rate | {summary['pass_rate']:.1f}% |",
            "",
            "## Test Results",
            "",
        ]

        for result in results:
            status_emoji = {
                TestStatus.PASSED: ":white_check_mark:",
                TestStatus.FAILED: ":x:",
                TestStatus.SKIPPED: ":warning:",
            }.get(result.status, ":grey_question:")

            md_lines.append(f"### {status_emoji} {result.testcase_id}")
            md_lines.append("")
            md_lines.append(f"**Status:** {result.status.value}")
            md_lines.append(f"**Duration:** {result.duration}ms")
            md_lines.append("")

            if result.step_results:
                md_lines.append("**Steps:**")
                md_lines.append("")
                for step in result.step_results:
                    step_icon = "+" if step.status == TestStatus.PASSED else "-"
                    md_lines.append(f"- [{step_icon}] {step.name} ({step.duration}ms)")

                    if step.error:
                        md_lines.append(f"  - Error: {step.error.message}")

                md_lines.append("")

        filepath = self.output_dir / f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        filepath.write_text("\n".join(md_lines), encoding="utf-8")

        logger.info(f"Markdown report generated: {filepath}")
        return str(filepath)

    def generate_junit_xml(
        self,
        results: List[ExecutionResult],
        name: str = "testagent-ai",
    ) -> str:
        """
        Generate a JUnit XML report for CI/CD integration.

        Args:
            results: List of execution results
            name: Test suite name

        Returns:
            Path to generated XML file
        """
        summary = self._calculate_summary(results)

        xml_lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            f'<testsuite name="{name}" tests="{summary["total"]}" failures="{summary["failed"]}" skipped="{summary["skipped"]}" time="{summary["duration"]}">',
        ]

        for result in results:
            testcase_lines = [
                f'  <testcase name="{result.testcase_id}" classname="{name}" time="{result.duration / 1000}">',
            ]

            if result.status == TestStatus.FAILED:
                error_msg = ""
                if result.step_results:
                    for step in result.step_results:
                        if step.error:
                            error_msg = step.error.message.replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;")
                            break

                testcase_lines.append(f'    <failure message="{error_msg}">')
                if result.step_results:
                    for step in result.step_results:
                        if step.error and step.error.stack_trace:
                            testcase_lines.append(f'      {step.error.stack_trace}')
                            break
                testcase_lines.append('    </failure>')

            elif result.status == TestStatus.SKIPPED:
                testcase_lines.append('    <skipped/>')

            testcase_lines.append('  </testcase>')
            xml_lines.extend(testcase_lines)

        xml_lines.append('</testsuite>')

        filepath = self.output_dir / f"junit_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xml"
        filepath.write_text("\n".join(xml_lines), encoding="utf-8")

        logger.info(f"JUnit XML report generated: {filepath}")
        return str(filepath)

    def _calculate_summary(self, results: List[ExecutionResult]) -> Dict[str, Any]:
        """Calculate summary statistics"""
        total = len(results)
        passed = sum(1 for r in results if r.status == TestStatus.PASSED)
        failed = sum(1 for r in results if r.status == TestStatus.FAILED)
        skipped = sum(1 for r in results if r.status == TestStatus.SKIPPED)
        duration = sum(r.duration for r in results) / 1000  # Convert to seconds

        return {
            "total": total,
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
            "duration": round(duration, 2),
            "pass_rate": (passed / total * 100) if total > 0 else 0,
        }

    def _result_to_dict(self, result: ExecutionResult) -> Dict[str, Any]:
        """Convert ExecutionResult to dictionary"""
        return {
            "execution_id": result.execution_id,
            "testcase_id": result.testcase_id,
            "status": result.status.value,
            "duration": result.duration,
            "started_at": result.started_at.isoformat() if result.started_at else None,
            "completed_at": result.completed_at.isoformat() if result.completed_at else None,
            "steps": [
                {
                    "step_id": step.step_id,
                    "name": step.name,
                    "status": step.status.value,
                    "duration": step.duration,
                    "error": step.error.message if step.error else None,
                }
                for step in result.step_results
            ],
            "video_url": result.video_url,
            "trace_url": result.trace_url,
        }
