"""CLI 格式化输出"""

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
import json

console = Console()


def print_scan_header(target: str):
    console.print(
        Panel(f"[bold blue]Inferecon Scan[/]\n[dim]目标: {target}[/dim]"), justify="center"
    )
    console.print()


def print_providers(providers: list[dict], aliases: dict):
    """Print available LLM providers."""
    table = Table(title="可用 LLM Provider", show_header=True, header_style="bold cyan")
    table.add_column("Provider", style="green")
    table.add_column("默认模型")
    table.add_column("状态")
    table.add_column("环境变量", style="dim")
    table.add_column("别名", style="dim")

    for p in providers:
        status = "[green]✔ 可用[/green]" if p["available"] else "[red]✘ 未配置[/red]"
        prov_aliases = [k for k, v in aliases.items() if v[0].value == p["provider"]]
        table.add_row(
            p["provider"],
            p["model"],
            status,
            p["api_key_env"],
            ", ".join(prov_aliases[:5]),
        )

    console.print(table)
    console.print("\n[dim]设置 API Key: export KIMI_API_KEY=\"sk-...\"[/dim]")


def print_extraction_result(result: dict):
    """Print a single JD extraction result."""
    tech = result.get("tech_stack", [])
    internal = result.get("internal_systems", [])
    infra = result.get("infrastructure_hints", [])
    security = result.get("security_posture_notes", [])

    # Tech stack table
    if tech:
        table = Table(title="技术栈", show_header=True, header_style="bold cyan")
        table.add_column("技术", style="green")
        table.add_column("分类")
        table.add_column("置信度")
        table.add_column("版本", style="dim")
        table.add_column("依据", style="dim")

        conf_style = {
            "direct": "green",
            "high": "yellow",
            "medium": "dim yellow",
            "low": "red",
        }
        for t in tech:
            table.add_row(
                t.get("name", ""),
                t.get("category", ""),
                f"[{conf_style.get(t.get('confidence', ''), 'white')}]{t.get('confidence', '')}[/]",
                t.get("version_hint") or "-",
                t.get("evidence", "")[:80],
            )

        console.print(table)

    # Internal systems
    if internal:
        table = Table(title="内部系统", show_header=True, header_style="bold magenta")
        table.add_column("系统名", style="yellow")
        table.add_column("推测用途")
        table.add_column("置信度")
        table.add_column("依据", style="dim")

        for s in internal:
            table.add_row(
                s.get("name", ""),
                s.get("likely_role", ""),
                s.get("confidence", ""),
                s.get("evidence", "")[:80],
            )
        console.print(table)

    # Infrastructure hints
    if infra:
        console.print(
            Panel(
                "\n".join(
                    f"[bold]{h.get('inferred_detail', '')}[/]\n[dim]{h.get('evidence', '')}[/dim]"
                    for h in infra
                ),
                title="基础设施推断",
            )
        )

    # Security notes
    if security:
        console.print(
            Panel(
                "\n".join(
                    f"[bold red]⚠ {s.get('implication', '')}[/]\n[dim]{s.get('observation', '')}[/dim]"
                    for s in security
                ),
                title="安全态势",
            )
        )

    # Summary line
    company = result.get("company_name", "?")
    job = result.get("job_title", "?")
    locations = ", ".join(result.get("locations", []))
    scale = result.get("team_scale_hint", "?")
    console.print(
        f"[dim]公司: {company} | 岗位: {job} | 地点: {locations or '未知'} | 规模: {scale}[/dim]"
    )


def print_inference_results(inferences: list[dict]):
    """Print inference results."""
    if not inferences:
        console.print("[dim]无新的推断结果[/dim]")
        return

    table = Table(title="🎯 推断发现", show_header=True, header_style="bold yellow")
    table.add_column("推断目标", style="green")
    table.add_column("类型")
    table.add_column("置信度")
    table.add_column("来源")
    table.add_column("逻辑", style="dim")

    for inf in inferences:
        conf = inf.get("confidence", 0.0)
        conf_style = "green" if conf >= 0.85 else "yellow" if conf >= 0.60 else "red"
        table.add_row(
            inf.get("name", ""),
            inf.get("entity_type", ""),
            f"[{conf_style}]{conf:.0%}[/]",
            inf.get("from_entity", ""),
            inf.get("logic", "")[:60],
        )

    console.print(table)


def print_final_summary(entities: list, inferences: list, tokens_total: int):
    """Print overall scan summary."""
    tech_count = sum(1 for e in entities if e.get("entity_type") == "technology")
    sys_count = sum(1 for e in entities if e.get("entity_type") == "internal_system")
    org_count = sum(1 for e in entities if e.get("entity_type") == "organization")

    console.print()
    console.print(
        Panel(
            f"[bold]结果汇总[/]\n"
            f"  组织: {org_count} | 技术栈: {tech_count} | 内部系统: {sys_count}\n"
            f"  推断发现: {len(inferences)} 个新目标\n"
            f"  Token 消耗: {tokens_total:,}",
            title="📊 Summary",
        )
    )


def print_verification_results(results: list):
    """Print verification results."""
    table = Table(title="验证结果", show_header=True, header_style="bold cyan")
    table.add_column("目标", style="green")
    table.add_column("状态")
    table.add_column("方法")
    table.add_column("证据", style="dim")

    for r in results:
        if r.status.value == "verified":
            status = "[green]✔ 确认[/green]"
        elif r.status.value == "refuted":
            status = "[red]✘ 否定[/red]"
        else:
            status = f"[yellow]? {r.status.value}[/yellow]"

        table.add_row(
            r.original_inference.get("name", "?"),
            status,
            r.method or "-",
            r.evidence or r.error or "-",
        )

    console.print(table)

    confirmed = sum(1 for r in results if r.status.value == "verified")
    refuted = sum(1 for r in results if r.status.value == "refuted")
    console.print(f"\n[bold]小计:[/] 确认 {confirmed} | 否定 {refuted} | 总计 {len(results)}")


def output_json(result: dict, filepath: str | None = None):
    """Output results as JSON."""
    json_str = json.dumps(result, ensure_ascii=False, indent=2, default=str)
    if filepath:
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(json_str)
        console.print(f"[green]结果已导出到: {filepath}[/green]")
    else:
        console.print_json(json_str)
