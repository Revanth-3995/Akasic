"""
Command-Line Interface and Interactive REPL for Akasic-Hybrid.
"""

from __future__ import annotations

import sys

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

import akasic

app = typer.Typer(help="Akasic-Hybrid Database Management CLI")
console = Console()


@app.command()
def repl(db: str = typer.Option("./data/demo_db", help="Path to database directory")):
    """Launch interactive SQL/Cypher REPL."""
    console.print(Panel.fit(
        "[bold cyan]Akasic-Hybrid Interactive REPL[/bold cyan]\n"
        "[dim]Type SQL/Cypher statements ending with ';' or 'exit'/'quit' to exit.[/dim]",
        border_style="cyan"
    ))
    conn = akasic.connect(db)

    buffer = []
    while True:
        try:
            prompt = "akasic> " if not buffer else "    ...> "
            line = input(prompt)
            if not buffer and line.strip().lower() in ("exit", "quit", "\\q"):
                console.print("[yellow]Exiting REPL. Goodbye![/yellow]")
                break

            buffer.append(line)
            joined = " ".join(buffer).strip()
            if joined.endswith(";"):
                sql = joined[:-1].strip()
                buffer = []
                try:
                    res = conn.execute(sql)
                    if res.explain_output:
                        console.print(res.explain_output)
                    else:
                        table = Table(title=f"Query Results ({res.total_count} rows, {res.execution_time_ms:.2f} ms)")
                        for col in res.columns:
                            table.add_column(col, style="cyan")
                        for r in res.rows:
                            table.add_row(*[str(r.get(c, "")) for c in res.columns])
                        console.print(table)
                except Exception as e:
                    console.print(f"[bold red]Error:[/bold red] {e}")
        except (KeyboardInterrupt, EOFError):
            console.print("\n[yellow]Interrupted. Exiting REPL.[/yellow]")
            break

    conn.close()


@app.command()
def load(
    preset: str = typer.Option("demo", help="Preset: tiny, demo, bench"),
    db: str = typer.Option("./data/demo_db", help="Target DB path"),
):
    """Generate and load synthetic dataset preset."""
    from akasic.datagen.ev_workload import generate_ev_workload
    console.print(f"[bold green]Generating and loading '{preset}' preset into '{db}'...[/bold green]")
    generate_ev_workload(preset=preset, output_dir=db)
    console.print("[bold green]Load complete![/bold green]")


@app.command()
def bench(
    quick: bool = typer.Option(True, help="Quick benchmark run"),
    full: bool = typer.Option(False, help="Full benchmark run"),
):
    """Execute benchmark suite (RQ1 - RQ5)."""
    from benchmarks.suite import run_benchmarks
    is_quick = not full if full else quick
    run_benchmarks(quick=is_quick)


@app.command()
def verify():
    """Execute all verification gates."""
    from scripts.verify_all import run_all_verification_gates
    success = run_all_verification_gates()
    sys.exit(0 if success else 1)


@app.command()
def serve(
    host: str = typer.Option("127.0.0.1", help="Host address"),
    port: int = typer.Option(8000, help="Port"),
    db: str = typer.Option("./data/demo_db", help="Target DB directory"),
):
    """Launch FastAPI server with interactive web dashboard."""
    import os
    from pathlib import Path
    import uvicorn

    resolved_db = str(Path(db).resolve())
    os.environ["AKASIC_DB_PATH"] = resolved_db

    from akasic.api.server.app import app as fastapi_app, set_db_dir
    set_db_dir(resolved_db)
    console.print(f"[bold green]Starting Akasic-Hybrid Web Server on http://{host}:{port} (DB: {resolved_db})[/bold green]")
    uvicorn.run(fastapi_app, host=host, port=port)


if __name__ == "__main__":
    app()

