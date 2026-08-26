"""parser 单元测试：响应解析的各种边界情况。"""
from skynet_mcp.parser import parse_response


def test_welcome_stripped_and_ok():
    raw = "Welcome to skynet console\n:01000004\tsnlua cmaster\n<CMD OK>\n"
    r = parse_response(raw)
    assert r.ok
    assert r.output == ":01000004\tsnlua cmaster"
    assert r.has_marker


def test_no_welcome_line():
    raw = ":01000004\tsnlua cmaster\n<CMD OK>\n"
    r = parse_response(raw)
    assert r.ok
    assert r.output == ":01000004\tsnlua cmaster"


def test_error_marker():
    raw = (
        "Welcome to skynet console\n"
        "Invalid command, type help for command list\n"
        "<CMD Error>\n"
    )
    r = parse_response(raw)
    assert not r.ok
    assert "Invalid command" in r.output
    assert r.has_marker


def test_empty_output_ok():
    raw = "Welcome to skynet console\n<CMD OK>\n"
    r = parse_response(raw)
    assert r.ok
    assert r.output == ""


def test_no_marker_is_error():
    raw = "Welcome to skynet console\nsome partial output"
    r = parse_response(raw)
    assert not r.ok
    assert not r.has_marker
    assert "some partial output" in r.output


def test_empty_raw_is_error():
    r = parse_response(b"")
    assert not r.ok
    assert r.output == ""


def test_bytes_input_with_utf8():
    raw = "Welcome to skynet console\n测试中文输出\n<CMD OK>\n".encode("utf-8")
    r = parse_response(raw)
    assert r.ok
    assert "测试中文输出" in r.output


def test_help_table_output():
    raw = (
        "Welcome to skynet console\n"
        "help\tThis help message\n"
        "list\tList all the service\n"
        "<CMD OK>\n"
    )
    r = parse_response(raw)
    assert r.ok
    assert "list\tList all the service" in r.output
    assert "help\tThis help message" in r.output


def test_garbage_bytes_replaced():
    raw = b"Welcome to skynet console\n\xff\xfe bad bytes\n<CMD OK>\n"
    r = parse_response(raw)
    assert r.ok
    assert "\ufffd" in r.output  # 替换字符
