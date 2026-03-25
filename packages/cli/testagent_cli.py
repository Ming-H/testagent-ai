"""TestAgent AI CLI Tool."""

import click
import httpx
import json
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.syntax import Syntax
from pathlib import Path

console = Console()

API_URL = "http://localhost:8000"


@click.group()
def main():
    """TestAgent AI - AI-Powered Test Automation."""
    pass


@main.command()
@click.argument('description')
@click.option('--url', '-u', help='Target URL for the test')
@click.option('--framework', '-f', default='playwright', help='Test framework')
@click.option('--output', '-o', help='Output file path')
def generate(description: str, url: str, framework: str, output: str):
    """Generate test from natural language description."""
    console.print(Panel(f"Generating test for: [bold]{description}[/bold]"))

    with console.status("Generating test code..."):
        response = httpx.post(
            f"{API_URL}/api/v1/tests/generate",
            json={
                "description": description,
                "url": url,
                "framework": framework
            },
            timeout=60.0
        )

    if response.status_code != 200:
        console.print(f"[red]Error: {response.text}[/red]")
        return

    data = response.json()

    # Display generated code
    console.print("\n[bold green]Generated Test Code:[/bold green]")
    syntax = Syntax(data["code"], "python", theme="monokai", line_numbers=True)
    console.print(syntax)

    # Save to file if output specified
    if output:
        Path(output).write_text(data["code"])
        console.print(f"\n[green]Saved to {output}[/green]")
    else:
        # Save with default name
        filename = f"test_{data['id'][:8]}.spec.ts"
        Path(filename).write_text(data["code"])
        console.print(f"\n[green]Saved to {filename}[/green]")


@main.command()
@click.option('--framework', '-f', help='Filter by framework')
@click.option('--status', '-s', help='Filter by status')
@click.option('--limit', '-l', default=20, help='Number of tests to show')
def list(framework: str, status: str, limit: int):
    """List all tests."""
    params = {"limit": limit}
    if framework:
        params["framework"] = framework
    if status:
        params["status"] = status

    response = httpx.get(f"{API_URL}/api/v1/tests/", params=params)

    if response.status_code != 200:
        console.print(f"[red]Error: {response.text}[/red]")
        return

    data = response.json()

    table = Table(title="Tests")
    table.add_column("ID", style="cyan")
    table.add_column("Description", style="green")
    table.add_column("Framework", style="yellow")
    table.add_column("Status", style="magenta")
    table.add_column("Created", style="blue")

    for test in data["tests"]:
        table.add_row(
            test["id"][:8],
            test["description"][:50],
            test["framework"],
            test["status"],
            test["created_at"][:10]
        )

    console.print(table)
    console.print(f"\nTotal: {data['total']} tests")


@main.command()
@click.argument('test_id')
@click.option('--browser', '-b', default='chromium', help='Browser to use')
@click.option('--headless/--headed', default=True, help='Run in headless mode')
def run(test_id: str, browser: str, headless: bool):
    """Execute a test."""
    console.print(Panel(f"Running test: [bold]{test_id}[/bold]"))

    with console.status("Starting execution..."):
        response = httpx.post(
            f"{API_URL}/api/v1/executions/",
            json={
                "test_id": test_id,
                "browser": browser,
                "headless": headless
            }
        )

    if response.status_code != 200:
        console.print(f"[red]Error: {response.text}[/red]")
        return

    data = response.json()
    execution_id = data["id"]

    console.print(f"[green]Execution started: {execution_id}[/green]")
    console.print(f"Browser: {browser}")
    console.print(f"Headless: {headless}")

    # Poll for completion
    import time
    with console.status("Running test..."):
        while True:
            response = httpx.get(f"{API_URL}/api/v1/executions/{execution_id}")
            status = response.json()["status"]

            if status in ["passed", "failed", "cancelled"]:
                break
            time.sleep(1)

    # Show results
    result = response.json()
    if result["status"] == "passed":
        console.print("\n[bold green]✓ Test Passed[/bold green]")
    else:
        console.print(f"\n[bold red]✗ Test Failed: {result.get('error', 'Unknown error')}[/bold red]")

    # Show steps
    if result.get("steps"):
        table = Table(title="Execution Steps")
        table.add_column("Step", style="cyan")
        table.add_column("Action", style="green")
        table.add_column("Status", style="magenta")
        table.add_column("Duration", style="blue")

        for step in result["steps"]:
            table.add_row(
                str(step["step"]),
                step["action"],
                "✓" if step["status"] == "success" else "✗",
                f"{step['duration_ms']}ms"
            )

        console.print(table)


@main.command()
@click.option('--limit', '-l', default=20, help='Number of executions to show')
def history(limit: int):
    """Show execution history."""
    response = httpx.get(f"{API_URL}/api/v1/executions/", params={"limit": limit})

    if response.status_code != 200:
        console.print(f"[red]Error: {response.text}[/red]")
        return

    data = response.json()

    table = Table(title="Execution History")
    table.add_column("ID", style="cyan")
    table.add_column("Test ID", style="green")
    table.add_column("Status", style="magenta")
    table.add_column("Browser", style="yellow")
    table.add_column("Started", style="blue")

    for exec in data["executions"]:
        status_style = "green" if exec["status"] == "passed" else "red" if exec["status"] == "failed" else "yellow"
        table.add_row(
            exec["id"][:8],
            exec["test_id"][:8],
            f"[{status_style}]{exec['status']}[/{status_style}]",
            exec["browser"],
            (exec.get("started_at") or "")[:16]
        )

    console.print(table)
    console.print(f"\nTotal: {data['total']} executions")


@main.command()
def status():
    """Check API status."""
    try:
        response = httpx.get(f"{API_URL}/health")
        if response.status_code == 200:
            console.print("[green]✓ API is healthy[/green]")
            console.print(f"URL: {API_URL}")
        else:
            console.print(f"[red]✗ API returned status {response.status_code}[/red]")
    except httpx.ConnectError:
        console.print(f"[red]✗ Cannot connect to API at {API_URL}[/red]")
        console.print("Make sure the API server is running: testagent-api serve")


if __name__ == "__main__":
    main()
