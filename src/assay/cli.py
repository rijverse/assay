"""The assay command-line entrypoint.

For M0 this is just "assay serve", which launches the dashboard. Later milestones add
"assay run" for headless CI use and "assay export".
"""

from __future__ import annotations

import threading
import webbrowser

import typer
import uvicorn

from assay import __version__

app = typer.Typer(
    add_completion=False,
    help="Assay: a local tool for testing RAG chunking, embedding and retrieval.",
)


@app.command()
def serve(
    host: str = typer.Option("127.0.0.1", help="Interface to bind."),
    port: int = typer.Option(7777, help="Port to listen on."),
    open_browser: bool = typer.Option(
        True, "--open/--no-open", help="Open the dashboard in a browser."
    ),
    reload: bool = typer.Option(False, help="Auto-reload on code changes (development)."),
) -> None:
    """Launch the Assay dashboard, backend and frontend, on a local port."""
    url = f"http://{host}:{port}"
    typer.echo(f"Assay {__version__} → {url}")

    if open_browser and not reload:
        # Open the browser shortly after the server starts accepting connections.
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()

    uvicorn.run(
        "assay.api.app:create_app",
        factory=True,
        host=host,
        port=port,
        reload=reload,
    )


@app.command()
def version() -> None:
    """Print the Assay version."""
    typer.echo(__version__)


if __name__ == "__main__":
    app()
