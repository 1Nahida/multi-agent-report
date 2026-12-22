from crewai import Crew, Process

from app.agents.agents import agent_prompts_ready, build_agents
from app.agents.tasks import build_tasks, task_prompts_ready
from app.core.config import get_settings


class PromptsNotReadyError(RuntimeError):
    """Agent 或 Task 文案仍为空，拒绝调用模型。"""


def assert_prompts_ready() -> None:
    missing: list[str] = []
    if not agent_prompts_ready():
        missing.append("app/agents/agents.py")
    if not task_prompts_ready():
        missing.append("app/agents/tasks.py")
    if missing:
        raise PromptsNotReadyError("prompts are empty in: " + ", ".join(missing))


def run_report(topic: str) -> str:
    settings = get_settings()
    if not settings.deepseek_api_key or "REPLACE" in settings.deepseek_api_key:
        raise RuntimeError("DEEPSEEK_API_KEY is not set")
    assert_prompts_ready()

    agents = build_agents()
    tasks = build_tasks(agents)
    crew = Crew(
        agents=[agents["researcher"], agents["analyst"], agents["writer"]],
        tasks=tasks,
        process=Process.sequential,
        verbose=True,
    )
    result = crew.kickoff(inputs={"topic": topic})
    raw = getattr(result, "raw", None)
    return raw if isinstance(raw, str) and raw else str(result)
