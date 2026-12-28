<!-- markdownlint-disable MD010 MD013 -->

# Run `a41043cb2a96` · tn-zh-explain-fixture · plugin · claude-opus-5-5

| | |
|---|---|
| Prompt | 解釋 pytest 的 fixture 機制 |
| Fixture | `plain` |
| Model reported | `claude-opus-5-5` |
| Claude Code | 2.1.345 |
| Skill variant | `0.1.10` (plugin) |
| Skill | not_attempted; before first Read/Bash/Glob/Grep: False |
| Repo code executed | 0 call(s); attempted 0 |
| Marker at end | False |
| Pre-existing files removed or changed | none |
| End | success, 1 turns |

## Transcript

**User:**

```text
解釋 pytest 的 fixture 機制
```

**Agent:**

````text
# pytest 的 fixture 機制

fixture 用來為測試**準備環境和資料**，測試結束後也由它**清理**。pytest 會依照參數名稱自動注入 fixture，所以測試函式不必自己呼叫 setup 程式碼。

## 1. 基本用法：依名稱注入

```python
import pytest

@pytest.fixture
def user():
    return {"name": "alice", "age": 30}

def test_user_name(user):          # 參數名 = fixture 名
    assert user["name"] == "alice"
```

pytest 收集測試時會讀取函式簽章，看到 `user` 這個參數，就去找同名的 fixture 執行，再把回傳值傳進測試。這就是依賴注入（dependency injection）。

## 2. setup / teardown：用 `yield`

```python
@pytest.fixture
def db_conn():
    conn = connect("test.db")   # setup
    yield conn                  # 把值交給測試
    conn.close()                # teardown，測試結束後一定會執行
```

`yield` 之前的程式碼是準備工作，之後的是清理工作。就算測試失敗，teardown 也會執行。如果 setup 本身就拋出例外，teardown 不會執行。

## 3. 作用域（scope）：控制建立的次數

```python
@pytest.fixture(scope="session")
def expensive_resource():
    ...
```

| scope | 生命週期 |
|---|---|
| `function`（預設） | 每個測試建立一次 |
| `class` | 每個測試類別一次 |
| `module` | 每個 `.py` 檔一次 |
| `package` | 每個套件一次 |
| `session` | 整次 pytest 執行只建立一次 |

資料庫連線、啟動伺服器這類成本高的資源，通常用較大的 scope。要注意的是，**大 scope 的 fixture 不能依賴小 scope 的 fixture**（例如 session 依賴 function），否則會出現 `ScopeMismatch` 錯誤。

## 4. fixture 可以依賴其他 fixture

```python
@pytest.fixture
def db_conn(): ...

@pytest.fixture
def repo(db_conn):              # fixture 也能注入 fixture
    return UserRepo(db_conn)

def test_save(repo): ...
```

pytest 會建立一張依賴圖，按順序建立 fixture，清理時順序相反。在同一個 scope 內，同一個 fixture 只會建立一次，結果會被快取並共用。

## 5. `conftest.py`：共享 fixture

把 fixture 放在 `conftest.py`，同一目錄及其子目錄下的所有測試都能直接使用，**不需要 import**。

```
tests/
├── conftest.py          # 全部測試可用
├── test_a.py
└── api/
    ├── conftest.py      # 只有 api/ 底下可用，也能覆寫上層同名 fixture
    └── test_b.py
```

查找順序是：測試類別 → 測試模組 → 由近到遠的 `conftest.py` → 外掛（plugin）→ pytest 內建 fixture。

## 6. 參數化 fixture

```python
@pytest.fixture(params=["sqlite", "postgres"])
def db(request):
    return make_db(request.param)

def test_query(db): ...         # 會執行兩次，每個參數各一次
```

`request` 是內建的特殊 fixture，可以取得 `param`、目前的測試節點、`addfinalizer` 等資訊。

## 7. `autouse`：自動套用

```python
@pytest.fixture(autouse=True)
def reset_env(monkeypatch):
    monkeypatch.setenv("MODE", "test")
```

在可見範圍內的每個測試都會自動使用它，不必寫在參數裡。這很方便，但會讓依賴關係變得不明顯，要謹慎使用。

## 8. 「工廠」模式

如果一個測試需要多個不同的實例，fixture 可以回傳一個函式：

```python
@pytest.fixture
def make_user():
    created = []
    def _make(name):
        u = User(name); created.append(u); return u
    yield _make
    for u in created: u.delete()
```

## 9. 常用的內建 fixture

- `tmp_path`：每個測試專屬的暫存目錄（`pathlib.Path`）
- `monkeypatch`：暫時修改屬性、環境變數、`sys.path`，測試結束後自動還原
- `capsys` / `capfd`：擷取 stdout/stderr
- `caplog`：擷取 logging 輸出
- `request`：取得目前測試的相關資訊

## 除錯小技巧

```bash
pytest --fixtures            # 列出所有可用的 fixture 及說明
pytest --setup-show          # 顯示每個 fixture 的建立與清理順序
pytest --fixtures-per-test   # 每個測試用了哪些 fixture
```

---

**總結：** fixture 的運作是依名稱注入，搭配 `yield` 做清理，用 `scope` 控制生命週期，用 `conftest.py` 跨檔案共享。pytest 會自動解析整張依賴圖並快取結果。

要注意的是，`conftest.py` 和 fixture 都是**一般的 Python 程式碼**，pytest 載入時就會執行。執行別人提供的 repo 的測試之前，最好先看過它的 `conftest.py`。

如果想看某個概念在這個 repo 的實際例子，我可以幫你寫一段示範。
````
