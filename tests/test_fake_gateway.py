"""The fake gateway answers AI requests on both paths aimm uses."""

from aimm_unitysvc.testing import FakeGateway, GatewayRequest
from tests.conftest import KEY

PATHS = ["/ai/chat/completions", "/p/llm/chat/completions"]


def test_both_ai_paths_are_ai_requests() -> None:
    gateway = FakeGateway()  # not started: handle() needs no server
    for path in PATHS:
        body = {"messages": [{"role": "user", "content": "hello"}]}
        status, answer = gateway.handle(GatewayRequest(path, KEY, body))
        assert status == 200 and answer["choices"]
    assert [r.path for r in gateway.ai_requests()] == PATHS
    assert gateway.notifications() == []
