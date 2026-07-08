"""Inferecon CLI — 推断型信息搜集工具"""

import asyncio
import sys
from pathlib import Path

import click

from src.extractors import JDExtractor
from src.store import init_db, get_session, close_db, upsert_entity, create_relationship, save_extraction
from src.inference import get_default_engine
from src.verify import InferenceVerifier
from src.models.inference_record import InferenceRecord
from src.cli.output import (
    console,
    print_scan_header,
    print_extraction_result,
    print_inference_results,
    print_final_summary,
    output_json,
    print_providers,
    print_verification_results,
)


@click.group()
@click.version_option(version="0.1.0", message="inferecon v0.1.0")
def main():
    """Inferecon — 推断型信息搜集工具

    从非结构化情报中提取结构化信息，推断隐藏的攻击面。
    """


@main.command()
@click.option("--jd", "jd_text", default=None, help="招聘 JD 文本内容")
@click.option(
    "--jd-file", "jd_file", default=None, type=click.Path(exists=True), help="JD 文本文件路径"
)
@click.option("--company", default="unknown", help="公司名称")
@click.option("--job-title", default="unknown", help="岗位名称")
@click.option("--model", default="claude", help="LLM 模型 (claude/kimi/deepseek/glm)")
@click.option(
    "--provider", default=None, type=click.Choice(["anthropic", "kimi", "deepseek", "glm"]),
    help="强制指定 provider"
)
@click.option("--output", "output_fmt", default="rich", type=click.Choice(["rich", "json"]))
@click.option("--output-file", default=None, help="输出到 JSON 文件")
@click.option("--db-path", default=None, help="数据库文件路径")
@click.option("--no-infer", is_flag=True, help="跳过推断阶段")
@click.option("--verbose", is_flag=True, help="显示详细日志")
def scan(
    jd_text: str | None,
    jd_file: str | None,
    company: str,
    job_title: str,
    model: str,
    provider: str | None,
    output_fmt: str,
    output_file: str | None,
    db_path: str | None,
    no_infer: bool,
    verbose: bool,
):
    """扫描目标 — 从 JD 等非结构化信息中提取结构化情报。

    \b
    使用示例:
      inferecon scan --jd "粘贴完整的招聘 JD 文本"
      inferecon scan --jd-file job.txt --company "Acme Corp" --model kimi
      inferecon scan --jd-file job.txt --model deepseek --output json
      inferecon scan --jd-file job.txt --output json --output-file result.json
    """
    if not jd_text and not jd_file:
        console.print("[red]请提供 --jd 或 --jd-file 参数[/red]")
        sys.exit(1)

    if jd_file:
        jd_text = Path(jd_file).read_text(encoding="utf-8")

    if not jd_text or not jd_text.strip():
        console.print("[red]JD 文本为空[/red]")
        sys.exit(1)

    asyncio.run(
        _run_scan(
            jd_text=jd_text,
            company=company,
            job_title=job_title,
            model=model,
            provider=provider,
            output_fmt=output_fmt,
            output_file=output_file,
            db_path=db_path,
            no_infer=no_infer,
            verbose=verbose,
        )
    )


