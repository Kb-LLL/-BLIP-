import asyncio
import os
import sys


def configure_local_runtime() -> None:
    """Make the Windows local Gradio server less sensitive to proxy/VPN issues."""
    os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

    bypass_hosts = "127.0.0.1,localhost,::1"
    for name in ("NO_PROXY", "no_proxy"):
        current = os.environ.get(name, "")
        parts = [item.strip() for item in current.split(",") if item.strip()]
        for host in bypass_hosts.split(","):
            if host not in parts:
                parts.append(host)
        os.environ[name] = ",".join(parts)

    if os.environ.get("BLIP_KEEP_PROXY", "0") != "1":
        for proxy_name in (
            "HTTP_PROXY",
            "HTTPS_PROXY",
            "ALL_PROXY",
            "GIT_HTTP_PROXY",
            "GIT_HTTPS_PROXY",
            "http_proxy",
            "https_proxy",
            "all_proxy",
        ):
            os.environ.pop(proxy_name, None)

    if sys.platform.startswith("win"):
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


configure_local_runtime()

import gradio as gr

from src.common import PROJECT_ROOT
from src.ui.app import CSS, build_app


if __name__ == "__main__":
    port = int(os.environ.get("BLIP_SERVER_PORT", "7860"))
    server_name = os.environ.get("BLIP_SERVER_NAME", "127.0.0.1")
    app = build_app()
    app.queue(default_concurrency_limit=1).launch(
        server_name=server_name,
        server_port=port,
        inbrowser=False,
        share=False,
        show_error=True,
        strict_cors=False,
        allowed_paths=[str(PROJECT_ROOT)],
        enable_monitoring=False,
        css=CSS,
        theme=gr.themes.Default(primary_hue="blue", neutral_hue="gray"),
    )
