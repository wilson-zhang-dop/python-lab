"""
Pytest Best Practices — 最佳实践完整示例

覆盖 pytest 最常用的核心功能和推荐写法，每个 test 都可以直接运行。

运行方式:
    pytest test_pytest_best_practices.py -v -s
"""

import pytest
import os
import json
import tempfile
from typing import List, Dict
from dataclasses import dataclass
from unittest.mock import Mock, patch, MagicMock
from contextlib import contextmanager


# ============================================================
# Best Practice 1: 测试命名 — 清晰描述 行为 + 预期
# ============================================================
# 规则: test_<被测功能>_<场景>_<预期结果>
# 好: test_login_with_invalid_password_returns_401
# 差: test_login, test1, test_it_works

def calculate_discount(price: float, discount_pct: float) -> float:
    if discount_pct < 0 or discount_pct > 100:
        raise ValueError("Discount must be between 0 and 100")
    return round(price * (1 - discount_pct / 100), 2)


class TestCalculateDiscount:
    """Good: 按功能分组，测试名描述场景和预期"""

    def test_full_price_when_no_discount(self):
        assert calculate_discount(100, 0) == 100

    def test_half_price_when_50_percent_discount(self):
        assert calculate_discount(100, 50) == 50

    def test_free_when_100_percent_discount(self):
        assert calculate_discount(100, 100) == 0

    def test_raises_error_when_discount_negative(self):
        with pytest.raises(ValueError, match="between 0 and 100"):
            calculate_discount(100, -10)

    def test_raises_error_when_discount_over_100(self):
        with pytest.raises(ValueError, match="between 0 and 100"):
            calculate_discount(100, 150)

    def test_handles_float_precision(self):
        assert calculate_discount(99.99, 15) == 84.99


# ============================================================
# Best Practice 2: Arrange-Act-Assert (AAA) 模式
# ============================================================
# 每个测试分三段：准备数据 → 执行操作 → 验证结果

@dataclass
class User:
    name: str
    age: int
    email: str

    def is_adult(self) -> bool:
        return self.age >= 18

    def display_name(self) -> str:
        return f"{self.name} <{self.email}>"


class TestUserWithAAA:
    """每个测试清晰地分为 Arrange / Act / Assert 三段"""

    def test_adult_user_is_identified(self):
        # Arrange — 准备测试数据
        user = User(name="Alice", age=25, email="alice@test.com")

        # Act — 执行被测操作
        result = user.is_adult()

        # Assert — 验证结果
        assert result is True

    def test_minor_user_is_identified(self):
        # Arrange
        user = User(name="Bob", age=16, email="bob@test.com")

        # Act
        result = user.is_adult()

        # Assert
        assert result is False

    def test_display_name_format(self):
        # Arrange
        user = User(name="Charlie", age=30, email="charlie@test.com")

        # Act
        display = user.display_name()

        # Assert
        assert display == "Charlie <charlie@test.com>"


# ============================================================
# Best Practice 3: Fixture — 复用测试数据和 setup/teardown
# ============================================================

@pytest.fixture
def sample_user():
    """简单 fixture: 提供测试数据"""
    return User(name="TestUser", age=30, email="test@example.com")


@pytest.fixture
def user_list():
    """提供一组测试数据"""
    return [
        User("Alice", 25, "alice@test.com"),
        User("Bob", 17, "bob@test.com"),
        User("Charlie", 30, "charlie@test.com"),
    ]


@pytest.fixture
def temp_json_file():
    """
    yield fixture: 创建临时文件 (setup)，测试完自动清理 (teardown)
    这是 yield 在 pytest 中最重要的用法！
    """
    # Setup — yield 之前
    data = {"users": [{"name": "Alice", "age": 25}]}
    fd, path = tempfile.mkstemp(suffix=".json")
    with os.fdopen(fd, "w") as f:
        json.dump(data, f)

    yield path  # 把路径注入测试函数

    # Teardown — yield 之后，保证清理（即使测试失败）
    if os.path.exists(path):
        os.unlink(path)


class TestWithFixtures:

    def test_user_fixture(self, sample_user):
        """fixture 通过参数名自动注入"""
        assert sample_user.name == "TestUser"
        assert sample_user.is_adult() is True

    def test_filter_adults(self, user_list):
        adults = [u for u in user_list if u.is_adult()]
        assert len(adults) == 2

    def test_temp_file_exists_and_has_data(self, temp_json_file):
        """yield fixture 提供文件路径，测试完自动清理"""
        assert os.path.exists(temp_json_file)
        with open(temp_json_file) as f:
            data = json.load(f)
        assert data["users"][0]["name"] == "Alice"


# ============================================================
# Best Practice 4: 参数化 — 一个测试覆盖多种输入
# ============================================================
# 避免复制粘贴相似的测试，用 @pytest.mark.parametrize

