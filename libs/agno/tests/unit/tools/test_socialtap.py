import json
from unittest.mock import patch

import httpx
import pytest

from agno.tools.socialtap import SocialTapTools

ALL_TOOLS = [
    "get_profile",
    "list_posts",
    "get_post",
    "list_comments",
    "get_transcript",
    "search_platform_posts",
]

PROFILE_BODY = {
    "data": {"platform": "tiktok", "username": "nasa", "metrics": {"follower_count": 1000}},
    "meta": {"request_id": "req_1", "platform": "tiktok"},
}

ERROR_BODY = {
    "error": {
        "code": "invalid_input",
        "message": 'unknown parameter "username"; did you mean "handle"?',
        "status": 400,
        "retryable": False,
    }
}


@pytest.fixture(autouse=True)
def clear_env(monkeypatch):
    monkeypatch.delenv("SOCIALTAP_API_KEY", raising=False)


@pytest.fixture
def tools():
    return SocialTapTools(api_key="test_key")


def _response(status_code=200, body=None):
    return httpx.Response(status_code=status_code, json=body if body is not None else PROFILE_BODY)


def test_api_key_from_env_var(monkeypatch):
    monkeypatch.setenv("SOCIALTAP_API_KEY", "env_key")
    assert SocialTapTools().api_key == "env_key"


def test_api_key_param_overrides_env_var(monkeypatch):
    monkeypatch.setenv("SOCIALTAP_API_KEY", "env_key")
    assert SocialTapTools(api_key="param_key").api_key == "param_key"


def test_missing_api_key_returns_error_without_request():
    with patch("agno.tools.socialtap.log_error") as mock_log_error:
        tools = SocialTapTools()
        mock_log_error.assert_called_once()

    with patch("agno.tools.socialtap.httpx.get") as mock_get:
        result = tools.get_profile("tiktok", "nasa")

    assert result == "Error: SOCIALTAP_API_KEY not set"
    mock_get.assert_not_called()


def test_registers_all_tools_by_default(tools):
    assert [tool.__name__ for tool in tools.tools] == ALL_TOOLS


def test_flags_disable_tools():
    tools = SocialTapTools(api_key="test_key", enable_list_comments=False, enable_search_platform_posts=False)
    assert [tool.__name__ for tool in tools.tools] == [
        "get_profile",
        "list_posts",
        "get_post",
        "get_transcript",
    ]


def test_all_overrides_flags():
    flags = {f"enable_{name}": False for name in ALL_TOOLS}
    tools = SocialTapTools(api_key="test_key", all=True, **flags)
    assert [tool.__name__ for tool in tools.tools] == ALL_TOOLS


def test_timeout_is_forwarded():
    tools = SocialTapTools(api_key="test_key", timeout=15)
    with patch("agno.tools.socialtap.httpx.get", return_value=_response()) as mock_get:
        tools.get_profile("tiktok", "nasa")

    assert mock_get.call_args.kwargs["timeout"] == 15


@pytest.mark.parametrize(
    "method, args, path, params",
    [
        ("get_profile", ("tiktok", "@nasa"), "tiktok/profile", {"handle": "@nasa"}),
        ("list_posts", ("instagram", "nasa"), "instagram/posts", {"handle": "nasa"}),
        ("list_posts", ("x", "nasa", "abc"), "x/posts", {"handle": "nasa", "cursor": "abc"}),
        ("get_post", ("reddit", "https://redd.it/1"), "reddit/post", {"url": "https://redd.it/1"}),
        ("list_comments", ("youtube", "https://youtu.be/1"), "youtube/comments", {"url": "https://youtu.be/1"}),
        ("get_transcript", ("youtube", "https://youtu.be/1"), "youtube/transcript", {"url": "https://youtu.be/1"}),
        (
            "get_transcript",
            ("tiktok", "https://vm.tiktok.com/1", "es"),
            "tiktok/transcript",
            {"url": "https://vm.tiktok.com/1", "lang": "es"},
        ),
        ("search_platform_posts", ("threads", "agno"), "threads/search_posts", {"query": "agno"}),
    ],
)
def test_tool_calls_endpoint(tools, method, args, path, params):
    with patch("agno.tools.socialtap.httpx.get", return_value=_response()) as mock_get:
        result = getattr(tools, method)(*args)

    assert mock_get.call_args.args[0] == f"https://socialtap.dev/v1/{path}"
    assert mock_get.call_args.kwargs["params"] == params
    assert mock_get.call_args.kwargs["headers"] == {"x-api-key": "test_key"}
    assert json.loads(result) == PROFILE_BODY


def test_platform_is_normalized(tools):
    with patch("agno.tools.socialtap.httpx.get", return_value=_response()) as mock_get:
        tools.get_profile(" TikTok ", "nasa")

    assert mock_get.call_args.args[0] == "https://socialtap.dev/v1/tiktok/profile"


@pytest.mark.parametrize("platform", ["", "../account", "tiktok/profile?x=", "you tube"])
def test_rejects_invalid_platform(tools, platform):
    with patch("agno.tools.socialtap.httpx.get") as mock_get:
        result = tools.get_profile(platform, "nasa")

    assert result.startswith("Error: unknown platform")
    mock_get.assert_not_called()


def test_api_error_returns_code_and_message(tools):
    with patch("agno.tools.socialtap.httpx.get", return_value=_response(400, ERROR_BODY)):
        result = tools.get_profile("tiktok", "nasa")

    assert result == ('Error from SocialTap (400): invalid_input: unknown parameter "username"; did you mean "handle"?')


def test_api_error_without_json_body(tools):
    response = httpx.Response(status_code=502, text="Bad Gateway")
    with patch("agno.tools.socialtap.httpx.get", return_value=response):
        result = tools.get_post("tiktok", "https://vm.tiktok.com/1")

    assert result == "Error from SocialTap (502): Bad Gateway"


def test_transport_error(tools):
    with patch("agno.tools.socialtap.httpx.get", side_effect=httpx.ConnectError("connection refused")):
        result = tools.get_post("tiktok", "https://vm.tiktok.com/1")

    assert result == "Error calling SocialTap: connection refused"