async def _run_scan(
    jd_text: str,
    company: str,
    job_title: str,
    model: str,
    provider: str | None,
    output_fmt: str,
    output_file: str | None,
    db_path: str | None,
    no_infer: bool,
    verbose: bool,
):
    print_scan_header(company)

    # 1. Init DB
    with console.status("[bold green]初始化数据库..."):
        await init_db(db_path)

    try:
        async with await get_session() as session:
            extractor = JDExtractor(model=model, provider=provider)

            # 2. Extract
            with console.status(f"[bold green]LLM ({model}) 分析 JD 文本..."):
                result = await extractor.extract_from_text(
                    jd_text=jd_text,
                    company_name=company,
                    job_title=job_title,
                )

            if output_fmt == "rich":
                print_extraction_result(result.structured)

            # 3. Save entities
            entity_ids = {}
            all_saved = []
            for ent in result.entities:
                obj = await upsert_entity(
                    session,
                    entity_type=ent["entity_type"],
                    name=ent["name"],
                    properties=ent.get("properties", {}),
                    confidence=ent.get("confidence", 1.0),
                    source=ent.get("source", "jd"),
                )
                entity_ids[(ent["entity_type"], ent["name"])] = obj.id
                all_saved.append(ent)

            # 4. Save relationships
            for rel in result.relationships:
                src_key = rel["source_ref"]
                tgt_key = rel["target_ref"]
                src_id = entity_ids.get(src_key)
                tgt_id = entity_ids.get(tgt_key)
                if src_id and tgt_id:
                    await create_relationship(
                        session,
                        source_id=src_id,
                        target_id=tgt_id,
                        relation_type=rel["relation_type"],
                        confidence=rel.get("confidence", 1.0),
                        evidence=rel.get("evidence", ""),
                    )

            # 5. Save extraction record
            await save_extraction(
                session,
                extractor="jd",
                source_type="jd",
                source_url=None,
                raw_text_snippet=jd_text[:500],
                structured_output=result.structured,
                entities_created=list(entity_ids.values()),
                model_used=result.model_used,
                tokens_used=result.tokens_input + result.tokens_output,
            )

            await session.commit()

            # 6. Run inference
            inferences = []
            if not no_infer:
                with console.status("[bold yellow]运行推断链..."):
                    engine = get_default_engine()
                    raw_inferences = engine.infer_from_entities(all_saved)

                    # Save high-confidence inferences as entities
                    for inf in raw_inferences:
                        if inf["confidence"] >= 0.85:
                            await upsert_entity(
                                session,
                                entity_type=inf["entity_type"],
                                name=inf["name"],
                                properties=inf.get("properties", {}),
                                confidence=inf["confidence"],
                                source="inference",
                            )

                    # Phase 2: Save audit trail records
                    for rec in engine.get_audit_records():
                        record = InferenceRecord(
                            inference_type=rec["inference_type"],
                            from_entity_name=rec["from_entity_name"],
                            from_entity_type=rec["from_entity_type"],
                            to_entity_name=rec["to_entity_name"],
                            to_entity_type=rec["to_entity_type"],
                            base_confidence=rec["base_confidence"],
                            final_confidence=rec["final_confidence"],
                            logic=rec.get("logic", ""),
                            status=rec.get("status", "pending"),
                            chain_depth=rec.get("chain_depth", 1),
                        )
                        session.add(record)

                    await session.commit()
                    inferences = raw_inferences

                if output_fmt == "rich":
                    print_inference_results(inferences)

            # 7. Final summary
            tokens_total = result.tokens_input + result.tokens_output
            if output_fmt == "rich":
                print_final_summary(all_saved, inferences, tokens_total)

            # 8. JSON output
            if output_fmt == "json" or output_file:
                json_result = {
                    "company": company,
                    "job_title": job_title,
                    "model_used": result.model_used,
                    "extraction": result.structured,
                    "entities": all_saved,
                    "relationships": [
                        {
                            "source": r["source_ref"],
                            "target": r["target_ref"],
                            "type": r["relation_type"],
                        }
                        for r in result.relationships
                    ],
                    "inferences": inferences,
                    "tokens": {
                        "input": result.tokens_input,
                        "output": result.tokens_output,
                        "total": tokens_total,
                    },
                }
                output_json(json_result, output_file)

    finally:
        await close_db()


@main.command(name="providers")
def list_providers():
    """列出所有可用的 LLM provider 及其状态。

    \b
    示例:
      inferecon providers
    """
    from src.llm.client import list_available_providers, MODEL_ALIASES
    print_providers(list_available_providers(), MODEL_ALIASES)


@main.command()
@click.option("--db-path", default=None, help="数据库文件路径")
@click.option("--timeout", default=5.0, help="验证超时（秒）")
@click.option("--output", "output_fmt", default="rich", type=click.Choice(["rich", "json"]))
def verify(db_path: str | None, timeout: float, output_fmt: str):
    """验证推断出的目标是否真实存在。

    从数据库中读取所有未验证的推断，通过 DNS/HTTP/TCP 探测进行验证。

    \b
    示例:
      inferecon verify
      inferecon verify --timeout 10
    """
    asyncio.run(_run_verify(db_path, timeout, output_fmt))


async def _run_verify(db_path: str | None, timeout: float, output_fmt: str):
    await init_db(db_path)
    verifier = InferenceVerifier(timeout=timeout)

    try:
        async with await get_session() as session:
            from sqlalchemy import select
            stmt = select(InferenceRecord).where(
                InferenceRecord.status == "pending",
                InferenceRecord.inference_type == "existential",
            )
            result = await session.execute(stmt)
            records = list(result.scalars().all())

            if not records:
                console.print("[dim]没有待验证的推断[/dim]")
                return

            console.print(f"[bold]待验证: {len(records)} 条推断[/bold]\n")

            # Convert to dict format for verifier
            inferences = [
                {
                    "entity_type": r.to_entity_type,
                    "name": r.to_entity_name,
                    "from_entity": r.from_entity_name,
                    "confidence": r.final_confidence,
                }
                for r in records
            ]

            results = await verifier.verify_all(inferences)

            if output_fmt == "rich":
                print_verification_results(results)
            else:
                import json
                console.print_json(json.dumps(
                    [{"name": r.name, "status": r.status.value, "evidence": r.evidence}
                     for r in results],
                    ensure_ascii=False, indent=2,
                ))

            # Update records with results
            for i, vr in enumerate(results):
                if i < len(records):
                    records[i].status = vr.status.value
                    records[i].verification_method = vr.method
                    records[i].verification_result = {
                        "evidence": vr.evidence,
                        "error": vr.error,
                    }
            await session.commit()

    finally:
        await close_db()


if __name__ == "__main__":
    main()