@pytest.mark.parametrize("price, discount, expected", [
    (100, 0, 100),       # 无折扣
    (100, 10, 90),       # 10% off
    (100, 50, 50),       # 半价
    (100, 100, 0),       # 免费
    (99.99, 15, 84.99),  # 小数精度
    (0, 50, 0),          # 零价格
])
def test_discount_parametrized(price, discount, expected):
    """一个测试函数覆盖 6 种场景，比写 6 个测试更简洁"""
    assert calculate_discount(price, discount) == expected


@pytest.mark.parametrize("invalid_discount", [-1, -50, 101, 200])
def test_discount_rejects_invalid_values(invalid_discount):
    with pytest.raises(ValueError):
        calculate_discount(100, invalid_discount)


# 参数化 + id 标签，让输出更可读
@pytest.mark.parametrize("input_str, expected", [
    pytest.param("hello", "HELLO", id="lowercase"),
    pytest.param("Hello World", "HELLO WORLD", id="mixed_case"),
    pytest.param("", "", id="empty_string"),
    pytest.param("123", "123", id="numbers_unchanged"),
], ids=str)
def test_uppercase_with_ids(input_str, expected):
    assert input_str.upper() == expected


# ============================================================
# Best Practice 5: 异常测试 — 精确匹配异常类型和消息
# ============================================================

def divide(a: float, b: float) -> float:
    if b == 0:
        raise ZeroDivisionError("Cannot divide by zero")
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        raise TypeError("Arguments must be numbers")
    return a / b


class TestExceptionHandling:

    def test_raises_exact_exception_type(self):
        """验证异常类型"""
        with pytest.raises(ZeroDivisionError):
            divide(10, 0)

    def test_raises_with_message_match(self):
        """验证异常消息（支持正则）"""
        with pytest.raises(ZeroDivisionError, match="Cannot divide by zero"):
            divide(10, 0)

    def test_inspect_exception_details(self):
        """获取异常对象做更复杂的检查"""
        with pytest.raises(ZeroDivisionError) as exc_info:
            divide(10, 0)

        assert "zero" in str(exc_info.value).lower()
        assert exc_info.type is ZeroDivisionError

    def test_no_exception_for_valid_input(self):
        """确认正常输入不抛异常（直接调用即可）"""
        result = divide(10, 3)
        assert round(result, 2) == 3.33


# ============================================================
# Best Practice 6: Mock / Patch — 隔离外部依赖
# ============================================================

class EmailService:
    def send(self, to: str, subject: str, body: str) -> bool:
        """真实场景会连接 SMTP 服务器"""
        raise NotImplementedError("Real email service")


class UserService:
    def __init__(self, email_service: EmailService):
        self.email_service = email_service
        self.notifications_sent: List[str] = []

    def register(self, name: str, email: str) -> Dict:
        user = {"name": name, "email": email, "status": "active"}
        self.email_service.send(
            to=email,
            subject="Welcome!",
            body=f"Hello {name}, welcome!"
        )
        self.notifications_sent.append(email)
        return user


class TestMocking:
    """Mock 外部依赖，只测试自己的逻辑"""

    def test_register_sends_welcome_email(self):
        # Arrange — 用 Mock 替代真实 EmailService
        mock_email = Mock(spec=EmailService)
        mock_email.send.return_value = True
        service = UserService(mock_email)

        # Act
        user = service.register("Alice", "alice@test.com")

        # Assert — 验证业务逻辑
        assert user["name"] == "Alice"
        assert user["status"] == "active"

        # Assert — 验证 mock 被正确调用
        mock_email.send.assert_called_once_with(
            to="alice@test.com",
            subject="Welcome!",
            body="Hello Alice, welcome!"
        )

    def test_register_tracks_notifications(self):
        mock_email = Mock(spec=EmailService)
        service = UserService(mock_email)

        service.register("Alice", "alice@test.com")
        service.register("Bob", "bob@test.com")

        assert service.notifications_sent == ["alice@test.com", "bob@test.com"]
        assert mock_email.send.call_count == 2


# patch 装饰器：替换模块级别的对象
def get_current_time():
    """假装这是调用外部时间服务"""
    import time
    return time.time()


def create_audit_log(action: str) -> Dict:
    return {"action": action, "timestamp": get_current_time()}


class TestPatch:

    @patch(f"{__name__}.get_current_time", return_value=1000000.0)
    def test_audit_log_uses_timestamp(self, mock_time):
        """patch 让 get_current_time 总是返回固定值，测试可重复"""
        log = create_audit_log("login")
        assert log == {"action": "login", "timestamp": 1000000.0}
        mock_time.assert_called_once()


# ============================================================
# Best Practice 7: Fixture 作用域 — 控制 setup/teardown 频率
# ============================================================

call_counts = {"session": 0, "module": 0, "class_scope": 0, "function": 0}


