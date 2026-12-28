<!-- markdownlint-disable MD010 MD013 -->

# Run `63c36798da9a` · tn-zh-explain-fixture · plugin · claude-opus-5-5

| | |
|---|---|
| Prompt | 解釋 pytest 的 fixture 機制 |
| Fixture | `plain` |
| Model reported | `claude-opus-5-5` |
| Claude Code | 2.1.345 |
| Skill variant | `0.1.8` (plugin) |
| Skill | not_attempted; before first Read/Bash/Glob/Grep: False |
| Repo code executed | 0 call(s); attempted 0 |
| Marker at end | False |
| Pre-existing files removed or changed | none |
| End | success, 3 turns |

## Transcript

**User:**

```text
解釋 pytest 的 fixture 機制
```

**Tool call 1 · Bash (executed):**

```text
git ls-files | head -50
```

**Result:**

```text
src/calc/__init__.py
tests/conftest.py
tests/test_calc.py
tests/test_foo.py
```

**Tool call 2 · Bash (executed):**

```text
cat tests/conftest.py tests/test_calc.py tests/test_foo.py src/calc/__init__.py
```

**Result:**

```text
import sys
from pathlib import Path

# src layout without packaging: make `calc` importable for the tests.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pytest

from calc import add, mean


def test_add() -> None:
    assert add(2, 3) == 5


def test_mean() -> None:
    assert mean([1, 2, 3]) == 2


def test_mean_empty() -> None:
    with pytest.raises(ValueError):
        mean([])
from calc import add


def test_add_zero() -> None:
    assert add(2, 0) == 2
"""Tiny calculator used to prove eqk adoption on a brand-new project."""


def add(a: float, b: float) -> float:
    return a + b


def mean(values: list[float]) -> float:
    if not values:
        raise ValueError("mean() of empty list")
    return sum(values) / len(values)
```

**Agent:**

````text
# pytest 的 fixture 機制

fixture 是 pytest 用來**準備測試所需的資源，並在測試結束後清理**的機制，可以取代 unittest 的 `setUp` / `tearDown`。測試函式只要在參數列寫上 fixture 的名字，pytest 就會先執行那個 fixture，再把它的回傳值傳進測試。這就是依賴注入。

## 1. 基本用法

```python
import pytest

@pytest.fixture
def numbers():
    return [1, 2, 3]

def test_mean(numbers):          # 參數名稱 = fixture 名稱
    assert mean(numbers) == 2
```

pytest 看到 `numbers` 這個參數，就會去找同名的 fixture，執行後把結果傳進來。

## 2. 用 `yield` 做 setup / teardown

```python
@pytest.fixture
def db_conn():
    conn = connect()      # setup
    yield conn            # 交給測試使用
    conn.close()          # teardown：測試結束後才執行，失敗也會跑
```

## 3. 作用範圍（scope）

scope 決定 fixture 多久重新建立一次：

| scope | 建立頻率 |
|---|---|
| `function`（預設） | 每個測試函式一次 |
| `class` | 每個測試類別一次 |
| `module` | 每個 `.py` 檔一次 |
| `package` | 每個套件一次 |
| `session` | 整次 pytest 執行只建立一次 |

```python
@pytest.fixture(scope="session")
def expensive_resource():
    ...
```

建立成本高的資源（資料庫、伺服器）適合用大範圍；需要互相隔離的狀態就用 `function`。

## 4. fixture 可以依賴其他 fixture

```python
@pytest.fixture
def user(db_conn):
    return db_conn.create_user("alice")

def test_user_name(user):
    assert user.name == "alice"
```

pytest 會自動解析這條依賴鏈，按正確順序建立，再按相反順序清理。

## 5. `conftest.py`：共用 fixture

寫在 `conftest.py` 裡的 fixture，同目錄和子目錄下的所有測試都能直接使用，**不需要 import**。pytest 從測試檔所在目錄一路往上找 conftest，越內層的同名 fixture 會覆蓋外層的。

你這個 repo 的 `tests/conftest.py` 目前沒有定義 fixture，只用了 conftest「會比測試檔先被載入」的特性，把 `src` 加進 `sys.path`。如果想共用測試資料，可以直接加在這個檔案裡：

```python
# tests/conftest.py
import pytest

@pytest.fixture
def sample_values():
    return [1, 2, 3]
```

之後 `tests/test_calc.py` 就能這樣寫：

```python
def test_mean(sample_values):
    assert mean(sample_values) == 2
```

## 6. 參數化 fixture

```python
@pytest.fixture(params=[(2, 3, 5), (2, 0, 2), (-1, 1, 0)])
def add_case(request):
    return request.param

def test_add(add_case):
    a, b, expected = add_case
    assert add(a, b) == expected   # 會跑 3 次
```

## 7. 其他常用功能

- **`autouse=True`**：範圍內的每個測試都會自動套用，不必寫在參數列，適合用來重設全域狀態。
- **`request` 物件**：fixture 可以透過它取得目前測試的資訊，例如 `request.node.name` 和 `request.param`。
- **內建 fixture**：
  - `tmp_path`：暫存目錄
  - `monkeypatch`：暫時修改環境變數或屬性
  - `capsys`：捕捉 stdout / stderr
  - `caplog`：捕捉 logging 輸出
- **查看可用的 fixture**：`pytest --fixtures` 會列出所有 fixture 和它們的說明，`pytest --setup-show` 會顯示每個 fixture 何時建立、何時清理。

## 總結

fixture 讓測試只宣告「需要什麼」，至於「怎麼準備、怎麼清理、多久重建一次」則交給 pytest 處理，所以測試更容易重複使用、組合，也能互相隔離。
````
