from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from offergraph.config import get_settings
from offergraph.evals.offline import run_offline_eval
from offergraph.repositories.run_store import SqliteRunStore
from offergraph.runner import run_from_files
from offergraph.tools.job_importer import job_from_text, job_from_url

app = typer.Typer(help="OfferGraph job-search agent workflow.")
console = Console()


@app.callback()
def main() -> None:
    """Run and inspect OfferGraph workflows."""


@app.command()
def demo(
    profile: Path = typer.Option(None, help="Candidate profile JSON path."),
    jobs: Path = typer.Option(None, help="Job postings JSON path."),
    approve_all: bool = typer.Option(False, help="Mark every generated packet as approved."),
    save: bool = typer.Option(True, help="Persist the run output to SQLite."),
) -> None:
    settings = get_settings()
    profile_path = profile or settings.sample_profile_path
    jobs_path = jobs or settings.sample_jobs_path

    state = run_from_files(profile_path, jobs_path, approve_all=approve_all)
    packets = state.get("application_packets", [])
    scores = {score.job_id: score for score in state.get("match_scores", [])}

    table = Table(title="OfferGraph Application Packets")
    table.add_column("Job")
    table.add_column("Score", justify="right")
    table.add_column("Priority")
    table.add_column("Status")
    table.add_column("Panel")
    table.add_column("Warnings")

    for packet in packets:
        score = scores.get(packet.job_id)
        panel_avg = sum(item.score for item in packet.feedback) / max(len(packet.feedback), 1)
        table.add_row(
            packet.job_id,
            f"{score.score:.2f}" if score else "-",
            packet.plan.priority,
            packet.status,
            f"{panel_avg:.2f}",
            str(len(packet.resume.warnings)),
        )

    console.print(table)
    console.print("\nAudit log:")
    for line in state.get("audit_log", []):
        console.print(f"- {line}")

    if save:
        record = SqliteRunStore(settings.database_url).save(dict(state))
        console.print(f"\nSaved run: {record.id}")


@app.command("runs")
def list_runs(limit: int = typer.Option(10, min=1, max=100)) -> None:
    settings = get_settings()
    records = SqliteRunStore(settings.database_url).list(limit=limit)
    table = Table(title="Recent OfferGraph Runs")
    table.add_column("Run")
    table.add_column("Candidate")
    table.add_column("Jobs", justify="right")
    table.add_column("Packets", justify="right")
    table.add_column("Top", justify="right")
    table.add_column("Created")
    for record in records:
        table.add_row(
            record.id,
            record.candidate_name,
            str(record.job_count),
            str(record.packet_count),
            f"{record.top_score:.2f}",
            record.created_at.isoformat(timespec="seconds"),
        )
    console.print(table)


@app.command()
def evaluate(
    profile: Path = typer.Option(None, help="Candidate profile JSON path."),
    jobs: Path = typer.Option(None, help="Job postings JSON path."),
) -> None:
    settings = get_settings()
    result = run_offline_eval(profile or settings.sample_profile_path, jobs or settings.sample_jobs_path)
    table = Table(title="OfferGraph Offline Eval")
    table.add_column("Metric")
    table.add_column("Value", justify="right")
    for key, value in result.as_dict().items():
        table.add_row(key, str(value))
    console.print(table)
    raise typer.Exit(code=0 if result.passed else 1)


@app.command("import-job")
def import_job(
    text: str = typer.Option("", help="Raw job description text."),
    url: str = typer.Option("", help="URL to fetch and import."),
    company: str = typer.Option("Unknown"),
    title: str = typer.Option("Imported Role"),
) -> None:
    if not text and not url:
        raise typer.BadParameter("Provide either --text or --url.")
    job = job_from_url(url, company=company, title=title) if url else job_from_text(text, company=company, title=title)
    console.print_json(job.model_dump_json(indent=2))


if __name__ == "__main__":
    app()