@pytest.fixture(scope="session")
def session_resource():
    """整个测试会话只创建一次（如：数据库连接池）"""
    call_counts["session"] += 1
    return f"session_resource (created {call_counts['session']} time)"


@pytest.fixture(scope="module")
def module_resource():
    """每个测试文件创建一次"""
    call_counts["module"] += 1
    return f"module_resource (created {call_counts['module']} time)"


@pytest.fixture(scope="function")  # 默认
def function_resource():
    """每个测试函数创建一次（最安全，互不影响）"""
    call_counts["function"] += 1
    return call_counts["function"]


class TestFixtureScope:

    def test_session_resource_reused_1(self, session_resource):
        assert "created 1 time" in session_resource

    def test_session_resource_reused_2(self, session_resource):
        # 同一个 session，不会再创建
        assert "created 1 time" in session_resource

    def test_function_resource_is_fresh_1(self, function_resource):
        assert function_resource >= 1

    def test_function_resource_is_fresh_2(self, function_resource):
        # 每次都是新的
        assert function_resource >= 2


# ============================================================
# Best Practice 8: conftest.py — 共享 fixture
# ============================================================
# 在实际项目中，把公用 fixture 放在 conftest.py 文件里：
#
# project/
# ├── conftest.py          ← 全局 fixture
# ├── tests/
# │   ├── conftest.py      ← tests 目录级 fixture
# │   ├── unit/
# │   │   ├── conftest.py  ← unit 目录级 fixture
# │   │   └── test_xxx.py
# │   └── integration/
# │       ├── conftest.py
# │       └── test_xxx.py
#
# conftest.py 不需要 import，pytest 自动发现并加载。


# ============================================================
# Best Practice 9: Marker — 标记和过滤测试
# ============================================================

@pytest.mark.slow
class TestSlowOperations:
    """标记为 slow，可以通过 -m 过滤：pytest -m "not slow" """

    def test_large_computation(self):
        result = sum(range(100_000))
        assert result == 4999950000


@pytest.mark.skip(reason="功能未实现")
def test_future_feature():
    """跳过未实现的测试"""
    pass


@pytest.mark.skipif(
    os.name != "posix",
    reason="仅在 Linux/Mac 上运行"
)
def test_unix_only_feature():
    """条件性跳过"""
    pass


@pytest.mark.xfail(reason="已知 bug，等待修复")
def test_known_bug():
    """预期失败 — 失败不算 FAIL，通过反而标记 XPASS"""
    assert 1 + 1 == 3  # 故意写错


# ============================================================
# Best Practice 10: 每个测试只验证一件事 (Single Assertion Concept)
# ============================================================

def parse_csv_line(line: str) -> Dict[str, str]:
    parts = line.strip().split(",")
    if len(parts) != 3:
        raise ValueError(f"Expected 3 fields, got {len(parts)}")
    return {"name": parts[0], "age": parts[1], "city": parts[2]}


class TestParseCSVBestPractice:
    """Good: 每个测试聚焦一个行为"""

    def test_parses_valid_line(self):
        result = parse_csv_line("Alice,30,NYC")
        assert result == {"name": "Alice", "age": "30", "city": "NYC"}

    def test_strips_whitespace(self):
        result = parse_csv_line("  Alice,30,NYC  ")
        assert result["name"] == "Alice"

    def test_rejects_too_few_fields(self):
        with pytest.raises(ValueError, match="Expected 3 fields"):
            parse_csv_line("Alice,30")

    def test_rejects_too_many_fields(self):
        with pytest.raises(ValueError, match="Expected 3 fields"):
            parse_csv_line("Alice,30,NYC,extra")


# ============================================================
# Best Practice 11: 使用 tmp_path / tmp_path_factory (内置 fixture)
# ============================================================

class TestBuiltinFixtures:
    """pytest 提供的内置 fixture，不需要自己写"""

    def test_tmp_path(self, tmp_path):
        """tmp_path 自动提供临时目录，测试完自动清理"""
        file = tmp_path / "test.txt"
        file.write_text("hello pytest")
        assert file.read_text() == "hello pytest"
        assert file.exists()

    def test_tmp_path_is_unique(self, tmp_path):
        """每个测试函数得到不同的临时目录"""
        file = tmp_path / "data.json"
        file.write_text('{"key": "value"}')
        data = json.loads(file.read_text())
        assert data["key"] == "value"

    def test_capsys_captures_output(self, capsys):
        """capsys 捕获 stdout/stderr"""
        print("hello from test")
        captured = capsys.readouterr()
        assert "hello from test" in captured.out

    def test_monkeypatch_env_var(self, monkeypatch):
        """monkeypatch 临时修改环境变量，测试完自动恢复"""
        monkeypatch.setenv("MY_APP_ENV", "testing")
        assert os.environ["MY_APP_ENV"] == "testing"

    def test_monkeypatch_attribute(self, monkeypatch):
        """monkeypatch 临时修改对象属性"""
        monkeypatch.setattr(os.path, "exists", lambda p: True)
        assert os.path.exists("/nonexistent/path") is True


