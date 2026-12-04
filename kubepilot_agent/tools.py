import json
import re
import subprocess
import time
from typing import Dict, Any

NAME_PATTERN = re.compile(r"^[a-z0-9]([-a-z0-9]*[a-z0-9])?$")
IMAGE_PATTERN = re.compile(r"^[a-zA-Z0-9._/-]+(:[a-zA-Z0-9._-]+)?$")
PROTECTED_NAMESPACES = {"kube-system", "kube-public", "kube-node-lease"}


def _validate_k8s_name(value: str, label: str) -> None:
    if not value or len(value) > 63 or not NAME_PATTERN.match(value):
        raise ValueError(
            f"Invalid {label} '{value}'. Must be lowercase alphanumeric and hyphens only."
        )


def _validate_image(image: str) -> None:
    if not image or len(image) > 128 or not IMAGE_PATTERN.match(image):
        raise ValueError(f"Invalid container image '{image}'.")


def _run_kubectl(args: list[str], timeout: int = 20) -> Dict[str, Any]:
    try:
        result = subprocess.run(
            ["kubectl", *args],
            capture_output=True,
            text=True,
            shell=False,
            timeout=timeout,
            check=False,
        )
        return {
            "ok": result.returncode == 0,
            "stdout": result.stdout.strip(),
            "stderr": result.stderr.strip(),
        }
    except subprocess.TimeoutExpired:
        return {"ok": False, "stdout": "", "stderr": "kubectl command timed out."}
    except FileNotFoundError:
        return {"ok": False, "stdout": "", "stderr": "kubectl binary not found on host."}


def get_cluster_overview() -> Dict[str, Any]:
    """Retrieve high-level counts and statuses for Nodes, Namespaces, and Pods."""
    nodes_res = _run_kubectl(["get", "nodes", "-o", "json"])
    ns_res = _run_kubectl(["get", "namespaces", "-o", "json"])
    pods_res = _run_kubectl(["get", "pods", "-A", "-o", "json"])

    if not (nodes_res["ok"] and ns_res["ok"] and pods_res["ok"]):
        return {
            "status": "error",
            "message": nodes_res["stderr"] or ns_res["stderr"] or pods_res["stderr"],
        }

    nodes_data = json.loads(nodes_res["stdout"]).get("items", [])
    ns_data = json.loads(ns_res["stdout"]).get("items", [])
    pods_data = json.loads(pods_res["stdout"]).get("items", [])

    nodes = []
    for n in nodes_data:
        conditions = n.get("status", {}).get("conditions", [])
        ready = next((c["status"] for c in conditions if c["type"] == "Ready"), "Unknown")
        nodes.append({
            "name": n["metadata"]["name"],
            "status": "Ready" if ready == "True" else "NotReady",
        })

    namespaces = [ns["metadata"]["name"] for ns in ns_data]

    pods = []
    running_count = 0
    for p in pods_data:
        phase = p.get("status", {}).get("phase", "Unknown")
        if phase == "Running":
            running_count += 1
        pods.append({
            "name": p["metadata"]["name"],
            "status": phase,
            "namespace": p["metadata"]["namespace"],
        })

    return {
        "status": "success",
        "node_count": len(nodes),
        "namespace_count": len(namespaces),
        "pod_count": len(pods),
        "running_pod_count": running_count,
        "nodes": nodes,
        "namespaces": namespaces,
        "pods": pods,
    }


def list_pods(namespace: str = "default") -> Dict[str, Any]:
    """List all pods and their status in a given Kubernetes namespace."""
    _validate_k8s_name(namespace, "namespace")
    res = _run_kubectl(["get", "pods", "-n", namespace, "-o", "json"])
    if not res["ok"]:
        return {"status": "error", "message": res["stderr"]}

    items = json.loads(res["stdout"]).get("items", [])
    pods = [
        {
            "name": item["metadata"]["name"],
            "status": item.get("status", {}).get("phase", "Unknown"),
            "namespace": namespace,
        }
        for item in items
    ]
    return {"status": "success", "namespace": namespace, "count": len(pods), "pods": pods}


def list_deployments(namespace: str = "default") -> Dict[str, Any]:
    """List all deployments in a specific Kubernetes namespace."""
    _validate_k8s_name(namespace, "namespace")
    res = _run_kubectl(["get", "deployments", "-n", namespace, "-o", "json"])
    if not res["ok"]:
        return {"status": "error", "message": res["stderr"]}

    items = json.loads(res["stdout"]).get("items", [])
    deployments = []
    for d in items:
        containers = d.get("spec", {}).get("template", {}).get("spec", {}).get("containers", [])
        image = containers[0]["image"] if containers else "unknown"
        status = d.get("status", {})
        deployments.append({
            "name": d["metadata"]["name"],
            "namespace": namespace,
            "replicas": d.get("spec", {}).get("replicas", 0),
            "ready": status.get("readyReplicas", 0),
            "available": status.get("availableReplicas", 0),
            "image": image,
        })
    return {
        "status": "success",
        "namespace": namespace,
        "count": len(deployments),
        "deployments": deployments,
    }


