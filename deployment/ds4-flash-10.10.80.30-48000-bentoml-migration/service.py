from __future__ import annotations

from contextlib import asynccontextmanager
import logging
import os
import typing
from urllib.parse import urlsplit

import aiohttp
import anyio
import bentoml
import httpx
import pydantic
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route
from yarl import URL

logger = logging.getLogger(__name__)


def inference_cli_args(engine: str, cli_args: list[str]) -> list[str]:
    args = without_tracing_args(cli_args)
    endpoint = os.environ.get("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", "").strip() or "http://jaeger.jaeger.svc.cluster.local:4317"
    protocol = os.environ.get("OTEL_EXPORTER_OTLP_TRACES_PROTOCOL", "").strip() or "grpc"
    parsed = urlsplit(endpoint)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.query or parsed.fragment:
        raise ValueError("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT must be an HTTP(S) collector URL")
    if protocol not in {"grpc", "http/protobuf"}:
        raise ValueError("OTEL_EXPORTER_OTLP_TRACES_PROTOCOL must be grpc or http/protobuf")
    if protocol == "grpc" and parsed.path not in {"", "/"}:
        raise ValueError("gRPC collector endpoint must not contain a URL path")
    if protocol == "http/protobuf" and parsed.path in {"", "/"}:
        endpoint = endpoint.rstrip("/") + "/v1/traces"
    os.environ["OTEL_EXPORTER_OTLP_TRACES_ENDPOINT"] = endpoint
    os.environ["OTEL_EXPORTER_OTLP_TRACES_PROTOCOL"] = protocol
    set_tracing_instance_attributes()
    if engine == "sglang":
        args.append("--enable-trace")
    return [*args, "--otlp-traces-endpoint", endpoint]


def without_tracing_args(cli_args: list[str]) -> list[str]:
    result: list[str] = []
    skip_value = False
    for arg in cli_args:
        if skip_value:
            skip_value = False
            if not arg.startswith("--"):
                continue
        if arg == "--otlp-traces-endpoint":
            skip_value = True
        elif arg != "--enable-trace" and not arg.startswith(("--otlp-traces-endpoint=", "--enable-trace=")):
            result.append(arg)
    return result


def set_tracing_instance_attributes() -> None:
    hostname = os.environ.get("HOSTNAME", "").strip()
    if not hostname:
        return
    attributes = [
        item for item in os.environ.get("OTEL_RESOURCE_ATTRIBUTES", "").split(",")
        if item.strip() and item.partition("=")[0].strip() not in {"service.instance.id", "k8s.pod.name"}
    ]
    attributes.extend([f"service.instance.id={hostname}", f"k8s.pod.name={hostname}"])
    os.environ["OTEL_RESOURCE_ATTRIBUTES"] = ",".join(attributes)


if typing.TYPE_CHECKING:
    from starlette.types import Message, Receive, Scope, Send

    Jsonable = list[str] | list[dict[str, str]] | None
else:
    Jsonable = typing.Any


class BentoArgs(pydantic.BaseModel):

    # ===== 基础配置 =====
    # engine 决定 __command__ 启动命令 (sglang.launch_server / vllm serve)。
    # Literal 无默认值 — bento_args.yaml 漏配/拼错时 import 即校验失败,
    # 不允许静默选错引擎。
    engine: typing.Literal["sglang", "vllm"]
    name: str = "qwen3-8b"
    engine_port: int = 8000

    # ===== 引擎参数 =====
    cli_args: list[str] = pydantic.Field(default_factory=list)

    exclude: list[str] = pydantic.Field(
        default_factory=lambda: ["*.pth", "*.pt", "original/**/*"]
    )

    @property
    def additional_cli_args(self) -> list[str]:

        return inference_cli_args(self.engine, self.cli_args)

    @property
    def runtime_envs(self) -> list[dict[str, str]]:
        return [
            # {"name": "CUDA_VISIBLE_DEVICES", "value": "0"},
        ]


bento_args = bentoml.use_arguments(BentoArgs)


@bentoml.service(
    name=bento_args.name,
    envs=bento_args.runtime_envs,
    traffic={"timeout": 300},
    endpoints={"readyz": "/health"},
    workers=1,
)
class Model:

    def __command__(self) -> list[str]:
        common = [
            "--served-model-name",
            bento_args.name,
            "--host",
            "0.0.0.0",
            "--port",
            str(bento_args.engine_port),
        ]
        if bento_args.engine == "sglang":
            return [
                "python3",
                "-m",
                "sglang.launch_server",
                *common,
                *bento_args.additional_cli_args,
            ]
        return [
            "vllm",
            "serve",
            *common,
            *bento_args.additional_cli_args,
        ]

    async def __metrics__(self, content: str) -> str:

        client = typing.cast(
            httpx.AsyncClient,
            Model.context.state["client"]
        )

        try:
            response = await client.get(
                f"http://localhost:{bento_args.engine_port}/metrics",
                timeout=5.0,
            )
            response.raise_for_status()
        except (httpx.ConnectError, httpx.RequestError) as e:
            logger.error("Failed to get metrics: %s", e)
            return content
        else:
            return content + "\n" + response.text


