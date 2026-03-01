"""
yield 生成器函数 vs 普通 return 函数 — 核心区别对比测试

╔══════════════╦══════════════════════════╦══════════════════════════╗
║              ║  普通函数 (return)        ║  生成器函数 (yield)       ║
╠══════════════╬══════════════════════════╬══════════════════════════╣
║ 调用结果      ║ 直接返回计算结果          ║ 返回一个 generator 对象   ║
║ 执行方式      ║ 一次性从头到尾执行完      ║ 每次 next() 执行到 yield  ║
║ 状态保持      ║ 执行完局部变量全部销毁    ║ 暂停时保留所有局部变量    ║
║ 内存占用      ║ 结果全部在内存中          ║ 按需生成，一次只有一个值  ║
║ 可重复使用    ║ 返回值可反复使用          ║ 生成器耗尽后不可复用      ║
║ 返回值数量    ║ 只能 return 一次          ║ 可以 yield 多次          ║
║ 适用场景      ║ 数据量小、需要全部结果    ║ 大数据、流式、惰性计算    ║
╚══════════════╩══════════════════════════╩══════════════════════════╝
"""

import pytest
import sys
import time
import tracemalloc
from typing import List


# ============================================================
# 对比 1: 调用结果 — return 返回值，yield 返回 generator 对象
# ============================================================

def return_numbers(n: int) -> list:
    """普通函数：直接返回一个完整的 list"""
    result = []
    for i in range(n):
        result.append(i)
    return result


def yield_numbers(n: int):
    """生成器函数：返回一个 generator 对象，不是 list"""
    for i in range(n):
        yield i


class TestCallResult:
    """对比：调用后得到什么？"""

    def test_return_gives_actual_data(self):
        result = return_numbers(5)
        assert isinstance(result, list)
        assert result == [0, 1, 2, 3, 4]

    def test_yield_gives_generator_object(self):
        result = yield_numbers(5)
        # 不是 list！是一个 generator 对象
        assert not isinstance(result, list)
        assert hasattr(result, "__next__")
        assert hasattr(result, "__iter__")
        # 需要消费才能得到数据
        assert list(result) == [0, 1, 2, 3, 4]


# ============================================================
# 对比 2: 执行时机 — return 立即执行，yield 延迟执行
# ============================================================

execution_log: List[str] = []


def return_with_log(n: int) -> list:
    execution_log.append("return_func: START")
    result = []
    for i in range(n):
        execution_log.append(f"return_func: computing {i}")
        result.append(i)
    execution_log.append("return_func: END")
    return result


def yield_with_log(n: int):
    execution_log.append("yield_func: START")
    for i in range(n):
        execution_log.append(f"yield_func: computing {i}")
        yield i
    execution_log.append("yield_func: END")


class TestExecutionTiming:
    """对比：代码什么时候执行？"""

    def setup_method(self):
        execution_log.clear()

    def test_return_executes_immediately(self):
        """普通函数：调用时立即执行全部代码"""
        result = return_with_log(3)
        assert execution_log == [
            "return_func: START",
            "return_func: computing 0",
            "return_func: computing 1",
            "return_func: computing 2",
            "return_func: END",
        ]
        assert result == [0, 1, 2]

    def test_yield_executes_lazily(self):
        """生成器函数：调用时不执行任何代码，直到 next()"""
        gen = yield_with_log(3)
        assert execution_log == [], "创建生成器时，函数体一行都没执行！"

        # 第一次 next() 执行到第一个 yield
        val = next(gen)
        assert val == 0
        assert execution_log == [
            "yield_func: START",
            "yield_func: computing 0",
        ]

        # 第二次 next() 从上次 yield 恢复，执行到下一个 yield
        val = next(gen)
        assert val == 1
        assert execution_log == [
            "yield_func: START",
            "yield_func: computing 0",
            "yield_func: computing 1",
        ]


# ============================================================
# 对比 3: 状态保持 — return 丢失状态，yield 保留状态
# ============================================================

class TestStatePreservation:
    """对比：函数执行后局部变量还在吗？"""

    def test_return_loses_state(self):
        """普通函数执行完毕后，局部变量全部被销毁"""

        def counter_return():
            count = 0
            count += 1
            count += 1
            count += 1
            return count

        # 每次调用都是重新开始
        assert counter_return() == 3
        assert counter_return() == 3  # 无法"继续"

    def test_yield_preserves_state(self):
        """生成器暂停时，所有局部变量都保留在栈帧中"""

        def counter_yield():
            count = 0
            while True:
                count += 1
                yield count  # 暂停，但 count 不会丢失

        gen = counter_yield()
        assert next(gen) == 1
        assert next(gen) == 2  # count 还记得是 1，继续加
        assert next(gen) == 3  # count 还记得是 2，继续加

    def test_yield_preserves_complex_state(self):
        """生成器能保留任意复杂的局部状态"""

        def stateful_processor():
            history = []
            total = 0
            while True:
                value = yield {"total": total, "history": history.copy(), "count": len(history)}
                if value is not None:
                    history.append(value)
                    total += value

        proc = stateful_processor()
        next(proc)  # 启动

        result = proc.send(10)
        assert result == {"total": 10, "history": [10], "count": 1}

        result = proc.send(20)
        assert result == {"total": 30, "history": [10, 20], "count": 2}

        result = proc.send(5)
        assert result == {"total": 35, "history": [10, 20, 5], "count": 3}


