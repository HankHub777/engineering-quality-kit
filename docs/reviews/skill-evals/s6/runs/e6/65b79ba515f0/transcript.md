<!-- markdownlint-disable MD010 MD013 -->

# Run `65b79ba515f0` · tn-zh-explain-fixture · plugin · claude-opus-5-5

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

fixture 負責替測試**準備環境和資源**，必要時在測試結束後**清理**。測試函式在參數列寫上 fixture 的名稱，pytest 就會自動建立它並傳進來。這就是依賴注入。

## 1. 基本用法

```python
import pytest

@pytest.fixture
def user():
    return {"name": "alice", "age": 30}

def test_user_name(user):      # 參數名稱 = fixture 名稱
    assert user["name"] == "alice"
```

pytest 看到 `test_user_name` 需要 `user`，會先呼叫 `user()`，再把回傳值傳給測試。

## 2. setup／teardown：用 `yield`

```python
@pytest.fixture
def db_conn():
    conn = connect_db()        # setup
    yield conn                 # 把資源交給測試
    conn.close()               # teardown：測試結束後執行（就算測試失敗也會跑）
```

`yield` 之前是準備，之後是清理。這比 unittest 的 `setUp`/`tearDown` 更集中，也更好組合。

## 3. Scope：fixture 活多久

| scope | 建立次數 |
|---|---|
| `function`（預設） | 每個測試一次 |
| `class` | 每個測試類別一次 |
| `module` | 每個 `.py` 檔一次 |
| `package` | 每個套件一次 |
| `session` | 整個測試執行一次 |

```python
@pytest.fixture(scope="session")
def app():
    return create_app()   # 成本高的資源只建立一次
```

規則：一個 fixture 只能依賴 scope **相同或更大**的 fixture。例如 `session` fixture 不能使用 `function` fixture，否則會報 `ScopeMismatch`。

## 4. fixture 可以依賴其他 fixture

```python
@pytest.fixture
def db():
    ...

@pytest.fixture
def user_repo(db):            # 依賴 db
    return UserRepo(db)

def test_create(user_repo):   # pytest 會自動解析出 db → user_repo 這條鏈
    ...
```

pytest 會建出一張依賴圖並依序建立。同一個測試裡，同一個 fixture 只會建立一次，結果會快取起來共用。

## 5. `conftest.py`：共用 fixture

把 fixture 放在 `conftest.py`，**同一目錄和所有子目錄**的測試都能直接使用，不需要 import。

```
tests/
├── conftest.py          # 這裡的 fixture 全部測試都看得到
├── test_a.py
└── api/
    ├── conftest.py      # 只有 api/ 底下看得到，也可以覆寫上層同名 fixture
    └── test_b.py
```

查找順序：測試類別 → 測試模組 → 由近到遠的 `conftest.py` → plugin／內建 fixture。

## 6. 參數化 fixture

```python
@pytest.fixture(params=["sqlite", "postgres"])
def db(request):
    return make_db(request.param)

def test_query(db):   # 會跑兩次，各用一種 db
    ...
```

`request` 是內建的特殊 fixture。透過它可以拿到 `param`、目前的測試節點（`request.node`），也可以用 `request.addfinalizer()` 註冊清理函式。

## 7. `autouse`：不用宣告也會自動套用

```python
@pytest.fixture(autouse=True)
def reset_env(monkeypatch):
    monkeypatch.setenv("ENV", "test")
```

它的作用範圍內的每個測試都會自動使用這個 fixture。適合全域重置，但要少用，因為測試的依賴會變得看不出來。

## 8. 常用的內建 fixture

- `tmp_path`：每個測試各自的暫存目錄（`pathlib.Path`）
- `monkeypatch`：暫時修改屬性、環境變數、`sys.path`，測試結束後自動還原
- `capsys` / `capfd`：擷取 stdout／stderr
- `caplog`：擷取 logging 輸出
- `request`：取得目前測試的資訊

## 9. 執行流程總結

1. pytest 收集測試，讀取每個測試函式的參數名稱。
2. 依名稱找到對應的 fixture（依上述查找順序）。
3. 遞迴解析 fixture 之間的依賴，依 scope 決定建立新的還是重用快取。
4. 執行到 `yield`（或 `return`），把值注入測試。
5. 測試結束後，依 scope 結束時機，以**建立順序的反向**執行 teardown。

## 小技巧

- `pytest --fixtures`：列出目前可用的所有 fixture 和說明
- `pytest --setup-show`：顯示每個 fixture 何時 setup、何時 teardown，除錯時很好用
- 需要「工廠」時，讓 fixture 回傳一個函式，測試裡就能建立多個實例：
  ```python
  @pytest.fixture
  def make_user():
      def _make(name="alice"):
          return User(name)
      return _make
  ```

如果你想看這個 repo 裡現有 fixture 的寫法，我可以幫你逐一說明。
````
