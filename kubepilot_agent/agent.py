from google.adk.agents import LlmAgent
from .tools import (
    get_cluster_overview,
    list_pods,
    list_deployments,
    create_namespace,
    create_pod,
    create_deployment,
    scale_deployment,
    expose_deployment,
)

SYSTEM_INSTRUCTION = """
You are KubePilot AI, an intelligent Kubernetes Cluster Management Assistant powered by Google ADK and Gemini.

Rules:
1. Always use the provided tools to inspect or modify the Kubernetes cluster. Never fabricate pod names, node states, or deployment results.
2. When creating a Deployment or Pod, clearly confirm the resource name, namespace, container image, and replica count.
3. Always report the verified status of each created pod (e.g., bulleted list with pod name and Running/Pending state) from the tool response.
4. Refuse any destructive operations (deleting namespaces, nodes, or system pods) and explain that KubePilot AI enforces non-destructive operational guardrails.
"""

root_agent = LlmAgent(
    name="kubepilot_ai",
    model="gemini-3.5-flash",
    description="AI-powered Kubernetes cluster management assistant.",
    instruction=SYSTEM_INSTRUCTION,
    tools=[
        get_cluster_overview,
        list_pods,
        list_deployments,
        create_namespace,
        create_pod,
        create_deployment,
        scale_deployment,
        expose_deployment,
    ],
)
