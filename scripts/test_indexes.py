"""
B-Tree Index Performance Demo — shows EXPLAIN ANALYZE before and after
creating an index on leads.ai_score.

Usage (from project root):
    python -m scripts.test_indexes

Requires the Postgres container to be running with at least 10 000 seeded
leads (run `python -m scripts.seed_10k` first).
"""

import asyncio
import re
import sys
import time

from sqlalchemy import text

# Windows / asyncpg requires SelectorEventLoop (same quirk as alembic/env.py)
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from api_gateway.database.postgres import AsyncSessionFactory  # noqa: E402

# ────────────────────────────────────────────────────────────────────── #
# ANSI terminal colors (Windows 10+, macOS, Linux)                      #
# ────────────────────────────────────────────────────────────────────── #

class _C:
    RESET  = "\033[0m"
    BOLD   = "\033[1m"
    DIM    = "\033[2m"
    RED    = "\033[91m"
    GREEN  = "\033[92m"
    YELLOW = "\033[93m"
    CYAN   = "\033[96m"


def red(s: str)    -> str: return f"{_C.RED}{s}{_C.RESET}"
def green(s: str)  -> str: return f"{_C.GREEN}{s}{_C.RESET}"
def yellow(s: str) -> str: return f"{_C.YELLOW}{s}{_C.RESET}"
def cyan(s: str)   -> str: return f"{_C.CYAN}{s}{_C.RESET}"
def bold(s: str)   -> str: return f"{_C.BOLD}{s}{_C.RESET}"
def dim(s: str)    -> str: return f"{_C.DIM}{s}{_C.RESET}"


# ────────────────────────────────────────────────────────────────────── #
# Configuration                                                          #
# ────────────────────────────────────────────────────────────────────── #

FILTER_SCORE = 99
INDEX_NAME   = "idx_leads_score"

_W   = 66
SEP  = "─" * _W
SEP2 = "═" * _W


# ────────────────────────────────────────────────────────────────────── #
# EXPLAIN output helpers                                                 #
# ────────────────────────────────────────────────────────────────────── #

def _parse_plan(rows: list[str]) -> dict[str, object]:
    """Extract scan type, execution time, and planning time from EXPLAIN rows."""
    scan_type: str          = "Unknown"
    exec_ms:   float | None = None
    plan_ms:   float | None = None

    for row in rows:
        if scan_type == "Unknown":
            for label in ("Index Scan", "Bitmap Heap Scan", "Seq Scan"):
                if label in row:
                    scan_type = label
                    break

        m = re.search(r"Execution Time:\s*([\d.]+)\s*ms", row)
        if m:
            exec_ms = float(m.group(1))

        m = re.search(r"Planning Time:\s*([\d.]+)\s*ms", row)
        if m:
            plan_ms = float(m.group(1))

    return {"scan_type": scan_type, "exec_ms": exec_ms, "plan_ms": plan_ms}


def _fmt_ms(ms: float | None) -> str:
    return f"{ms:.3f} ms" if ms is not None else "n/a"


def _print_plan(rows: list[str]) -> None:
    for row in rows:
        print(f"    {dim(row)}")


def _section(num: str, title: str) -> None:
    print(SEP)
    print(bold(f"  [{num}]  {title}"))
    print(SEP)
    print()


# ────────────────────────────────────────────────────────────────────── #
# Demo                                                                   #
# ────────────────────────────────────────────────────────────────────── #

