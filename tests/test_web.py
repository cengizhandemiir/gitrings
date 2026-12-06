from gitrings.web import app


def test_auth_sends_a_state_and_refuses_a_callback_without_it() -> None:
    seen: dict[str, str] = {}
    app({"PATH_INFO": "/auth"}, lambda status, headers: seen.update(headers, status=status))
    state = seen["Set-Cookie"].split(";")[0].removeprefix("state=")
    assert seen["status"] == "302 Found" and f"state={state}" in seen["Location"]
    env = {"PATH_INFO": "/auth", "QUERY_STRING": "code=c&state=x", "HTTP_COOKIE": f"state={state}"}
    app(env, lambda status, headers: seen.update(status=status))
    assert seen["status"] == "400 Bad Request"
