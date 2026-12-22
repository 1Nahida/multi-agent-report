"""三个 Task。

描述里可以用 {topic}，Crew.kickoff(inputs={"topic": ...}) 会替换它。
分析任务只看研究任务；撰写任务看研究任务和分析任务。
"""

from crewai import Agent, Task

RESEARCH_DESCRIPTION = (
    "研究主题：{topic}\n"
    "请搜集并整理与该主题相关的关键事实与技术要点。"
    "优先使用搜索工具获取公开资料。"
    "只写可查证信息，包括技术定义、近期进展、代表性成果或产品，以及信息来源。"
    "不要做趋势判断，不要给出主观评价。"
    "如果搜索失败或没有结果，改用自身知识继续作答，并把这些条目标注为未核实。"
    "无法核实的内容单独列出，并标明未核实。"
)
RESEARCH_EXPECTED_OUTPUT = (
    "一份事实清单，按条目列出关键事实与技术要点。"
    "每条包含：事实陈述、依据或来源、是否已核实。"
    "不要包含趋势结论。"
)

ANALYSIS_DESCRIPTION = (
    "研究主题：{topic}\n"
    "请只根据上游研究员提供的事实清单，识别 3 到 5 条主要技术趋势。"
    "每条趋势必须能追溯到上游资料中的具体事实，不得引入新事实，不得自行搜索。"
    "如果上游资料不足以支持 3 条趋势，就只写能够被支持的趋势，并说明依据不足。"
)
ANALYSIS_EXPECTED_OUTPUT = (
    "3 到 5 条趋势判断。每条包含：趋势名称、判断说明、对应的上游事实依据。"
    "另外单列资料中已经暴露出的风险、争议或不确定性。"
    "不要新增上游没有的事实。"
)

WRITING_DESCRIPTION = (
    "研究主题：{topic}\n"
    "请把上游的事实清单和趋势判断组织成 Markdown 报告。"
    "不要新增观点，不要补充上游没有的事实，不要自行搜索。\n"
    "报告必须严格使用以下结构：\n"
    "# {topic} 技术趋势研究报告\n"
    "## 一、研究背景\n"
    "## 二、关键事实与技术要点\n"
    "## 三、主要趋势判断\n"
    "## 四、风险与不确定性\n"
    "## 五、结论"
)
WRITING_EXPECTED_OUTPUT = (
    "一份完整的 Markdown 报告，标题为「{topic} 技术趋势研究报告」，"
    "并依次包含研究背景、关键事实与技术要点、主要趋势判断、风险与不确定性、结论五个章节。"
    "内容只能来自上游任务的输出。"
)


def task_prompts_ready() -> bool:
    values = (
        RESEARCH_DESCRIPTION,
        RESEARCH_EXPECTED_OUTPUT,
        ANALYSIS_DESCRIPTION,
        ANALYSIS_EXPECTED_OUTPUT,
        WRITING_DESCRIPTION,
        WRITING_EXPECTED_OUTPUT,
    )
    return all(value.strip() for value in values)


def build_tasks(agents: dict[str, Agent]) -> list[Task]:
    research = Task(
        description=RESEARCH_DESCRIPTION,
        expected_output=RESEARCH_EXPECTED_OUTPUT,
        agent=agents["researcher"],
    )
    analysis = Task(
        description=ANALYSIS_DESCRIPTION,
        expected_output=ANALYSIS_EXPECTED_OUTPUT,
        agent=agents["analyst"],
        context=[research],
    )
    writing = Task(
        description=WRITING_DESCRIPTION,
        expected_output=WRITING_EXPECTED_OUTPUT,
        agent=agents["writer"],
        context=[research, analysis],
    )
    return [research, analysis, writing]
