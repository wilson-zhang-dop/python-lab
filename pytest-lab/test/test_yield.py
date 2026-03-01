"""
Python yield 关键字详细测试

yield 的核心作用:
1. 生成器函数 (Generator Function) — 惰性求值，节省内存
2. 协程 (Coroutine) — 通过 send() 向生成器发送值
3. yield from — 委托给子生成器
4. 上下文管理器 — 配合 contextlib 实现资源管理
5. pytest fixture — 实现 setup/teardown 模式
6. FastAPI Depends — 依赖注入中的资源生命周期管理
"""

import pytest
from contextlib import contextmanager
from typing import Generator, List


# ============================================================
# 1. 基础生成器：yield 把函数变成一个惰性迭代器
# ============================================================

def simple_counter(n: int) -> Generator[int, None, None]:
    """yield 让函数变成生成器，每次 next() 返回一个值后暂停。"""
    i = 0
    while i < n:
        yield i
        i += 1


class TestBasicGenerator:
    """测试基础生成器行为"""

    def test_generator_returns_generator_object(self):
        """调用生成器函数不会执行函数体，而是返回一个 generator 对象"""
        gen = simple_counter(3)
        assert hasattr(gen, "__next__")
        assert hasattr(gen, "__iter__")

    def test_next_yields_values_one_by_one(self):
        """每次调用 next() 从上次 yield 处恢复执行，返回下一个值"""
        gen = simple_counter(3)
        assert next(gen) == 0
        assert next(gen) == 1
        assert next(gen) == 2

    def test_stopiteration_when_exhausted(self):
        """生成器耗尽后抛出 StopIteration"""
        gen = simple_counter(1)
        next(gen)  # 0
        with pytest.raises(StopIteration):
            next(gen)

    def test_for_loop_consumes_generator(self):
        """for 循环自动处理 StopIteration"""
        result = list(simple_counter(5))
        assert result == [0, 1, 2, 3, 4]

    def test_generator_is_lazy(self):
        """
        生成器是惰性的 — 值只在需要时才计算。
        对比 list comprehension，生成器不会一次性把所有值放入内存。
        """
        call_log = []

        def tracked_counter(n):
            for i in range(n):
                call_log.append(i)
                yield i

        gen = tracked_counter(5)
        assert call_log == [], "生成器创建时不执行任何代码"

        next(gen)
        assert call_log == [0], "只计算了第一个值"

        next(gen)
        assert call_log == [0, 1], "只计算到第二个值"


# ============================================================
# 2. yield 表达式：send() 双向通信
# ============================================================

def accumulator() -> Generator[int, int, str]:
    """
    yield 不仅能产出值，还能通过 send() 接收值。
    - yield 右侧是产出的值
    - yield 表达式的返回值是 send() 传入的值
    - return 的值会成为 StopIteration.value
    """
    total = 0
    while True:
        value = yield total  # 产出 total，接收 send() 的值
        if value is None:
            return f"Final total: {total}"
        total += value


class TestSendToGenerator:
    """测试 send() 向生成器发送值"""

    def test_send_values(self):
        gen = accumulator()
        # 第一次必须用 next() 或 send(None) 启动生成器
        assert next(gen) == 0

        assert gen.send(10) == 10
        assert gen.send(20) == 30
        assert gen.send(5) == 35

    def test_send_none_triggers_return(self):
        gen = accumulator()
        next(gen)
        gen.send(10)

        with pytest.raises(StopIteration) as exc_info:
            gen.send(None)

        assert exc_info.value.value == "Final total: 10"

    def test_first_send_must_be_none(self):
        """第一次 send 非 None 值会抛 TypeError"""
        gen = accumulator()
        with pytest.raises(TypeError):
            gen.send(42)


# ============================================================
# 3. generator.throw() 和 generator.close()
# ============================================================

def resilient_generator():
    """演示在生成器内部处理异常"""
    try:
        while True:
            try:
                value = yield "ready"
                yield f"received: {value}"
            except ValueError as e:
                yield f"caught ValueError: {e}"
    except GeneratorExit:
        # close() 被调用时触发
        pass


class TestThrowAndClose:
    """测试 throw() 注入异常和 close() 关闭生成器"""

    def test_throw_injects_exception(self):
        gen = resilient_generator()
        assert next(gen) == "ready"

        result = gen.throw(ValueError, "bad input")
        assert result == "caught ValueError: bad input"

    def test_close_stops_generator(self):
        gen = resilient_generator()
        next(gen)
        gen.close()

        with pytest.raises(StopIteration):
            next(gen)


# ============================================================
# 4. yield from — 委托子生成器
# ============================================================

