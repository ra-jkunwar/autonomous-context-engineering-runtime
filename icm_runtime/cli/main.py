"""
Command-line interface for ICM Runtime.
"""

from __future__ import annotations
import argparse
import sys
from pathlib import Path
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.markdown import Markdown

from icm_runtime.core.workspace import Workspace
from icm_runtime.core.models import ExecutionMode, ContextLayer
from icm_runtime.execution.pipeline import PipelineRunner
from icm_runtime.context.scoper import ContextScoper
from icm_runtime.providers.mock_provider import MockLLMProvider
from icm_runtime.providers.gemini_provider import GeminiProvider
from icm_runtime.providers.anthropic_provider import AnthropicProvider
from icm_runtime.providers.openai_provider import OpenAIProvider
from icm_runtime.providers.ollama_provider import OllamaProvider

console = Console()


def get_provider(
    provider_name: str,
    ollama_url: Optional[str] = None,
    model: Optional[str] = None,
):
    if provider_name == "gemini":
        return GeminiProvider()
    elif provider_name == "anthropic":
        return AnthropicProvider()
    elif provider_name == "openai":
        return OpenAIProvider()
    elif provider_name == "ollama":
        return OllamaProvider(base_url=ollama_url, default_model=model)
    return MockLLMProvider()


def cmd_validate(args):
    root = Path(args.workspace).resolve()
    ws = Workspace(root)
    valid, issues = ws.validate_integrity()

    console.print(Panel.fit(f"[bold cyan]ICM Workspace Validation: {ws.name}[/bold cyan]"))
    
    table = Table(title="Workspace Structure Status")
    table.add_column("Layer / Component", style="bold")
    table.add_column("Status", justify="center")
    table.add_column("Details")

    table.add_row("Layer 0 (CLAUDE.md / Root Identity)", "[green]PASS[/green]" if ws.layer0_path else "[red]FAIL[/red]", str(ws.layer0_path or "Missing"))
    table.add_row("Layer 1 (CONTEXT.md / Task Routing)", "[green]PASS[/green]" if ws.layer1_path else "[red]FAIL[/red]", str(ws.layer1_path or "Missing"))
    table.add_row("Layer 3 (_config/ / Stable Factory)", "[green]PASS[/green]" if ws.config_dir else "[yellow]OPTIONAL[/yellow]", str(ws.config_dir or "None"))
    table.add_row("Stages Discovered", f"[green]{len(ws.stages)} Stages[/green]", ", ".join(ws.stages.keys()))

    console.print(table)

    if issues:
        console.print("\n[bold red]Integrity Issues Detected:[/bold red]")
        for issue in issues:
            console.print(f"  [red]✗[/red] {issue}")
        sys.exit(1)
    else:
        console.print("\n[bold green]✓ All workspace integrity checks passed successfully.[/bold green]")


def cmd_run(args):
    root = Path(args.workspace).resolve()
    ws = Workspace(root)
    valid, issues = ws.validate_integrity()
    if not valid:
        console.print(f"[bold red]Workspace integrity check failed:[/bold red] {issues}")
        sys.exit(1)

    provider = get_provider(
        args.provider,
        ollama_url=getattr(args, "ollama_url", None),
        model=getattr(args, "model", None),
    )
    mode = ExecutionMode.AUTONOMOUS if args.mode == "autonomous" else ExecutionMode.INTERACTIVE

    console.print(Panel.fit(f"[bold green]Running ICM Pipeline: {ws.name}[/bold green]\nMode: {mode.value} | Provider: {provider.__class__.__name__}"))

    runner = PipelineRunner(workspace=ws, provider=provider, mode=mode, enable_cache=not args.no_cache)
    summary = runner.run(objective=args.objective)

    # Output Summary Table
    table = Table(title=f"Execution Summary: {summary.status}")
    table.add_column("Stage ID", style="bold")
    table.add_column("Status", justify="center")
    table.add_column("Duration", justify="right")
    table.add_column("Scoped Tokens", justify="right")
    table.add_column("Validation", style="dim")

    for sid, res in summary.stage_results.items():
        st_color = "green" if res.status == "COMPLETED" else ("yellow" if res.status == "CACHED" else "red")
        val_msg = res.validation.summary if res.validation else "N/A"
        table.add_row(
            sid,
            f"[{st_color}]{res.status}[/{st_color}]",
            f"{res.duration_sec}s",
            f"{res.token_breakdown.total_tokens:,}",
            val_msg[:40] + "..." if len(val_msg) > 40 else val_msg,
        )

    console.print(table)
    console.print(f"\n[bold]Token Efficiency:[/bold] Used [green]{summary.total_tokens_used:,}[/green] tokens vs [yellow]{summary.total_tokens_monolithic_estimate:,}[/yellow] monolithic baseline ([bold cyan]{summary.token_savings_percent}% token savings[/bold cyan]).")
    console.print(f"[bold]Validation Pass Rate:[/bold] {summary.validation_pass_rate}% | [bold]Repairs Promoted:[/bold] {summary.repairs_promoted}/{summary.repairs_attempted}")


