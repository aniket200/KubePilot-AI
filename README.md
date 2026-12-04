# KubePilot AI

An AI-Powered Kubernetes Cluster Management Assistant built with **Python**, **Google ADK**, **Gemini**, and **Kubernetes (`kubectl`)**, paired with a **Streamlit** control center dashboard.

## Overview

KubePilot AI lets engineers, learners, and administrators inspect cluster state and perform routine Kubernetes operations through natural-language prompts alongside a multi-view cluster dashboard. Using **Google ADK** and **Gemini**, the agent interprets requests, selects predefined Python tools, executes guardrailed `kubectl` commands, and verifies pod readiness.

## Key Capabilities

- **Cluster Observability:** View cluster overview metrics, nodes, namespaces, pods, and deployments across namespaces (`default`, `kubepilot-lab`, etc.).
- **Natural-Language Cluster Actions:** Create deployments, standalone pods, namespaces, and services, or scale deployments using conversational prompts.
- **Automated Status Verification:** Polls created pods to verify replica counts and running states.
- **Deterministic Security Guardrails:** Validates resource names and container images via regex, runs `kubectl` with `shell=False`, blocks protected system namespaces (`kube-system`, `kube-public`, `kube-node-lease`), and rejects destructive actions.
- **Control Center UI:** Includes dedicated views for **Overview**, **Pods**, **Nodes**, **Namespaces**, **Deployments**, and **AI Assistant**.

## Tech Stack

- **Language:** Python
- **Agent Framework:** Google Agent Development Kit (ADK)
- **LLM:** Gemini (`gemini-3.5-flash`)
- **Orchestration:** Kubernetes API / `kubectl`
- **Frontend:** Streamlit

## Commands

- apt update -y
- mkdir -p ~/KubePilot-AI/kubepilot_agent
- cd ~/KubePilot-AI
- apt install python3.12-venv
- python3 -m venv venv
- source venv/bin/activate
- pip install -r requirements.txt
- streamlit run app.py --server.address 0.0.0.0 --server.port 8501


## Project Structure

```text
KubePilot-AI/
├── .env
├── .gitignore
├── README.md
├── requirements.txt
├── app.py
└── kubepilot_agent/
    ├── __init__.py
    ├── agent.py
    └── tools.py