# ============================================================
# Best Practice 12: 测试组织结构
# ============================================================
# 推荐目录结构:
#
# project/
# ├── src/
# │   ├── models/
# │   ├── services/
# │   └── utils/
# ├── tests/
# │   ├── conftest.py          # 共享 fixture
# │   ├── unit/                # 单元测试（快，无外部依赖）
# │   │   ├── test_models.py
# │   │   ├── test_services.py
# │   │   └── test_utils.py
# │   ├── integration/         # 集成测试（慢，有外部依赖）
# │   │   ├── test_api.py
# │   │   └── test_database.py
# │   └── e2e/                 # 端到端测试
# │       └── test_workflow.py
# └── pytest.ini / pyproject.toml


# ============================================================
# Best Practice 13: pytest.ini / pyproject.toml 配置
# ============================================================
# pyproject.toml 推荐配置:
#
# [tool.pytest.ini_options]
# testpaths = ["tests"]
# python_files = ["test_*.py"]
# python_classes = ["Test*"]
# python_functions = ["test_*"]
# addopts = "-v --tb=short --strict-markers"
# markers = [
#     "slow: marks tests as slow (deselect with '-m \"not slow\"')",
#     "integration: marks integration tests",
# ]


# ============================================================
# Best Practice 14: 使用 approx 做浮点数比较
# ============================================================

class TestFloatingPoint:

    def test_float_comparison_wrong_way(self):
        """Bad: 直接比较浮点数可能失败"""
        # 0.1 + 0.2 != 0.3 (浮点精度问题)
        # assert 0.1 + 0.2 == 0.3  ← 这会失败！
        pass

    def test_float_comparison_right_way(self):
        """Good: 使用 pytest.approx"""
        assert 0.1 + 0.2 == pytest.approx(0.3)
        assert 0.1 + 0.2 == pytest.approx(0.3, abs=1e-10)

    def test_approx_with_collections(self):
        """approx 也支持列表和字典"""
        assert [0.1 + 0.2, 0.2 + 0.4] == pytest.approx([0.3, 0.6])
        assert {"a": 0.1 + 0.2} == pytest.approx({"a": 0.3})


# ============================================================
# Best Practice 15: Fixture 参数化 — 让 fixture 也能参数化
# ============================================================

@pytest.fixture(params=[
    {"name": "Alice", "age": 25},
    {"name": "Bob", "age": 17},
    {"name": "Charlie", "age": 18},
], ids=["adult_25", "minor_17", "edge_18"])
def user_data(request):
    """参数化 fixture：每组参数会生成一个独立的测试"""
    return User(**request.param, email=f"{request.param['name'].lower()}@test.com")


class TestParametrizedFixture:

    def test_user_has_valid_email(self, user_data):
        """这个测试会运行 3 次，每次用不同的 user_data"""
        assert "@test.com" in user_data.email

    def test_user_has_name(self, user_data):
        assert len(user_data.name) > 0


# ============================================================
# Best Practice 16: 自定义 assert 消息
# ============================================================

class TestCustomAssertMessages:

    def test_with_clear_message(self):
        users = [User("Alice", 25, "a@t.com"), User("Bob", 30, "b@t.com")]
        for user in users:
            assert user.is_adult(), (
                f"Expected {user.name} (age={user.age}) to be an adult"
            )

    def test_dict_comparison_shows_diff(self):
        """pytest 的 assert 自动显示 dict diff，非常直观"""
        expected = {"name": "Alice", "age": 25, "city": "NYC"}
        actual = {"name": "Alice", "age": 25, "city": "NYC"}
        assert actual == expected  # 失败时会高亮显示差异


# ============================================================
# 速查表
# ============================================================
#
# 常用命令:
#   pytest                              # 运行所有测试
#   pytest test_file.py                 # 运行指定文件
#   pytest test_file.py::TestClass      # 运行指定类
#   pytest test_file.py::TestClass::test_method  # 运行指定方法
#   pytest -k "keyword"                 # 按名称过滤
#   pytest -m "not slow"               # 按 marker 过滤
#   pytest -x                           # 第一个失败就停
#   pytest --lf                         # 只跑上次失败的
#   pytest --ff                         # 先跑上次失败的
#   pytest -v                           # 详细输出
#   pytest -s                           # 显示 print
#   pytest --tb=short                   # 简化回溯
#   pytest --co                         # 只列出测试，不运行
#   pytest -n auto                      # 并行运行(需 pytest-xdist)
#   pytest --cov=src                    # 覆盖率(需 pytest-cov)