def inner_generator(prefix: str):
    for i in range(3):
        yield f"{prefix}-{i}"


def outer_generator():
    """yield from 将迭代委托给另一个生成器，并透传 send/throw"""
    yield from inner_generator("A")
    yield from inner_generator("B")


def flatten(nested_list):
    """yield from 的经典用例：递归展平嵌套列表"""
    for item in nested_list:
        if isinstance(item, list):
            yield from flatten(item)
        else:
            yield item


class TestYieldFrom:
    """测试 yield from 委托"""

    def test_yield_from_chains_generators(self):
        result = list(outer_generator())
        assert result == ["A-0", "A-1", "A-2", "B-0", "B-1", "B-2"]

    def test_yield_from_flatten(self):
        nested = [1, [2, 3], [4, [5, 6]], 7]
        assert list(flatten(nested)) == [1, 2, 3, 4, 5, 6, 7]

    def test_yield_from_captures_return_value(self):
        """yield from 可以捕获子生成器的 return 值"""

        def sub_gen():
            yield 1
            yield 2
            return "done"

        def main_gen():
            result = yield from sub_gen()
            yield f"sub returned: {result}"

        assert list(main_gen()) == [1, 2, "sub returned: done"]


# ============================================================
# 5. yield 作为上下文管理器 (contextlib.contextmanager)
# ============================================================

@contextmanager
def managed_resource(name: str, log: list):
    """
    yield 前面的代码 = __enter__
    yield 的值 = as 变量
    yield 后面的代码 = __exit__ (即使异常也会执行)
    """
    log.append(f"{name}: acquiring")
    try:
        yield f"resource:{name}"
        log.append(f"{name}: released normally")
    except Exception as e:
        log.append(f"{name}: released after error: {e}")
        raise


class TestContextManager:
    """测试 yield 实现上下文管理器"""

    def test_normal_flow(self):
        log = []
        with managed_resource("db", log) as resource:
            assert resource == "resource:db"
            log.append("using resource")

        assert log == [
            "db: acquiring",
            "using resource",
            "db: released normally",
        ]

    def test_exception_flow(self):
        log = []
        with pytest.raises(RuntimeError):
            with managed_resource("db", log) as resource:
                log.append("using resource")
                raise RuntimeError("oops")

        assert log == [
            "db: acquiring",
            "using resource",
            "db: released after error: oops",
        ]


# ============================================================
# 6. yield 在 pytest fixture 中的 setup/teardown 模式
# ============================================================

# 模拟一个数据库连接
class FakeDBConnection:
    def __init__(self):
        self.connected = False
        self.queries: List[str] = []

    def connect(self):
        self.connected = True

    def execute(self, query: str):
        if not self.connected:
            raise RuntimeError("Not connected")
        self.queries.append(query)
        return f"result of: {query}"

    def close(self):
        self.connected = False


@pytest.fixture
def db_connection():
    """
    yield 之前 = setup（建立连接）
    yield 的值 = 注入到测试函数的对象
    yield 之后 = teardown（关闭连接，即使测试失败也会执行）
    """
    conn = FakeDBConnection()
    conn.connect()
    yield conn  # <-- 测试函数在这里运行
    conn.close()  # <-- teardown: 保证资源释放


@pytest.fixture
def temp_data(db_connection):
    """fixture 可以依赖其他 fixture，形成依赖链"""
    db_connection.execute("CREATE TEMP TABLE test_data (id INT)")
    yield db_connection
    db_connection.execute("DROP TABLE test_data")


class TestPytestFixtureYield:
    """测试 pytest fixture 中 yield 的用法"""

    def test_db_connection_is_active(self, db_connection):
        assert db_connection.connected is True

    def test_can_execute_query(self, db_connection):
        result = db_connection.execute("SELECT 1")
        assert result == "result of: SELECT 1"

    def test_fixture_chain(self, temp_data):
        """temp_data fixture 依赖 db_connection fixture"""
        assert temp_data.connected is True
        assert "CREATE TEMP TABLE test_data (id INT)" in temp_data.queries

    def test_teardown_runs_after_test(self):
        """验证 fixture teardown 确实会执行"""
        conn = FakeDBConnection()
        conn.connect()
        assert conn.connected is True
        conn.close()
        assert conn.connected is False


# ============================================================
# 7. yield 在 FastAPI 依赖注入中的用法
# ============================================================