async def run_demo() -> None:
    explain_sql = text(
        "EXPLAIN (ANALYZE, BUFFERS) "
        "SELECT * FROM leads WHERE ai_score = :score"
    )

    async with AsyncSessionFactory() as session:

        # ── Header ─────────────────────────────────────────────────── #
        print()
        print(bold(cyan(SEP2)))
        print(bold(cyan("  LeadPulse AI  ·  B-Tree Index Performance Demo")))
        print(bold(cyan(SEP2)))
        print(f"  {bold('Запрос')} : SELECT * FROM leads WHERE ai_score = {FILTER_SCORE}")
        print(f"  {bold('Индекс')} : {INDEX_NAME}  ON  leads(ai_score)  [B-Tree]")
        print()

        # Ensure the planner has fresh statistics before Stage 1.
        await session.execute(text("ANALYZE leads"))
        await session.commit()

        # ══════════════════════════════════════════════════════════════
        #  ЭТАП 1 — Без индекса
        # ══════════════════════════════════════════════════════════════
        _section("1/4", "БЕЗ ИНДЕКСА  ·  EXPLAIN ANALYZE")

        result = await session.execute(explain_sql, {"score": FILTER_SCORE})
        rows_before = [row[0] for row in result.fetchall()]
        before = _parse_plan(rows_before)

        _print_plan(rows_before)
        print()
        print(f"  {red('▶ Тип сканирования   : ' + before['scan_type'])}")
        print(f"  {red('▶ Время выполнения   : ' + _fmt_ms(before['exec_ms']))}")
        print(f"  {dim('▶ Время планирования : ' + _fmt_ms(before['plan_ms']))}")
        print()

        # ══════════════════════════════════════════════════════════════
        #  ЭТАП 2 — Создание индекса
        # ══════════════════════════════════════════════════════════════
        _section("2/4", "СОЗДАНИЕ ИНДЕКСА")

        print(f"  {dim('CREATE INDEX ' + INDEX_NAME + ' ON leads(ai_score)')}")
        t0 = time.perf_counter()
        await session.execute(
            text(f"CREATE INDEX IF NOT EXISTS {INDEX_NAME} ON leads(ai_score)")
        )
        await session.commit()
        create_elapsed = time.perf_counter() - t0

        print(f"  {yellow('▶ Индекс создан за ' + f'{create_elapsed:.3f} с')}")
        print()

        # ══════════════════════════════════════════════════════════════
        #  ЭТАП 3 — С индексом
        # ══════════════════════════════════════════════════════════════
        _section("3/4", "С ИНДЕКСОМ  ·  EXPLAIN ANALYZE")

        # On a 10k-row table the planner may still prefer Seq Scan even
        # with an index, because the whole table fits in ~100 buffer pages.
        # SET enable_seqscan = off forces the planner to show the index
        # execution path — a standard technique for index demos on small
        # datasets. On a 100k+ row table this hint is not needed.
        await session.execute(text("SET enable_seqscan = off"))
        result = await session.execute(explain_sql, {"score": FILTER_SCORE})
        rows_after = [row[0] for row in result.fetchall()]
        await session.execute(text("SET enable_seqscan = on"))
        after = _parse_plan(rows_after)

        _print_plan(rows_after)
        print()
        print(f"  {green('▶ Тип сканирования   : ' + after['scan_type'])}")
        print(f"  {green('▶ Время выполнения   : ' + _fmt_ms(after['exec_ms']))}")
        print(f"  {dim('▶ Время планирования : ' + _fmt_ms(after['plan_ms']))}")
        print()

        # ══════════════════════════════════════════════════════════════
        #  ЭТАП 4 — Очистка
        # ══════════════════════════════════════════════════════════════
        _section("4/4", "ОЧИСТКА")

        print(f"  {dim('DROP INDEX IF EXISTS ' + INDEX_NAME)}")
        await session.execute(text(f"DROP INDEX IF EXISTS {INDEX_NAME}"))
        await session.commit()
        print(f"  {dim('▶ Индекс удалён. Тест можно запустить повторно.')}")
        print()

        # ══════════════════════════════════════════════════════════════
        #  ИТОГ
        # ══════════════════════════════════════════════════════════════
        print(bold(cyan(SEP2)))
        print(bold(cyan("  ИТОГ СРАВНЕНИЯ")))
        print(bold(cyan(SEP2)))
        print()

        L = 22    # label column width
        M = 18    # "before" column width

        print(bold(
            f"  {'Метрика':<{L}}  {'Без индекса':<{M}}  {'С индексом'}"
        ))
        print(f"  {SEP}")

        def _row(label: str, val_b: str, val_a: str,
                 color_b=red, color_a=green) -> None:
            # Pad before coloring so ANSI codes don't break alignment.
            print(
                f"  {label:<{L}}"
                f"  {color_b(f'{val_b:<{M}}')}"
                f"  {color_a(val_a)}"
            )

        _row("Тип сканирования",
             before["scan_type"],
             after["scan_type"])

        _row("Время выполнения",
             _fmt_ms(before["exec_ms"]),
             _fmt_ms(after["exec_ms"]))

        _row("Время планирования",
             _fmt_ms(before["plan_ms"]),
             _fmt_ms(after["plan_ms"]),
             color_b=dim, color_a=dim)

        if before["exec_ms"] and after["exec_ms"] and after["exec_ms"] > 0:
            speedup = before["exec_ms"] / after["exec_ms"]
            _row("Ускорение", "—", f"x{speedup:.1f}",
                 color_b=dim,
                 color_a=lambda s: bold(green(s)))

        print()
        print(bold(cyan(SEP2)))
        print()


if __name__ == "__main__":
    asyncio.run(run_demo())
