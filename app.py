import asyncio
import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from kubepilot_agent.agent import root_agent
from kubepilot_agent.tools import (
    get_cluster_overview,
    list_pods,
    list_deployments,
)

load_dotenv()

st.set_page_config(
    page_title="KubePilot AI | Intelligent Kubernetes Control Center",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom dark styling matching KubePilot AI dashboard
st.markdown(
    """
    <style>
    .stApp {
        background-color: #0e1117;
        color: #fafafa;
    }
    section[data-testid="stSidebar"] {
        background-color: #161920;
    }
    div[data-testid="stMetricValue"] {
        font-size: 2rem;
        font-weight: 700;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Initialize ADK Session & Runner in Streamlit session state
if "session_service" not in st.session_state:
    st.session_state.session_service = InMemorySessionService()
    st.session_state.runner = Runner(
        agent=root_agent,
        app_name="kubepilot_app",
        session_service=st.session_state.session_service,
    )
    st.session_state.user_id = "k8s_admin"
    st.session_state.session_id = "kubepilot_session_01"
    asyncio.run(
        st.session_state.session_service.create_session(
            app_name="kubepilot_app",
            user_id=st.session_state.user_id,
            session_id=st.session_state.session_id,
        )
    )

if "messages" not in st.session_state:
    st.session_state.messages = []


async def ask_kubepilot(prompt: str) -> str:
    content = types.Content(role="user", parts=[types.Part(text=prompt)])
    final_response = ""
    async for event in st.session_state.runner.run_async(
        user_id=st.session_state.user_id,
        session_id=st.session_state.session_id,
        new_message=content,
    ):
        if event.is_final_response() and event.content and event.content.parts:
            final_response = "".join(
                part.text for part in event.content.parts if getattr(part, "text", None)
            )
    return final_response or "Operation completed, but no text response was returned."


# Sidebar Navigation
with st.sidebar:
    st.markdown("## 🚀 KubePilot AI")
    st.caption("Intelligent Kubernetes Control Center")
    st.markdown("**Navigation**")
    page = st.radio(
        "Navigation",
        ["Overview", "Pods", "Nodes", "Namespaces", "Deployments", "AI Assistant"],
        index=5,
        label_visibility="collapsed",
    )
    st.divider()
    st.caption("Powered by Kubernetes + Google ADK + Gemini")
    st.divider()
    st.caption("KubePilot AI | Kubernetes AI Dashboard")


overview = get_cluster_overview()

if page == "Overview":
    st.markdown("# 🚀 KubePilot AI")
    st.caption("Kubernetes Cluster Overview")

    if overview["status"] == "success":
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Nodes", overview["node_count"])
        c2.metric("Namespaces", overview["namespace_count"])
        c3.metric("Pods", overview["pod_count"])
        c4.metric("Running Pods", overview["running_pod_count"])

        st.divider()
        col_left, col_right = st.columns(2)
        with col_left:
            st.subheader("Node Overview")
            st.dataframe(pd.DataFrame(overview["nodes"]), use_container_width=True, hide_index=True)
        with col_right:
            st.subheader("Namespace Overview")
            st.dataframe(
                pd.DataFrame({"Namespace": overview["namespaces"]}),
                use_container_width=True,
                hide_index=True,
            )

        st.subheader("Recent Pod Overview")
        st.dataframe(pd.DataFrame(overview["pods"]), use_container_width=True, hide_index=True)
    else:
        st.error(overview["message"])

elif page == "Pods":
    st.markdown("# 📦 Pods")
    ns_list = overview.get("namespaces", ["default"])
    default_idx = ns_list.index("default") if "default" in ns_list else 0
    selected_ns = st.selectbox("Select Namespace", ns_list, index=default_idx)

    pod_data = list_pods(selected_ns)
    if pod_data["status"] == "success":
        st.metric("Pods in Namespace", pod_data["count"])
        st.dataframe(pd.DataFrame(pod_data["pods"]), use_container_width=True, hide_index=True)
    else:
        st.error(pod_data["message"])

elif page == "Nodes":
    st.markdown("# 🖥️ Nodes")
    if overview["status"] == "success":
        st.metric("Total Nodes", overview["node_count"])
        st.dataframe(pd.DataFrame(overview["nodes"]), use_container_width=True, hide_index=True)

elif page == "Namespaces":
    st.markdown("# 🗂️ Namespaces")
    if overview["status"] == "success":
        st.metric("Total Namespaces", overview["namespace_count"])
        st.dataframe(
            pd.DataFrame({"Namespace": overview["namespaces"]}),
            use_container_width=True,
            hide_index=True,
        )

elif page == "Deployments":
    st.markdown("# 🚀 Deployments")
    ns_list = overview.get("namespaces", ["default"])
    default_idx = ns_list.index("default") if "default" in ns_list else 0
    selected_ns = st.selectbox("Select Namespace", ns_list, index=default_idx)

    dep_data = list_deployments(selected_ns)
    if dep_data["status"] == "success":
        st.metric("Total Deployments", dep_data["count"])
        st.dataframe(
            pd.DataFrame(dep_data["deployments"]),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.error(dep_data["message"])

elif page == "AI Assistant":
    st.markdown("# 🤖 KubePilot AI Assistant")
    st.caption("Ask questions about your Kubernetes cluster.")

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    if prompt := st.chat_input("Ask KubePilot about your cluster..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Executing Kubernetes operation via Google ADK..."):
                reply = asyncio.run(ask_kubepilot(prompt))
                st.markdown(reply)
        st.session_state.messages.append({"role": "assistant", "content": reply})
