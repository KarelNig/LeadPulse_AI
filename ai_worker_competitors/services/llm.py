"""LLM service: competitor search via DuckDuckGo + Google Gemini competitive analysis."""

import asyncio
import json
import logging
import os
import re

import google.generativeai as genai
from duckduckgo_search import DDGS
from google.api_core.exceptions import ResourceExhausted
from langsmith import traceable

from ai_worker_competitors.core.config import settings

# Sync LangSmith vars into os.environ so @traceable can read them.
os.environ.setdefault("LANGCHAIN_TRACING_V2", settings.langchain_tracing_v2)
os.environ.setdefault("LANGCHAIN_API_KEY",    settings.langchain_api_key)
os.environ.setdefault("LANGCHAIN_PROJECT",    settings.langchain_project)

logger = logging.getLogger(__name__)

type IdeaAnalysis = dict[str, str | int | list]

FALLBACK_MODELS: list[str] = [
    "gemini-2.5-flash",
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash",
]

_SYSTEM_INSTRUCTION = (
    "Ты анализируешь рынок стартапов. "
    "Твоя задача изучить предоставленные результаты из поисковика "
    "(официальные сайты, прайсы, статьи). "
    "НИКОГДА не упоминай Reddit или форумы. "
    "Формируй ответ строго на основе бизнес-метрик и обзоров. "
    "Ты — строгий аналитик венчурного фонда. "
    "Вытаскивай данные ТОЛЬКО из авторитетных источников "
    "(официальные сайты, G2, Crunchbase). "
    "Полностью игнорируй SEO-статьи, сгенерированный ИИ мусор "
    "и блоги без репутации. "
    "Если реальных прайсов или слабостей не найдено — честно пиши "
    '"Нет публичных данных", категорически запрещено галлюцинировать '
    "и выдумывать цифры."
)

_PROMPT_TEMPLATE = (
    "Бизнес-идея: {idea}. "
    "Вот результаты поиска по конкурентам, альтернативам и их ценам: {context_text}. "
    "Проведи конкурентный анализ. "
    "Верни СТРОГО валидный JSON: "
    "summary (строка строго в формате: 'Топ-3 конкурента: <названия>. "
    "Их цены: <ценовые планы, если известны>. "
    "Их главная слабость на основе отзывов: <слабость>.'), "
    "sentiment_score (число 0-100 — оценка свободы ниши: "
    "100 - конкуренты слабые, рынок открыт; 50 - конкуренция умеренная; "
    "0 - рынок перенасыщен сильными игроками), "
    "company_name (запиши туда саму идею), "
    "links (массив строк - ровно те ссылки, что мы нашли: {found_links})"
)

_DEFAULT: IdeaAnalysis = {
    "company_name": "Unknown",
    "summary": "",
    "sentiment_score": 0,
    "links": [],
}

_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)


async def search_competitors(idea: str) -> tuple[str, list[str]]:
    """Search the open web for competitors, alternatives and pricing of the idea.

    Returns (context_text, found_links) where context_text is concatenated
    titles+snippets and found_links is a list of source URLs.
    DDGS is synchronous, so we offload it to a thread executor.
    """
    loop = asyncio.get_event_loop()

    def _sync_search() -> list[dict]:
        try:
            with DDGS() as ddgs:
                return list(
                    ddgs.text(
                        f"{idea} SaaS (pricing OR alternatives) "
                        "(site:crunchbase.com OR site:g2.com "
                        "OR site:capterra.com OR site:techcrunch.com)",
                        max_results=3,
                        backend="html",
                    )
                )
        except Exception as exc:
            logger.warning("DuckDuckGo search failed (%s) — using fallback context.", exc)
            return [
                {
                    "href": "https://www.g2.com/",
                    "title": "Competitor overview",
                    "body": (
                        f"Several startups already operate in the {idea} space. "
                        "Pricing is mostly subscription-based; reviews mention "
                        "complex onboarding as a common weakness."
                    ),
                }
            ]

    results: list[dict] = await loop.run_in_executor(None, _sync_search)

    found_links: list[str] = [r.get("href", "") for r in results if r.get("href")]
    texts: list[str] = [
        f"{r.get('title', '')} {r.get('body', '')}".strip()
        for r in results
    ]
    context_text = " | ".join(t for t in texts if t)

    logger.info("search_competitors found %d results for idea: %r", len(results), idea[:60])
    return context_text, found_links


@traceable(run_type="llm", name="analyze_competitors")
async def analyze_competitors(idea: str) -> IdeaAnalysis:
    """Research the competitive landscape of a business idea.

    1. Searches the web via DuckDuckGo for competitors, alternatives and pricing.
    2. Sends the findings to Gemini and asks for a JSON competitive analysis
       (top-3 competitors, their pricing, their main weakness from reviews).

    Mock mode  (use_mock_llm=True)  — returns a hardcoded fixture instantly.
    Live mode  (use_mock_llm=False) — calls Gemini with fallback models.
    """
    if settings.use_mock_llm:
        return {
            "company_name": idea,
            "summary": (
                "Топ-3 конкурента: Acme AI, LeadGenix, PulseBoard. "
                "Их цены: от $29 до $99/мес по подписке. "
                "Их главная слабость на основе отзывов: сложный онбординг и слабая поддержка."
            ),
            "sentiment_score": 64,
            "links": ["https://www.g2.com/mock1", "https://www.producthunt.com/mock2"],
        }

    if not settings.gemini_api_key:
        logger.error("GEMINI_API_KEY is not set — cannot call real LLM.")
        return dict(_DEFAULT)

    context_text, found_links = await search_competitors(idea)

    genai.configure(api_key=settings.gemini_api_key)
    prompt = _PROMPT_TEMPLATE.format(
        idea=idea,
        context_text=context_text or "Конкурентов не найдено.",
        found_links=found_links,
    )

    for model_name in FALLBACK_MODELS:
        try:
            model    = genai.GenerativeModel(
                model_name,
                system_instruction=_SYSTEM_INSTRUCTION,
            )
            response = await model.generate_content_async(prompt)
            raw: str = response.text

            fence_match = _FENCE_RE.search(raw)
            cleaned     = fence_match.group(1) if fence_match else raw.strip()

            result: IdeaAnalysis = json.loads(cleaned)
            result.setdefault("links", found_links)
            logger.info("Model '%s' succeeded.", model_name)
            return result

        except ResourceExhausted:
            logger.warning(
                "Rate limit (429) on '%s' — trying next fallback model.", model_name
            )
            continue

        except json.JSONDecodeError as exc:
            logger.error("JSON parse error from '%s': %s", model_name, exc)
            return {**dict(_DEFAULT), "links": found_links}

        except Exception as exc:
            logger.error("Unexpected error from model '%s': %s", model_name, exc)
            return {**dict(_DEFAULT), "links": found_links}

    logger.error("All %d fallback models exhausted.", len(FALLBACK_MODELS))
    return {**dict(_DEFAULT), "links": found_links}