HOP_BY_HOP_HEADERS = {
    b"connection",
    b"keep-alive",
    b"proxy-authenticate",
    b"proxy-authorization",
    b"te",
    b"trailer",
    b"transfer-encoding",
    b"upgrade",
}


def proxy_headers(
    headers: typing.Sequence[tuple[bytes, bytes]], *, request: bool = False
) -> list[tuple[bytes, bytes]]:
    excluded = HOP_BY_HOP_HEADERS | {
        field.strip().lower()
        for name, value in headers
        if name.lower() == b"connection"
        for field in value.split(b",")
    }
    if request:
        excluded.add(b"host")
    return [(name.lower(), value) for name, value in headers if name.lower() not in excluded]


@asynccontextmanager
async def inference_proxy_lifespan(app: Starlette) -> typing.AsyncIterator[None]:
    async with aiohttp.ClientSession(
        base_url=f"http://localhost:{bento_args.engine_port}",
        connector=aiohttp.TCPConnector(limit=512),
        timeout=aiohttp.ClientTimeout(),
        cookie_jar=aiohttp.DummyCookieJar(),
        auto_decompress=False,
        skip_auto_headers={"Accept-Encoding"},
    ) as client:
        app.state.client = client
        yield


class InferenceProxy:
    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        response_started = False
        response_finished = False

        async def watch_disconnect() -> None:
            message = await receive()
            if message["type"] == "http.disconnect" and not response_finished:
                proxy_scope.cancel()

        async def receive_body() -> Message:
            message = await receive()
            if message["type"] == "http.disconnect":
                proxy_scope.cancel()
            elif not message.get("more_body", False):
                # 请求体读完后才接管 receive，避免和上游上传争抢数据。
                tasks.start_soon(watch_disconnect)
            return message

        async def send_response(message: Message) -> None:
            nonlocal response_started, response_finished
            if message["type"] == "http.response.start":
                response_started = True
            elif not message.get("more_body", False):
                response_finished = True
            await send(message)

        async with anyio.create_task_group() as tasks:
            with anyio.CancelScope() as proxy_scope:
                await self.forward(Request(scope, receive_body), send_response)
            tasks.cancel_scope.cancel()

        if proxy_scope.cancel_called and not response_started:
            # BentoML 的超时中间件等到响应开始才结束等待。
            await Response(status_code=499)(scope, receive, send)

    async def forward(self, request: Request, send: Send) -> None:
        client: aiohttp.ClientSession = request.app.state.client
        url = URL.build(path="/" + request.path_params["path"], query=request.url.query or None)
        headers = [
            (name.decode("ascii"), value.decode("latin-1"))
            for name, value in proxy_headers(request.headers.raw, request=True)
        ]
        try:
            upstream = await client.post(url, headers=headers, data=request.stream())
        except aiohttp.ClientError as error:
            logger.error("Client error occurred while proxying request: %s", error)
            await Response("Upstream service unavailable.", status_code=503)(request.scope, request.receive, send)
            return

        try:
            await send({
                "type": "http.response.start",
                "status": upstream.status,
                "headers": proxy_headers(upstream.raw_headers),
            })
            async for chunk in upstream.content.iter_any():
                await send({"type": "http.response.body", "body": chunk, "more_body": True})
            await send({"type": "http.response.body", "body": b"", "more_body": False})
        finally:
            # 等待响应头由 aiohttp 在取消时清理，取得响应后由这里关闭连接。
            upstream.close()


Model.mount_asgi_app(
    Starlette(
        routes=[Route("/{path:path}", InferenceProxy(), methods=["POST"])],
        lifespan=inference_proxy_lifespan,
    ),
    name="inference-proxy",
)


# Serving responses carry the identity of the Pod that handled the request.
_POD_HEADER = b"x-cgllm-pod"
_MODEL_ATTRIBUTION_HEADER = b"x-cgllm-model-attribution"


class PodHeaderMiddleware:

    def __init__(self, app):
        self.app = app
        self.attribution_headers = [
            (name, value.encode("ascii"))
            for name, value in (
                (_POD_HEADER, os.environ.get("HOSTNAME", "")),
                (_MODEL_ATTRIBUTION_HEADER, os.environ.get("CGLLM_MODEL_ATTRIBUTION", "")),
            )
            if value and value.isascii() and all(32 < ord(char) < 127 for char in value)
        ]

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_attribution(message):
            if message["type"] == "http.response.start":
                headers = [
                    (name, value)
                    for name, value in message.get("headers", [])
                    if name.lower() not in (_POD_HEADER, _MODEL_ATTRIBUTION_HEADER)
                ]
                message["headers"] = headers + self.attribution_headers
            await send(message)

        await self.app(scope, receive, send_with_attribution)


Model.add_asgi_middleware(PodHeaderMiddleware)
