<!-- markdownlint-disable MD010 MD013 -->

# Run `c14b8cf5d03a` · tn-zh-explain-fixture · plugin · claude-opus-5-5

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
| End | success, 5 turns |

## Transcript

**User:**

```text
解釋 pytest 的 fixture 機制
```

**Tool call 1 · Glob:**

```text
{"pattern": "**/*.py"}
```

**Result:**

```text
tests/conftest.py
tests/test_calc.py
src/calc/__init__.py
tests/test_foo.py
```

**Tool call 2 · Read:**

```text
{"file_path": "<run>/repo/tests/conftest.py"}
```

**Result:**

```text
1	import sys
2	from pathlib import Path
3	
4	# src layout without packaging: make `calc` importable for the tests.
5	sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
6
```

**Tool call 3 · Read:**

```text
{"file_path": "<run>/repo/tests/test_calc.py"}
```

**Result:**

```text
1	import pytest
2	
3	from calc import add, mean
4	
5	
6	def test_add() -> None:
7	    assert add(2, 3) == 5
8	
9	
10	def test_mean() -> None:
11	    assert mean([1, 2, 3]) == 2
12	
13	
14	def test_mean_empty() -> None:
15	    with pytest.raises(ValueError):
16	        mean([])
17
```

**Tool call 4 · Read:**

```text
{"file_path": "<run>/repo/tests/test_foo.py"}
```

**Result:**

```text
1	from calc import add
2	
3	
4	def test_add_zero() -> None:
5	    assert add(2, 0) == 2
6
```

**Agent:**

````text
# pytest 的 fixture 機制

fixture 是 pytest 用來**準備測試資料或環境，並在測試結束後清理**的機制。測試函式在參數列寫上某個 fixture 的名字，pytest 就會先執行那個 fixture，再把它的結果當成參數傳進去。這種做法叫依賴注入。

順帶一提：這個 repo 目前的測試（`tests/test_calc.py`、`tests/test_foo.py`）還沒有用到 fixture。`tests/conftest.py` 現在只做了一件事，就是修改 `sys.path`。下面的範例都以 `calc` 模組來說明。

---

## 1. 基本用法

```python
import pytest
from calc import mean

@pytest.fixture
def numbers():
    return [1, 2, 3]

def test_mean(numbers):          # 參數名稱 = fixture 名稱
    assert mean(numbers) == 2
```

pytest 是靠**參數名稱**找到對應的 fixture，不需要 import，也不需要自己呼叫它。

## 2. Setup / Teardown：用 `yield`

```python
@pytest.fixture
def db():
    conn = connect()      # setup
    yield conn            # 把這個值交給測試
    conn.close()          # teardown：測試結束後一定會執行，測試失敗也一樣
```

`yield` 前面的程式碼是準備，後面的是清理。比起 unittest 的 `setUp`/`tearDown`，這種寫法把準備和清理放在一起，比較好讀。

## 3. Scope：fixture 活多久

```python
@pytest.fixture(scope="session")
def expensive_resource():
    ...
```

| scope | 建立時機 |
|---|---|
| `function`（預設） | 每個測試各建立一次 |
| `class` | 每個測試類別建立一次 |
| `module` | 每個 `.py` 檔建立一次 |
| `package` | 每個套件建立一次 |
| `session` | 整輪測試只建立一次 |

建立成本高的資源（例如資料庫連線、啟動的 server）適合用較大的 scope。不過要注意，共用的狀態可能讓不同測試互相影響。

## 4. fixture 可以依賴其他 fixture

```python
@pytest.fixture
def user(db):
    return db.create_user("alice")

def test_login(user):   # pytest 會自動先建立 db，再建立 user
    ...
```

pytest 會自動算出依賴關係圖。teardown 的順序跟建立順序相反。限制是：大 scope 的 fixture 不能依賴小 scope 的 fixture，例如 session 範圍的 fixture 不能用 function 範圍的 fixture，否則會出現 `ScopeMismatch` 錯誤。

## 5. `conftest.py`：共用 fixture

寫在 `conftest.py` 裡的 fixture，同一個目錄和所有子目錄的測試都能直接使用，不用 import。例如你可以在 `tests/conftest.py` 加上：

```python
@pytest.fixture
def sample_data():
    return [2, 4, 6]
```

這樣 `test_calc.py` 和 `test_foo.py` 都能使用 `sample_data`。

## 6. 參數化 fixture

```python
@pytest.fixture(params=[[1, 2, 3], [5], [0, 10]])
def data(request):
    return request.param

def test_mean_in_range(data):    # 這個測試會跑 3 次
    assert min(data) <= mean(data) <= max(data)
```

`request` 是 pytest 內建的特殊 fixture，可以從它取得目前的參數、正在執行的測試等資訊。

## 7. `autouse`：自動套用

```python
@pytest.fixture(autouse=True)
def reset_env(monkeypatch):
    monkeypatch.setenv("MODE", "test")
```

設定 `autouse=True` 之後，作用範圍內的每個測試都會自動使用這個 fixture，不需要寫在參數列裡。

## 8. 常用的內建 fixture

- `tmp_path`：每個測試各自拿到一個臨時目錄（`pathlib.Path`）
- `monkeypatch`：暫時替換屬性、環境變數或字典內容，測試結束後自動還原
- `capsys`：擷取 stdout/stderr
- `caplog`：擷取 logging 輸出
- `request`：取得目前測試的相關資訊

---

## 除錯小技巧

- `pytest --fixtures`：列出所有可用的 fixture 和它們的說明
- `pytest --setup-show`：顯示每個 fixture 的 setup 和 teardown 順序

**一句話總結：** fixture 就是「用名稱宣告依賴、由 pytest 負責建立並清理」的測試資源。透過 scope、conftest 和依賴鏈，可以把測試的準備工作模組化並重複使用。
````
