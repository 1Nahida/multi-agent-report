"""Streamlit 操作台。只通过 HTTP 调用 FastAPI，不直接运行 Agent。"""

from __future__ import annotations

import time
from pathlib import Path

import requests
import streamlit as st

DEFAULT_API_BASE = "http://127.0.0.1:8000"
TEST_TOPICS = (
    "低空经济产业技术趋势",
    "具身智能在人形机器人领域的技术趋势",
)
REQUEST_TIMEOUT = 15
POLL_SECONDS = 4
POLL_MAX_SECONDS = 15 * 60
ACTIVE_STATUSES = {"pending", "running"}


def _project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _default_api_key() -> str:
    env_path = _project_root() / ".env"
    if not env_path.exists():
        return ""
    for raw in env_path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        if key.strip() == "API_KEYS":
            return value.split(",", 1)[0].strip()
    return ""


def _headers(api_key: str) -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if api_key.strip():
        headers["X-API-Key"] = api_key.strip()
    return headers


def _request(method: str, url: str, api_key: str, **kwargs) -> requests.Response:
    return requests.request(
        method,
        url,
        headers=_headers(api_key),
        timeout=REQUEST_TIMEOUT,
        proxies={"http": None, "https": None},
        **kwargs,
    )


def check_health(api_base: str) -> tuple[bool, str]:
    url = api_base.rstrip("/") + "/healthz"
    try:
        response = _request("GET", url, api_key="")
    except requests.RequestException:
        return False, "无法连接 API。请先启动 FastAPI、Worker、MySQL 和 Redis。"
    if response.status_code != 200:
        return False, f"健康检查失败，HTTP {response.status_code}。"
    try:
        payload = response.json()
    except ValueError:
        return False, "健康检查返回了无法解析的内容。"
    if payload.get("status") == "ok":
        return True, "API 可用。"
    return False, "健康检查未返回 ok。"


def submit_report(api_base: str, api_key: str, topic: str) -> tuple[bool, str, dict | None]:
    url = api_base.rstrip("/") + "/api/v1/reports"
    try:
        response = _request("POST", url, api_key, json={"topic": topic})
    except requests.RequestException:
        return False, "提交失败：无法连接 API。请先启动 FastAPI、Worker、MySQL 和 Redis。", None

    if response.status_code == 401:
        return False, "认证失败：请检查侧边栏里的 X-API-Key。", None
    if response.status_code == 503:
        return False, "提交失败：任务已创建，但未能投递到 Worker。", None
    if response.status_code == 422:
        return False, "提交失败：主题不能为空，且长度不能超过 500 字。", None
    if response.status_code != 202:
        detail = response.text.strip() or f"HTTP {response.status_code}"
        return False, f"提交失败：{detail}", None

    try:
        payload = response.json()
    except ValueError:
        return False, "提交成功，但返回内容无法解析。", None
    if not payload.get("task_id"):
        return False, "提交成功，但返回里没有 task_id。", None
    return True, f"任务已提交，当前状态：{payload.get('status')}", payload


def query_report(api_base: str, api_key: str, task_id: str) -> tuple[bool, str, dict | None]:
    url = api_base.rstrip("/") + f"/api/v1/reports/{task_id}"
    try:
        response = _request("GET", url, api_key)
    except requests.RequestException:
        return False, "查询失败：无法连接 API。请先启动 FastAPI、Worker、MySQL 和 Redis。", None

    if response.status_code == 401:
        return False, "认证失败：请检查侧边栏里的 X-API-Key。", None
    if response.status_code == 404:
        return False, "没有找到这个 task_id。", None
    if response.status_code != 200:
        detail = response.text.strip() or f"HTTP {response.status_code}"
        return False, f"查询失败：{detail}", None

    try:
        payload = response.json()
    except ValueError:
        return False, "查询成功，但返回内容无法解析。", None
    return True, "查询成功。", payload