def cmd_stats(args):
    root = Path(args.workspace).resolve()
    ws = Workspace(root)
    console.print(Panel.fit(f"[bold cyan]Context Token Analysis (Replicating Paper Figure 3)[/bold cyan]"))

    table = Table(title="Layer-by-Layer Token Composition")
    table.add_column("Stage", style="bold")
    table.add_column("L0 (Identity)", justify="right")
    table.add_column("L1 (Routing)", justify="right")
    table.add_column("L2 (Contract)", justify="right")
    table.add_column("L3 (Reference)", justify="right")
    table.add_column("L4 (Working)", justify="right")
    table.add_column("Total Scoped", justify="right", style="bold green")
    table.add_column("Monolithic Est.", justify="right", style="bold yellow")
    table.add_column("Savings %", justify="right", style="bold cyan")

    for sid, contract in ws.stages.items():
        sdir = ws.stage_dirs[sid]
        scoped = ContextScoper.assemble_stage_context(
            workspace_root=ws.root_dir,
            stage_id=sid,
            contract=contract,
            stage_dir=sdir,
            layer0_path=ws.layer0_path,
            layer1_path=ws.layer1_path,
        )
        tb = scoped.token_breakdown
        table.add_row(
            sid,
            f"{tb.l0_tokens:,}",
            f"{tb.l1_tokens:,}",
            f"{tb.l2_tokens:,}",
            f"{tb.l3_tokens:,}",
            f"{tb.l4_tokens:,}",
            f"{tb.total_tokens:,}",
            f"{tb.monolithic_comparison_tokens:,}",
            f"{tb.token_savings_percent}%",
        )

    console.print(table)


def cmd_serve(args):
    from icm_runtime.api.server import start_server
    console.print(Panel.fit(f"[bold green]Starting ICM Runtime Web Server[/bold green]\nAccess UI at: [link=http://{args.host}:{args.port}]http://{args.host}:{args.port}[/link]"))
    start_server(host=args.host, port=args.port)


def main():
    parser = argparse.ArgumentParser(description="Autonomous Self-Healing Context Engineering Runtime (ICM)")
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # validate
    p_val = subparsers.add_parser("validate", help="Validate workspace integrity")
    p_val.add_argument("--workspace", "-w", default=".", help="Path to workspace root")
    p_val.set_defaults(func=cmd_validate)

    # run
    p_run = subparsers.add_parser("run", help="Run workspace production pipeline")
    p_run.add_argument("--workspace", "-w", default=".", help="Path to workspace root")
    p_run.add_argument("--objective", "-o", default="Execute production pipeline", help="Pipeline run objective")
    p_run.add_argument("--mode", "-m", choices=["autonomous", "interactive"], default="autonomous", help="Execution mode")
    p_run.add_argument("--provider", "-p", choices=["mock", "gemini", "anthropic", "openai", "ollama"], default="mock", help="LLM Provider")
    p_run.add_argument("--ollama-url", "-u", default=None, help="Base URL for remote/local Ollama (e.g. http://192.168.1.50:11434)")
    p_run.add_argument("--model", "-M", default=None, help="Model name (e.g. llama3.2, qwen2.5:32b, mistral, deepseek-r1)")
    p_run.add_argument("--no-cache", action="store_true", help="Disable incremental caching")
    p_run.set_defaults(func=cmd_run)

    # stats
    p_stats = subparsers.add_parser("stats", help="Compute layer token breakdowns & context efficiency")
    p_stats.add_argument("--workspace", "-w", default=".", help="Path to workspace root")
    p_stats.set_defaults(func=cmd_stats)

    # serve
    p_srv = subparsers.add_parser("serve", help="Start FastAPI Web Dashboard and API")
    p_srv.add_argument("--host", default="127.0.0.1", help="Host address")
    p_srv.add_argument("--port", type=int, default=8000, help="Port number")
    p_srv.set_defaults(func=cmd_serve)

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(0)

    args.func(args)


if __name__ == "__main__":
    main()