def create_namespace(name: str) -> Dict[str, Any]:
    """Create a new Kubernetes namespace."""
    _validate_k8s_name(name, "namespace")
    if name in PROTECTED_NAMESPACES:
        return {"status": "error", "message": f"Namespace '{name}' is protected."}

    res = _run_kubectl(["create", "namespace", name])
    if not res["ok"]:
        return {"status": "error", "message": res["stderr"]}
    return {"status": "success", "message": f"Namespace '{name}' created."}


def create_pod(name: str, image: str, namespace: str = "default") -> Dict[str, Any]:
    """Create a standalone Kubernetes Pod and verify its running state."""
    _validate_k8s_name(name, "pod name")
    _validate_image(image)
    _validate_k8s_name(namespace, "namespace")

    if namespace in PROTECTED_NAMESPACES:
        return {"status": "error", "message": f"Cannot create pods in protected namespace '{namespace}'."}

    res = _run_kubectl(["run", name, f"--image={image}", "-n", namespace])
    if not res["ok"]:
        return {"status": "error", "message": res["stderr"]}

    time.sleep(3)
    status_res = _run_kubectl(["get", "pod", name, "-n", namespace, "-o", "json"])
    phase = "Pending"
    if status_res["ok"]:
        phase = json.loads(status_res["stdout"]).get("status", {}).get("phase", "Pending")

    return {
        "status": "success",
        "pod": name,
        "namespace": namespace,
        "image": image,
        "pod_status": phase,
    }


def create_deployment(
    name: str, image: str, replicas: int = 1, namespace: str = "default"
) -> Dict[str, Any]:
    """Create a Kubernetes Deployment with specified replicas and verify pod readiness."""
    _validate_k8s_name(name, "deployment name")
    _validate_image(image)
    _validate_k8s_name(namespace, "namespace")

    if namespace in PROTECTED_NAMESPACES:
        return {"status": "error", "message": f"Cannot deploy into protected namespace '{namespace}'."}
    if not (1 <= replicas <= 10):
        return {"status": "error", "message": "Replicas must be between 1 and 10."}

    res = _run_kubectl([
        "create", "deployment", name,
        f"--image={image}",
        f"--replicas={replicas}",
        "-n", namespace,
    ])
    if not res["ok"]:
        return {"status": "error", "message": res["stderr"]}

    # Poll briefly until replicas are scheduled and running
    verified_pods = []
    for _ in range(8):
        time.sleep(2)
        pod_res = _run_kubectl([
            "get", "pods", "-n", namespace,
            "-l", f"app={name}",
            "-o", "json",
        ])
        if pod_res["ok"]:
            items = json.loads(pod_res["stdout"]).get("items", [])
            verified_pods = [
                {
                    "name": p["metadata"]["name"],
                    "status": p.get("status", {}).get("phase", "Pending"),
                }
                for p in items
            ]
            if len(verified_pods) == replicas and all(
                p["status"] == "Running" for p in verified_pods
            ):
                break

    return {
        "status": "success",
        "deployment": name,
        "namespace": namespace,
        "image": image,
        "requested_replicas": replicas,
        "verified_pods": verified_pods,
    }


def scale_deployment(name: str, replicas: int, namespace: str = "default") -> Dict[str, Any]:
    """Scale an existing Kubernetes Deployment to a new replica count."""
    _validate_k8s_name(name, "deployment name")
    _validate_k8s_name(namespace, "namespace")

    if namespace in PROTECTED_NAMESPACES:
        return {"status": "error", "message": f"Cannot scale resources in '{namespace}'."}
    if not (0 <= replicas <= 10):
        return {"status": "error", "message": "Replicas must be between 0 and 10."}

    res = _run_kubectl([
        "scale", "deployment", name,
        f"--replicas={replicas}",
        "-n", namespace,
    ])
    if not res["ok"]:
        return {"status": "error", "message": res["stderr"]}

    return {
        "status": "success",
        "deployment": name,
        "namespace": namespace,
        "replicas": replicas,
    }


def expose_deployment(
    name: str, port: int, target_port: int, service_type: str = "ClusterIP", namespace: str = "default"
) -> Dict[str, Any]:
    """Expose a Kubernetes Deployment as a Service (ClusterIP or NodePort)."""
    _validate_k8s_name(name, "deployment name")
    _validate_k8s_name(namespace, "namespace")

    if service_type not in {"ClusterIP", "NodePort"}:
        return {"status": "error", "message": "service_type must be ClusterIP or NodePort."}
    if not (1 <= port <= 65535 and 1 <= target_port <= 65535):
        return {"status": "error", "message": "Ports must be between 1 and 65535."}

    res = _run_kubectl([
        "expose", "deployment", name,
        f"--port={port}",
        f"--target-port={target_port}",
        f"--type={service_type}",
        "-n", namespace,
    ])
    if not res["ok"]:
        return {"status": "error", "message": res["stderr"]}

    return {
        "status": "success",
        "service": name,
        "namespace": namespace,
        "type": service_type,
        "port": port,
        "target_port": target_port,
    }
