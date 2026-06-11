"""
Seed script: clears the DB, inserts 10 fake Targets and 10 000 fake Leads.

Usage (from project root):
    python -m scripts.seed_10k

Requires the Postgres container to be running and .env to be present.
"""

import asyncio
import random
import sys
import time
import uuid

from faker import Faker
from sqlalchemy import insert, text

# Windows / asyncpg requires SelectorEventLoop (same quirk as alembic/env.py)
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from api_gateway.database.postgres import AsyncSessionFactory  # noqa: E402
from api_gateway.models.domain import LeadORM, TargetORM  # noqa: E402

# ------------------------------------------------------------------ #
# Configuration                                                        #
# ------------------------------------------------------------------ #

CHUNK_SIZE  = 1_000
TOTAL_LEADS = 10_000

TARGET_SEEDS = [
    {"name": "Jira",       "keywords": ["project management", "issue tracker", "agile"]},
    {"name": "Salesforce", "keywords": ["CRM", "sales", "pipeline"]},
    {"name": "Slack",      "keywords": ["messaging", "team chat", "collaboration"]},
    {"name": "HubSpot",    "keywords": ["marketing", "inbound", "leads"]},
    {"name": "Notion",     "keywords": ["wiki", "docs", "knowledge base"]},
    {"name": "Linear",     "keywords": ["engineering", "sprint", "roadmap"]},
    {"name": "Asana",      "keywords": ["tasks", "workflow", "project"]},
    {"name": "Monday.com", "keywords": ["work os", "automation", "team"]},
    {"name": "Trello",     "keywords": ["kanban", "boards", "cards"]},
    {"name": "Figma",      "keywords": ["design", "prototyping", "UI/UX"]},
]


# ------------------------------------------------------------------ #
# Seeding logic                                                        #
# ------------------------------------------------------------------ #

async def seed() -> None:
    fake = Faker("en_US")

    # Partition TOTAL_LEADS into (possibly unequal) chunks so the script
    # works correctly even if TOTAL_LEADS is not divisible by CHUNK_SIZE.
    chunk_offsets = range(0, TOTAL_LEADS, CHUNK_SIZE)
    total_chunks  = len(chunk_offsets)

    async with AsyncSessionFactory() as session:

        # ------------------------------------------------------------ #
        # 1. Очистка                                                     #
        # ------------------------------------------------------------ #
        print("Очищаю таблицы leads и targets...")
        await session.execute(text("TRUNCATE TABLE leads, targets CASCADE"))
        await session.commit()
        print("  Таблицы очищены.\n")

        # ------------------------------------------------------------ #
        # 2. Targets                                                     #
        # ------------------------------------------------------------ #
        print(f"Создаю {len(TARGET_SEEDS)} targets...")
        target_rows = [
            {
                "id":        uuid.uuid4(),
                "name":      t["name"],
                "keywords":  t["keywords"],
                "is_active": True,
            }
            for t in TARGET_SEEDS
        ]
        await session.execute(insert(TargetORM), target_rows)
        await session.commit()

        target_ids = [row["id"] for row in target_rows]
        names = ", ".join(t["name"] for t in TARGET_SEEDS)
        print(f"  Создано: {names}\n")

        # ------------------------------------------------------------ #
        # 3. Leads — bulk insert по CHUNK_SIZE                          #
        # ------------------------------------------------------------ #
        width = len(str(total_chunks))
        print(f"Вставляю {TOTAL_LEADS:,} leads чанками по {CHUNK_SIZE:,}...\n")
        t_global = time.perf_counter()

        for chunk_num, offset in enumerate(chunk_offsets, start=1):
            current_size = min(CHUNK_SIZE, TOTAL_LEADS - offset)
            t_chunk = time.perf_counter()

            batch = [
                {
                    "id":           uuid.uuid4(),
                    "target_id":    random.choice(target_ids),
                    "company_name": fake.company(),
                    "contact_info": fake.email(),
                    "source_url":   fake.url(),
                    "ai_score":     random.randint(1, 100),
                }
                for _ in range(current_size)
            ]

            await session.execute(insert(LeadORM), batch)
            await session.commit()

            elapsed = time.perf_counter() - t_chunk
            print(
                f"  Чанк {chunk_num:>{width}}/{total_chunks}"
                f"  [{current_size:,} записей]"
                f"  {elapsed:.2f}с"
            )

        total_elapsed = time.perf_counter() - t_global
        rps = TOTAL_LEADS / total_elapsed
        print(
            f"\nГотово!  "
            f"{TOTAL_LEADS:,} leads вставлено за {total_elapsed:.1f}с  "
            f"({rps:,.0f} записей/с)"
        )


if __name__ == "__main__":
    asyncio.run(seed())