# 模拟 FastAPI 的依赖注入机制
def simulate_fastapi_depends(dependency_func):
    """
    模拟 FastAPI 处理 yield 依赖的方式：
    1. 调用生成器的 __next__() 获取依赖对象
    2. 把对象传给路由函数
    3. 路由完成后调用 __next__() 触发 teardown
    """
    gen = dependency_func()
    resource = next(gen)

    # 模拟请求处理
    result = {"resource": resource, "status": "processed"}

    # 触发 teardown
    try:
        next(gen)
    except StopIteration:
        pass

    return result


def get_db_session():
    """FastAPI 风格的依赖：yield 前 setup，yield 后 teardown"""
    session = FakeDBConnection()
    session.connect()
    try:
        yield session
    finally:
        session.close()


class TestFastAPIDependsPattern:
    """测试 FastAPI 依赖注入中 yield 的模式"""

    def test_dependency_lifecycle(self):
        gen = get_db_session()
        session = next(gen)

        assert session.connected is True
        session.execute("INSERT INTO users VALUES (1, 'alice')")

        # 模拟请求结束，触发 finally 中的 close()
        try:
            next(gen)
        except StopIteration:
            pass

        assert session.connected is False, "yield 后的 finally 块保证连接被关闭"

    def test_cleanup_on_exception(self):
        """即使请求处理中发生异常，yield 后的 finally 也会执行"""
        gen = get_db_session()
        session = next(gen)
        assert session.connected is True

        # 模拟异常
        try:
            raise ValueError("request failed")
        except ValueError:
            pass

        # 触发清理
        gen.close()
        assert session.connected is False


# ============================================================
# 8. 生成器的内存优势：对比 list
# ============================================================

class TestMemoryEfficiency:
    """展示生成器的内存优势"""

    def test_generator_vs_list_memory(self):
        """生成器不会一次性把所有数据加载到内存"""
        import sys

        # list: 所有元素都在内存中
        big_list = [i for i in range(10000)]
        list_size = sys.getsizeof(big_list)

        # generator: 只占很少内存
        big_gen = (i for i in range(10000))
        gen_size = sys.getsizeof(big_gen)

        assert gen_size < list_size
        # 生成器大小通常只有 ~200 字节，而列表可能几十 KB
        assert gen_size < 500
        assert list_size > 10000

    def test_pipeline_with_generators(self):
        """多个生成器组成管道，数据流式处理，不会在中间步骤积累内存"""

        def read_lines():
            for line in ["  Alice,30 ", "Bob,25", " Charlie,35  "]:
                yield line

        def strip_lines(lines):
            for line in lines:
                yield line.strip()

        def parse_records(lines):
            for line in lines:
                name, age = line.split(",")
                yield {"name": name, "age": int(age)}

        def filter_adults(records, min_age=30):
            for record in records:
                if record["age"] >= min_age:
                    yield record

        # 整个管道流式处理，内存中同时只有一条记录
        pipeline = filter_adults(parse_records(strip_lines(read_lines())))
        results = list(pipeline)

        assert results == [
            {"name": "Alice", "age": 30},
            {"name": "Charlie", "age": 35},
        ]


# ============================================================
# 9. 无限生成器
# ============================================================

def fibonacci() -> Generator[int, None, None]:
    """无限斐波那契数列 — 只有生成器能表示无限序列"""
    a, b = 0, 1
    while True:
        yield a
        a, b = b, a + b


class TestInfiniteGenerator:
    """测试无限生成器"""

    def test_take_first_n(self):
        from itertools import islice
        first_10 = list(islice(fibonacci(), 10))
        assert first_10 == [0, 1, 1, 2, 3, 5, 8, 13, 21, 34]

    def test_find_first_fib_over_1000(self):
        for fib in fibonacci():
            if fib > 1000:
                assert fib == 1597
                break


# ============================================================
# 10. yield 与异步生成器 (async generator)
# ============================================================

import asyncio


async def async_counter(n: int):
    """异步生成器：yield 也可以和 async/await 配合"""
    for i in range(n):
        await asyncio.sleep(0)  # 模拟异步操作
        yield i


@pytest.mark.asyncio
class TestAsyncGenerator:
    """测试异步生成器"""

    async def test_async_for(self):
        results = []
        async for value in async_counter(5):
            results.append(value)
        assert results == [0, 1, 2, 3, 4]

    async def test_async_generator_is_lazy(self):
        log = []

        async def tracked_async_counter(n):
            for i in range(n):
                log.append(i)
                await asyncio.sleep(0)
                yield i

        gen = tracked_async_counter(3)
        assert log == [], "异步生成器创建时也不执行代码"

        assert await gen.__anext__() == 0
        assert log == [0]


# ============================================================
# 运行提示
# ============================================================
# 在 fastapi/test 目录下运行:
#   pytest test_yield.py -v
#
# 异步测试需要安装:
#   pip install pytest-asyncio