# ============================================================
# 对比 4: 内存占用 — return 全量，yield 按需
# ============================================================

class TestMemoryUsage:
    """对比：内存消耗差多少？"""

    def test_return_uses_more_memory(self):
        """普通函数一次性把所有结果放入内存"""
        data = return_numbers(100_000)
        size = sys.getsizeof(data)
        assert size > 800_000  # list 至少占几百 KB

    def test_yield_uses_minimal_memory(self):
        """生成器对象本身非常小，不管要生成多少元素"""
        gen = yield_numbers(100_000)
        size = sys.getsizeof(gen)
        assert size < 500  # generator 对象通常 < 200 字节

        gen_million = yield_numbers(1_000_000)
        size_million = sys.getsizeof(gen_million)
        # 即使要生成 100 万个元素，generator 对象大小也一样！
        assert size_million == size

    def test_memory_comparison_with_tracemalloc(self):
        """用 tracemalloc 精确测量实际内存分配"""
        # 测量 return 方式
        tracemalloc.start()
        data = [x * 2 for x in range(50_000)]
        _, return_peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        _ = sum(data)  # 消费数据

        # 测量 yield 方式
        tracemalloc.start()

        def double_gen(n):
            for x in range(n):
                yield x * 2

        total = sum(double_gen(50_000))  # 流式消费
        _, yield_peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        # yield 方式的峰值内存应该远小于 return 方式
        assert yield_peak < return_peak


# ============================================================
# 对比 5: 可重复使用性 — return 值可复用，generator 用完即废
# ============================================================

class TestReusability:
    """对比：结果能不能用两次？"""

    def test_return_result_is_reusable(self):
        """普通函数的返回值（如 list）可以多次遍历"""
        data = return_numbers(5)

        first_pass = [x for x in data]
        second_pass = [x for x in data]  # 可以再遍历一次
        assert first_pass == second_pass == [0, 1, 2, 3, 4]

    def test_generator_is_single_use(self):
        """生成器只能遍历一次，用完就空了"""
        gen = yield_numbers(5)

        first_pass = list(gen)
        second_pass = list(gen)  # 第二次是空的！
        assert first_pass == [0, 1, 2, 3, 4]
        assert second_pass == [], "生成器已耗尽，第二次遍历得到空列表"

    def test_recreate_generator_for_reuse(self):
        """如果需要复用，只能重新创建生成器"""
        first = list(yield_numbers(5))
        second = list(yield_numbers(5))  # 重新调用函数创建新生成器
        assert first == second


# ============================================================
# 对比 6: return 只能返回一次，yield 可以多次产出
# ============================================================

class TestMultipleValues:
    """对比：能返回多少次值？"""

    def test_return_only_once(self):
        """return 后函数立即终止，只能返回一个值"""

        def multi_return():
            return 1
            return 2  # 永远执行不到  # noqa: F841
            return 3  # noqa: F841

        assert multi_return() == 1

    def test_yield_multiple_times(self):
        """yield 可以多次产出值，每次暂停等待下一次调用"""

        def multi_yield():
            yield 1
            yield 2
            yield 3

        gen = multi_yield()
        assert next(gen) == 1
        assert next(gen) == 2
        assert next(gen) == 3

    def test_yield_in_loop(self):
        """yield 配合循环，可以产出任意数量的值"""

        def powers_of_two(max_exp):
            for exp in range(max_exp):
                yield 2 ** exp

        result = list(powers_of_two(10))
        assert result == [1, 2, 4, 8, 16, 32, 64, 128, 256, 512]


# ============================================================
# 对比 7: 处理大文件 — 经典实际场景
# ============================================================

class TestRealWorldScenario:
    """实际场景：处理大量数据"""

    def _create_fake_lines(self, n: int) -> List[str]:
        return [f"line {i}: data={i * 100}" for i in range(n)]

    def test_return_approach_loads_all(self):
        """普通函数：读完所有行再处理 — 内存中存两份数据"""
        lines = self._create_fake_lines(1000)

        def process_all_at_once(lines):
            results = []
            for line in lines:
                parts = line.split("=")
                value = int(parts[1])
                if value > 50000:
                    results.append(value)
            return results  # 所有结果一次性返回

        result = process_all_at_once(lines)
        assert len(result) == 499
        assert result[0] == 50100

    def test_yield_approach_streams(self):
        """生成器：逐行处理，内存中只有一行 — 适合处理 GB 级文件"""
        lines = self._create_fake_lines(1000)

        def process_streaming(lines):
            for line in lines:
                parts = line.split("=")
                value = int(parts[1])
                if value > 50000:
                    yield value  # 逐个产出，不积累

        result = list(process_streaming(lines))
        assert len(result) == 499
        assert result[0] == 50100

    def test_pipeline_composition(self):
        """
        生成器的杀手级优势：管道组合
        每个步骤都是一个生成器，数据流式通过整个管道
        普通函数要实现同样功能，每步都得创建中间 list
        """
        raw_data = self._create_fake_lines(100)

        # 普通函数管道：3 个中间 list
        def parse_all(lines):
            return [line.split("=") for line in lines]

        def extract_values_all(parsed):
            return [int(p[1]) for p in parsed]

        def filter_large_all(values):
            return [v for v in values if v > 5000]

        return_result = filter_large_all(extract_values_all(parse_all(raw_data)))

        # 生成器管道：内存中只有一个元素在流动
        def parse_stream(lines):
            for line in lines:
                yield line.split("=")

        def extract_values_stream(parsed):
            for p in parsed:
                yield int(p[1])

        def filter_large_stream(values):
            for v in values:
                if v > 5000:
                    yield v

        yield_result = list(filter_large_stream(extract_values_stream(parse_stream(raw_data))))

        # 两种方式结果完全一致
        assert return_result == yield_result


