"""Click CLI entry point for Guardrail."""

from __future__ import annotations

import click
from rich.console import Console

from guardrail import __version__

console = Console()


@click.group()
@click.version_option(version=__version__, prog_name="guardrail")
def main():
    """Guardrail - Real-time AI code review for agentic coding sessions."""
    pass


@main.command()
@click.argument("directory", default=".", type=click.Path(exists=True))
@click.option("--port", default=8000, type=int, help="Port for the dashboard server.")
@click.option("--no-llm", is_flag=True, help="Skip LLM analysis (static rules only).")
@click.option("--extensions", default=None, help="Comma-separated file extensions to watch.")
@click.option("--quiet", is_flag=True, help="Suppress terminal output (dashboard-only mode).")
@click.option("--no-dashboard", is_flag=True, help="CLI output only, no web server.")
def watch(
    directory: str,
    port: int,
    no_llm: bool,
    extensions: str | None,
    quiet: bool,
    no_dashboard: bool,
):
    """Watch a directory for file changes and run real-time code review."""
    from guardrail.config import load_config

    config = load_config(project_dir=directory, extensions=extensions, port=port)

    if not quiet:
        console.print(f"[bold green]Guardrail v{__version__}[/bold green]")
        console.print(f"Watching: [cyan]{directory}[/cyan]")
        console.print(f"Extensions: [cyan]{config.get_extensions()}[/cyan]")
        if not no_llm:
            console.print(
                "[yellow]Note: When LLM analysis is enabled, code diffs are sent to "
                "the configured LLM provider. Use --no-llm to disable.[/yellow]"
            )
        if not no_dashboard:
            console.print(f"Dashboard: [cyan]http://localhost:{config.port}[/cyan]")

    # Server and watcher startup will be implemented in Task 9
    if not quiet:
        console.print("[dim]Server and watcher not yet implemented.[/dim]")


if __name__ == "__main__":
    main()
