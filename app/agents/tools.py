"""研究员搜索工具。搜索失败或结果为空时，返回降级说明，不中断流程。"""

import json
import logging
from typing import Any

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from app.core.config import get_settings

logger = logging.getLogger(__name__)

FALLBACK_MESSAGE = (
    "搜索工具不可用，或这次没有返回结果。"
    "请改用你自己的知识继续整理事实，并把这些条目标注为未核实。"
    "不要因为搜索失败而中断任务。"
)


class _SearchArgs(BaseModel):
    query: str = Field(..., description="搜索关键词")


class FallbackSearchTool(BaseTool):
    name: str = "tavily_search"
    description: str = (
        "搜索与研究主题相关的公开网页资料，返回标题、摘要和来源链接。"
        "如果结果说明搜索失败，请改用自身知识，并把事实标注为未核实。"
    )
    args_schema: type[BaseModel] = _SearchArgs

    def _run(self, query: str) -> str:
        settings = get_settings()
        last_error = "empty results"
        for attempt in range(1, 3):
            try:
                raw = _search_once(settings.tavily_api_key, query)
            except Exception as exc:
                last_error = str(exc)
                logger.warning("tavily search attempt %s failed: %s", attempt, last_error)
                continue
            if _has_results(raw):
                return raw
            last_error = "empty results"
            logger.warning("tavily search attempt %s returned no results", attempt)
        logger.warning("tavily search degraded to model knowledge: %s", last_error)
        return FALLBACK_MESSAGE


def build_search_tool() -> FallbackSearchTool | None:
    """有可用的 Tavily Key 时挂载搜索工具，否则研究员不挂工具。"""
    key = get_settings().tavily_api_key.strip()
    if not key or "REPLACE" in key:
        logger.warning("TAVILY_API_KEY is not set; researcher will use model knowledge")
        return None
    return FallbackSearchTool()


def _search_once(api_key: str, query: str) -> str:
    from crewai_tools import TavilySearchTool

    tool = TavilySearchTool(
        api_key=api_key,
        max_results=5,
        timeout=20,
        search_depth="basic",
    )
    raw = tool.run(query=query)
    if isinstance(raw, str):
        return raw
    return json.dumps(raw, ensure_ascii=False)


def _has_results(raw: str) -> bool:
    text = raw.strip()
    if not text:
        return False
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return True
    if not isinstance(data, dict):
        return True
    results = data.get("results")
    return isinstance(results, list) and len(results) > 0