# ============================================================
# 对比 8: 异常处理行为不同
# ============================================================

class TestExceptionBehavior:
    """对比：异常发生时的行为"""

    def test_return_exception_loses_progress(self):
        """普通函数中异常发生时，所有已计算的结果全部丢失"""

        def process_return(items):
            results = []
            for item in items:
                if item < 0:
                    raise ValueError(f"Negative: {item}")
                results.append(item * 2)
            return results

        with pytest.raises(ValueError):
            process_return([1, 2, -1, 4])
        # 结果 [2, 4] 已经计算了但无法获取

    def test_yield_exception_preserves_progress(self):
        """生成器中异常发生前，已 yield 的值都已被消费方获取"""

        def process_yield(items):
            for item in items:
                if item < 0:
                    raise ValueError(f"Negative: {item}")
                yield item * 2

        gen = process_yield([1, 2, -1, 4])
        collected = []
        with pytest.raises(ValueError):
            for val in gen:
                collected.append(val)

        # 异常之前的值已经安全获取！
        assert collected == [2, 4]


# ============================================================
# 对比 9: 函数签名和类型
# ============================================================

import inspect


class TestFunctionIntrospection:
    """对比：函数本身的属性"""

    def test_return_function_is_regular(self):
        assert not inspect.isgeneratorfunction(return_numbers)
        assert inspect.isfunction(return_numbers)

    def test_yield_function_is_generator_function(self):
        assert inspect.isgeneratorfunction(yield_numbers)
        # 调用后得到的是 generator 对象
        gen = yield_numbers(3)
        assert inspect.isgenerator(gen)

    def test_type_difference(self):
        regular_result = return_numbers(3)
        generator_result = yield_numbers(3)

        assert type(regular_result).__name__ == "list"
        assert type(generator_result).__name__ == "generator"


# ============================================================
# 对比 10: 何时用 return，何时用 yield — 决策指南
# ============================================================

class TestWhenToUseWhat:
    """
    使用决策指南（通过测试演示）：

    用 return 的场景：
    - 数据量小，需要随机访问（如 result[5]）
    - 需要多次遍历同一数据
    - 需要知道数据长度 len()
    - 需要排序、切片等操作

    用 yield 的场景：
    - 数据量大或无限
    - 只需要顺序遍历一次
    - 管道式处理
    - 需要 setup/teardown 语义
    """

    def test_need_random_access_use_return(self):
        """需要用下标访问 → 用 return / list"""
        data = return_numbers(100)
        assert data[50] == 50  # 可以直接索引
        assert data[-1] == 99  # 支持负索引
        assert data[10:15] == [10, 11, 12, 13, 14]  # 支持切片

    def test_generator_no_random_access(self):
        """生成器不支持下标访问"""
        gen = yield_numbers(100)
        with pytest.raises(TypeError):
            _ = gen[50]  # TypeError: 'generator' object is not subscriptable

    def test_need_length_use_return(self):
        """需要知道长度 → 用 return / list"""
        data = return_numbers(100)
        assert len(data) == 100

    def test_generator_no_length(self):
        """生成器不支持 len()"""
        gen = yield_numbers(100)
        with pytest.raises(TypeError):
            len(gen)  # TypeError: object of type 'generator' has no len()

    def test_need_multiple_passes_use_return(self):
        """需要多次遍历 → 用 return / list"""
        data = return_numbers(5)
        total = sum(data)
        maximum = max(data)
        minimum = min(data)
        assert (total, maximum, minimum) == (10, 4, 0)

    def test_large_data_use_yield(self):
        """
        大数据量 → 用 yield
        这里生成 100 万个数，generator 不会占用大量内存
        """

        def large_range_gen(n):
            for i in range(n):
                yield i * 2

        # 用 generator 处理 100 万个元素，内存几乎不变
        total = sum(large_range_gen(1_000_000))
        assert total == 999_999_000_000


# ============================================================
# 运行提示
# ============================================================
# 在 fastapi/test 目录下运行:
#   pytest test_yield_vs_return.py -v