def _init_state() -> None:
    defaults = {
        "api_base": DEFAULT_API_BASE,
        "api_key": _default_api_key(),
        "topic": "",
        "manual_task_id": "",
        "last_task_id": "",
        "last_status": "",
        "last_topic": "",
        "last_report": "",
        "last_error": "",
        "submit_message": "",
        "submit_ok": False,
        "query_message": "",
        "query_ok": False,
        "poll_deadline": 0.0,
        "poll_expired": False,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _apply_task(payload: dict) -> None:
    st.session_state.last_task_id = payload.get("task_id", "")
    st.session_state.last_status = payload.get("status", "")
    st.session_state.last_topic = payload.get("topic", "")
    st.session_state.last_report = payload.get("report") or ""
    st.session_state.last_error = payload.get("error") or ""


def _refresh_current_task() -> None:
    task_id = st.session_state.last_task_id.strip()
    if not task_id:
        return
    ok, message, payload = query_report(
        st.session_state.api_base,
        st.session_state.api_key,
        task_id,
    )
    st.session_state.query_ok = ok
    st.session_state.query_message = message
    if ok and payload:
        _apply_task(payload)


def _render_task_panel() -> None:
    if not st.session_state.last_task_id:
        return

    st.subheader("任务进度")
    st.write(f"task_id：`{st.session_state.last_task_id}`")
    if st.session_state.last_topic:
        st.write(f"主题：{st.session_state.last_topic}")
    st.write(f"status：`{st.session_state.last_status or '未知'}`")

    status = st.session_state.last_status

    if st.button("刷新一次", key="refresh_task"):
        st.session_state.poll_deadline = time.time() + POLL_MAX_SECONDS
        st.session_state.poll_expired = False
        _refresh_current_task()
        st.rerun()

    if not st.session_state.query_ok and st.session_state.query_message:
        st.error(st.session_state.query_message)
        return

    if status in ACTIVE_STATUSES:
        if st.session_state.poll_expired:
            st.warning("自动刷新已停止：已等待超过 15 分钟。可以点「刷新一次」手动查询。")
        else:
            st.info("报告还在生成。此时正文为空是正常现象，页面会自动刷新。")
        return
    if status == "failed":
        st.error(st.session_state.last_error or "任务失败，但没有返回错误信息。")
        return
    if status == "done":
        report = st.session_state.last_report.strip()
        if not report:
            st.warning("任务已完成，但报告正文为空。")
            return
        st.subheader("报告结果")
        st.download_button(
            "下载 Markdown",
            data=report,
            file_name=f"{st.session_state.last_task_id}.md",
            mime="text/markdown",
        )
        st.markdown(report)
        return

    st.warning(f"收到未识别的状态：{status}")


def main() -> None:
    st.set_page_config(
        page_title="多 Agent 报告生成器",
        layout="centered",
        initial_sidebar_state="expanded",
    )
    _init_state()

    st.title("多 Agent 报告生成器")
    st.caption("本页只调用 FastAPI。报告仍由 Worker 异步生成。")

    with st.sidebar:
        st.header("连接设置")
        st.session_state.api_base = st.text_input("API 地址", value=st.session_state.api_base)
        st.session_state.api_key = st.text_input(
            "X-API-Key",
            value=st.session_state.api_key,
            type="password",
        )
        st.caption("API_KEYS 为空时可以不填。当前本地配置需要填写其中一个 Key。")

    st.subheader("服务状态")
    healthy, health_message = check_health(st.session_state.api_base)
    if healthy:
        st.success(health_message)
    else:
        st.error(health_message)
    st.write(f"当前 API：`{st.session_state.api_base}`")

    incoming_task_id = str(st.query_params.get("task_id", "")).strip()
    if incoming_task_id and st.session_state.get("loaded_query_task") != incoming_task_id:
        st.session_state.loaded_query_task = incoming_task_id
        st.session_state.manual_task_id = incoming_task_id
        st.session_state.last_task_id = incoming_task_id
        st.session_state.poll_deadline = time.time() + POLL_MAX_SECONDS
        st.session_state.poll_expired = False
        _refresh_current_task()

    busy = st.session_state.last_status in ACTIVE_STATUSES
    st.subheader("提交任务")
    left, right = st.columns(2)
    if left.button(TEST_TOPICS[0], use_container_width=True, disabled=busy):
        st.session_state.topic = TEST_TOPICS[0]
        st.rerun()
    if right.button(TEST_TOPICS[1], use_container_width=True, disabled=busy):
        st.session_state.topic = TEST_TOPICS[1]
        st.rerun()

    with st.form("submit_form"):
        topic = st.text_input("研究主题", value=st.session_state.topic, max_chars=500)
        submitted = st.form_submit_button("提交生成", type="primary", disabled=(not healthy) or busy)
    if submitted:
        st.session_state.topic = topic
        cleaned = topic.strip()
        if not cleaned:
            st.session_state.submit_ok = False
            st.session_state.submit_message = "请先填写研究主题。"
        else:
            ok, message, payload = submit_report(
                st.session_state.api_base,
                st.session_state.api_key,
                cleaned,
            )
            st.session_state.submit_ok = ok
            st.session_state.submit_message = message
            if ok and payload:
                st.session_state.last_task_id = payload["task_id"]
                st.session_state.last_status = payload.get("status", "pending")
                st.session_state.last_topic = cleaned
                st.session_state.last_report = ""
                st.session_state.last_error = ""
                st.session_state.query_ok = True
                st.session_state.query_message = ""
                st.session_state.manual_task_id = payload["task_id"]
                st.session_state.poll_deadline = time.time() + POLL_MAX_SECONDS
                st.session_state.poll_expired = False
                st.query_params["task_id"] = payload["task_id"]

    if st.session_state.submit_message:
        if st.session_state.submit_ok:
            st.success(st.session_state.submit_message)
        else:
            st.error(st.session_state.submit_message)

    st.subheader("查询已有任务")
    with st.form("query_form"):
        typed_task_id = st.text_input("task_id", value=st.session_state.manual_task_id)
        queried = st.form_submit_button("查询任务", disabled=not healthy)
    if queried:
        task_id = (typed_task_id or "").strip()
        st.session_state.manual_task_id = task_id
        if not task_id:
            st.session_state.query_ok = False
            st.session_state.query_message = "请先填写 task_id。"
            st.session_state.last_task_id = ""
            st.session_state.last_status = ""
            st.query_params.pop("task_id", None)
        else:
            st.session_state.last_task_id = task_id
            st.session_state.poll_deadline = time.time() + POLL_MAX_SECONDS
            st.session_state.poll_expired = False
            st.query_params["task_id"] = task_id
            _refresh_current_task()

    if st.session_state.query_message and not st.session_state.query_ok:
        st.error(st.session_state.query_message)

    polling = bool(st.session_state.last_task_id) and (
        st.session_state.last_status in ACTIVE_STATUSES
        or not st.session_state.last_status
    ) and not st.session_state.poll_expired

    @st.fragment(run_every=POLL_SECONDS if polling else None)
    def _task_progress() -> None:
        if not st.session_state.last_task_id:
            return
        if st.session_state.last_status in ACTIVE_STATUSES or not st.session_state.last_status:
            if time.time() >= st.session_state.poll_deadline:
                st.session_state.poll_expired = True
                st.rerun()
                return
            previous = st.session_state.last_status
            _refresh_current_task()
            if previous in ACTIVE_STATUSES and st.session_state.last_status not in ACTIVE_STATUSES:
                st.rerun()
                return
        _render_task_panel()

    _task_progress()


if __name__ == "__main__":
    main()
