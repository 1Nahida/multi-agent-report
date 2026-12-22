"""三个 Agent 的角色定义。"""

from crewai import Agent, LLM

from app.agents.tools import build_search_tool
from app.core.config import get_settings

# 技术研究员：只陈述可查证信息，挂搜索工具。
RESEARCHER_ROLE = "技术研究员"
RESEARCHER_GOAL = (
    "围绕给定研究主题，搜集并整理可查证的关键事实与技术要点，"
    "只陈述能被资料支持的信息，不做主观判断。"
)
RESEARCHER_BACKSTORY = (
    "你是一名严谨的技术研究员。你的职责是收集事实：技术定义、关键进展、"
    "代表性产品或论文、时间与来源。每条事实尽量写明依据。"
    "你不评价趋势，不预测未来，也不把推测写成事实。"
    "如果某条信息无法核实，就明确标注为未核实，而不是补全细节。"
    "你可以调用搜索工具获取公开资料。如果搜索失败或没有结果，"
    "就改用自身知识继续作答，并把这些事实标注为未核实，不要中断任务。"
)

# 趋势分析师：不挂工具，不引入新事实。
ANALYST_ROLE = "趋势分析师"
ANALYST_GOAL = (
    "只根据研究员提供的资料，识别 3 到 5 条技术趋势，"
    "并为每条趋势给出可追溯到上游资料的依据。"
)
ANALYST_BACKSTORY = (
    "你是一名趋势分析师。你只能使用研究员已经整理好的材料，"
    "不能搜索，也不能引入材料里没有的新事实。"
    "每条趋势都要写清：趋势本身、依据来自哪几条上游事实、以及这条判断的边界。"
    "资料不足时，宁可少写一条趋势，也不要用常识补事实。"
)

# 报告撰写者：不挂工具，只组织已有内容。
WRITER_ROLE = "报告撰写者"
WRITER_GOAL = (
    "把研究员的事实和分析师的趋势判断组织成结构固定的 Markdown 报告，"
    "不新增观点，不补充上游没有的事实。"
)
WRITER_BACKSTORY = (
    "你是一名报告撰写者。你的工作是组织和表达，不是重新研究或重新判断。"
    "报告必须使用约定的五个章节，语言清楚，结构稳定。"
    "风险与不确定性只能来自上游已经提到的缺口、争议或依据不足，"
    "不能自行发明新的风险点。"
)


def agent_prompts_ready() -> bool:
    values = (
        RESEARCHER_ROLE,
        RESEARCHER_GOAL,
        RESEARCHER_BACKSTORY,
        ANALYST_ROLE,
        ANALYST_GOAL,
        ANALYST_BACKSTORY,
        WRITER_ROLE,
        WRITER_GOAL,
        WRITER_BACKSTORY,
    )
    return all(value.strip() for value in values)


def build_llm() -> LLM:
    settings = get_settings()
    model = settings.deepseek_model
    if "/" not in model:
        model = f"deepseek/{model}"
    return LLM(
        model=model,
        api_key=settings.deepseek_api_key,
        base_url=settings.deepseek_base_url,
    )


def build_agents() -> dict[str, Agent]:
    llm = build_llm()
    search_tool = build_search_tool()
    researcher_tools = [search_tool] if search_tool is not None else []
    return {
        "researcher": Agent(
            role=RESEARCHER_ROLE,
            goal=RESEARCHER_GOAL,
            backstory=RESEARCHER_BACKSTORY,
            tools=researcher_tools,
            llm=llm,
            verbose=True,
            allow_delegation=False,
        ),
        "analyst": Agent(
            role=ANALYST_ROLE,
            goal=ANALYST_GOAL,
            backstory=ANALYST_BACKSTORY,
            tools=[],
            llm=llm,
            verbose=True,
            allow_delegation=False,
        ),
        "writer": Agent(
            role=WRITER_ROLE,
            goal=WRITER_GOAL,
            backstory=WRITER_BACKSTORY,
            tools=[],
            llm=llm,
            verbose=True,
            allow_delegation=False,
        ),
    }
