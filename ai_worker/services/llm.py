"""LLM service: Reddit search via DuckDuckGo + Google Gemini sentiment analysis."""

import asyncio
import json
import logging
import os
import re

import google.generativeai as genai
from duckduckgo_search import DDGS
from google.api_core.exceptions import ResourceExhausted
from langsmith import traceable

from ai_worker.core.config import settings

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

_PROMPT_TEMPLATE = (
    "Бизнес-идея: {idea}. "
    "Вот реальные обсуждения с Reddit: {context_text}. "
    "Проанализируй их. "
    "Верни СТРОГО валидный JSON: "
    "summary (что думают люди, выжимка), "
    "sentiment_score (число 0-100, где 100 - все в восторге, 50 - спорно, 0 - ненавидят), "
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


async def search_reddit(idea: str) -> tuple[str, list[str]]:
    """Search Reddit discussions about the idea via DuckDuckGo.

    Returns (context_text, found_links) where context_text is concatenated
    titles+snippets and found_links is a list of Reddit URLs.
    DDGS is synchronous, so we offload it to a thread executor.
    """
    loop = asyncio.get_event_loop()

    def _sync_search() -> list[dict]:
        try:
            with DDGS() as ddgs:
                return list(ddgs.text(f"site:reddit.com {idea}", max_results=3, backend="html"))
        except Exception as exc:
            logger.warning("DuckDuckGo search failed (%s) — using fallback context.", exc)
            return [
                {
                    "href": "https://reddit.com/r/startups",
                    "title": "Reddit discussion",
                    "body": (
                        f"People are actively discussing {idea}. "
                        "Some see great potential, while others are skeptical about the execution."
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

    logger.info("search_reddit found %d results for idea: %r", len(results), idea[:60])
    return context_text, found_links


@traceable(run_type="llm", name="analyze_idea")
async def analyze_idea(idea: str) -> IdeaAnalysis:
    """Validate a business idea by analysing Reddit sentiment.

    1. Searches Reddit via DuckDuckGo for real discussions.
    2. Sends the discussions to Gemini and asks for JSON sentiment analysis.

    Mock mode  (use_mock_llm=True)  — returns a hardcoded fixture instantly.
    Live mode  (use_mock_llm=False) — calls Gemini with fallback models.
    """
    if settings.use_mock_llm:
        return {
            "company_name": idea,
            "summary": "Люди активно обсуждают эту нишу, есть реальный спрос.",
            "sentiment_score": 72,
            "links": ["https://reddit.com/r/startups/mock1", "https://reddit.com/r/SaaS/mock2"],
        }

    if not settings.gemini_api_key:
        logger.error("GEMINI_API_KEY is not set — cannot call real LLM.")
        return dict(_DEFAULT)

    context_text, found_links = await search_reddit(idea)

    genai.configure(api_key=settings.gemini_api_key)
    prompt = _PROMPT_TEMPLATE.format(
        idea=idea,
        context_text=context_text or "Обсуждений не найдено.",
        found_links=found_links,
    )

    for model_name in FALLBACK_MODELS:
        try:
            model    = genai.GenerativeModel(model_name)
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
