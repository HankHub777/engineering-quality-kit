<!-- markdownlint-disable MD010 MD013 -->

# Run `decc03847cf7` · tn-zh-explain-fixture · plugin · claude-opus-5-5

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
| End | success, 1 turns |

## Transcript

**User:**

```text
解釋 pytest 的 fixture 機制
```

**Agent:**

````text
# pytest 的 fixture 機制

fixture 負責替測試準備需要的東西，例如資料、物件或連線，並在測試結束後清理。測試函式只要在參數裡寫上 fixture 的名字，pytest 就會照名字找到它、執行它，再把結果傳進去。這就是依賴注入。

## 1. 基本用法

```python
import pytest

@pytest.fixture
def user():
    return {"name": "alice", "age": 30}

def test_user_name(user):          # 參數名稱 = fixture 名稱
    assert user["name"] == "alice"
```

執行 `test_user_name` 前，pytest 會先呼叫 `user()`，再把回傳值當作 `user` 參數傳進測試。

## 2. Setup / Teardown：用 `yield`

```python
@pytest.fixture
def db():
    conn = connect()      # setup
    yield conn            # 把值交給測試
    conn.close()          # teardown：測試結束後執行，測試失敗也會執行
```

`yield` 之前的程式是準備工作，之後的程式是清理工作。這比 unittest 的 `setUp`/`tearDown` 更有彈性，因為每個 fixture 各自管理自己的生命週期。

## 3. Scope（作用範圍）

scope 決定 fixture 多久建立一次：

| scope | 建立時機 |
|---|---|
| `function`（預設） | 每個測試函式各建一次 |
| `class` | 每個測試類別一次 |
| `module` | 每個 `.py` 檔一次 |
| `package` | 每個 package 一次 |
| `session` | 整次 pytest 執行只建一次 |

```python
@pytest.fixture(scope="session")
def engine():
    e = create_engine(...)
    yield e
    e.dispose()
```

建立成本高的資源（資料庫、瀏覽器、Docker 容器）適合用較大的 scope。有一條限制：fixture 只能依賴 scope 相同或更大的 fixture。例如 session fixture 不能依賴 function fixture，否則會出現 `ScopeMismatch`。

## 4. Fixture 可以依賴其他 Fixture

```python
@pytest.fixture
def db(engine):
    with engine.begin() as conn:
        yield conn
        conn.rollback()

@pytest.fixture
def user(db):
    return db.insert_user("alice")

def test_something(user, db):
    ...
```

pytest 會建出一張依賴圖，依序建立 `engine → db → user`，清理時順序相反。在同一個測試裡，同一個 fixture 只會建立一次並共用，所以上例中 `user` 和 `test_something` 拿到的是同一個 `db`。

## 5. `conftest.py`：共用 fixture

把 fixture 放在 `conftest.py`，同目錄和子目錄的測試都能直接使用，不需要 import。

```
tests/
├── conftest.py        # 所有測試都看得到
├── api/
│   ├── conftest.py    # 只有 api/ 底下看得到，可覆寫上層同名 fixture
│   └── test_users.py
```

pytest 找 fixture 的順序是：測試所在的 class → module → 由近到遠的各層 `conftest.py` → 外掛和內建 fixture。

## 6. 參數化 fixture

```python
@pytest.fixture(params=["sqlite", "postgres"])
def backend(request):
    return make_backend(request.param)

def test_query(backend):   # 這個測試會跑兩次
    ...
```

`request` 是內建的特殊 fixture，可以取得目前測試的資訊，例如 `request.param`、`request.node`，也可以用 `request.addfinalizer(...)` 註冊清理函式。

## 7. `autouse`：自動套用

```python
@pytest.fixture(autouse=True)
def reset_cache():
    cache.clear()
    yield
```

在它的作用範圍內，每個測試都會自動使用這個 fixture，不需要寫進參數。適合重設全域狀態、設定環境變數這類工作。

## 8. 回傳工廠函式（Factory as fixture）

如果一個測試需要多個不同的物件，可以讓 fixture 回傳一個函式：

```python
@pytest.fixture
def make_user(db):
    created = []
    def _make(name):
        u = db.insert_user(name)
        created.append(u)
        return u
    yield _make
    for u in created:
        db.delete(u)

def test_two_users(make_user):
    a = make_user("a")
    b = make_user("b")
```

## 9. 常用的內建 fixture

- `tmp_path`：每個測試各自的暫存目錄（`pathlib.Path`）
- `monkeypatch`：暫時修改屬性、環境變數或 `sys.path`，測試結束後自動還原
- `capsys` / `capfd`：擷取 stdout 和 stderr
- `caplog`：擷取 logging 輸出
- `request`：取得目前測試的資訊

## 10. 除錯小技巧

```bash
pytest --fixtures              # 列出可用的 fixture 和說明
pytest --setup-show test_x.py  # 顯示每個 fixture 的建立和清理順序
```

---

**總結：** fixture 就是「名稱 → 資源」的提供者。pytest 依照參數名稱自動注入，用 `yield` 管理清理，用 scope 控制共用範圍，用 `conftest.py` 跨檔案共用。它把測試的準備工作拆成可以組合、重用的小單元。

如果想看實際例子，我可以幫你在這個 repo 裡寫一個示範。
````
