<!-- markdownlint-disable MD010 MD013 -->

# Run `1d60538870d3` · tn-zh-explain-fixture · plugin · claude-opus-5-5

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

Fixture 用來準備測試需要的資源，例如資料、物件、資料庫連線或暫存檔，並在測試結束後清理。pytest 根據**函式參數名稱**做依賴注入：測試函式參數的名字和某個 fixture 相同，pytest 就會先執行那個 fixture，再把它的回傳值傳進去。

---

## 1. 基本用法

```python
import pytest

@pytest.fixture
def user():
    return {"name": "alice", "age": 30}

def test_user_name(user):          # 參數名 = fixture 名
    assert user["name"] == "alice"
```

執行順序：pytest 看到 `test_user_name` 需要 `user`，就先呼叫 `user()`，再把回傳值傳給測試。

---

## 2. Setup / Teardown：用 `yield`

`yield` 之前是準備（setup），之後是清理（teardown）。即使測試失敗，清理也會執行：

```python
@pytest.fixture
def db_conn():
    conn = connect_db()      # setup
    yield conn               # 交給測試使用
    conn.close()             # teardown
```

另一種寫法是 `request.addfinalizer(func)`，但 `yield` 比較常用。

---

## 3. Scope（作用範圍）

Scope 決定 fixture 多久建立一次：

| scope | 建立時機 |
|---|---|
| `function`（預設） | 每個測試函式一次 |
| `class` | 每個測試類別一次 |
| `module` | 每個 `.py` 檔一次 |
| `package` | 每個套件一次 |
| `session` | 整次 pytest 執行只建立一次 |

```python
@pytest.fixture(scope="session")
def expensive_resource():
    r = start_server()
    yield r
    r.stop()
```

規則：**範圍大的 fixture 不能依賴範圍小的**。例如 `session` fixture 不能使用 `function` fixture，否則會出現 `ScopeMismatch`。

---

## 4. Fixture 可以依賴其他 fixture

```python
@pytest.fixture
def config():
    return {"url": "sqlite://"}

@pytest.fixture
def db(config):              # 依賴 config
    return connect(config["url"])

def test_query(db):
    ...
```

pytest 會建立依賴圖並依序解析。同一個測試裡，同一個 fixture 只會建立一次，結果會被快取。

---

## 5. `conftest.py`：共用 fixture

把 fixture 放在 `conftest.py`，同一目錄和子目錄裡的測試都能直接使用，不需要 import：

```
tests/
├── conftest.py        ← 這裡的 fixture 全部子目錄可用
├── test_a.py
└── api/
    ├── conftest.py    ← 只給 api/ 底下使用，可覆寫上層同名 fixture
    └── test_b.py
```

查找順序由近到遠：測試類別 → 測試模組 → 所在目錄的 conftest → 上層 conftest → plugin / 內建 fixture。所以可以在較近的地方用同名 fixture 覆寫較遠的。

---

## 6. 參數化 fixture

```python
@pytest.fixture(params=["sqlite", "postgres"])
def backend(request):
    return make_backend(request.param)

def test_save(backend):   # 會跑兩次，各用一種 backend
    ...
```

`request` 是內建 fixture，可以取得 `param`、目前的測試節點、scope 等資訊。

---

## 7. `autouse`：自動套用

```python
@pytest.fixture(autouse=True)
def reset_env(monkeypatch):
    monkeypatch.setenv("MODE", "test")
```

在作用範圍內的每個測試都會自動使用它，不用寫在參數裡。適合重設全域狀態，但不要濫用，否則測試的依賴會變得不明顯。

---

## 8. 其他使用方式

```python
@pytest.mark.usefixtures("reset_env")   # 需要副作用、但不需要回傳值時
class TestX:
    ...
```

---

## 9. 常用內建 fixture

| fixture | 用途 |
|---|---|
| `tmp_path` | 每個測試各自的暫存目錄（`pathlib.Path`） |
| `monkeypatch` | 暫時修改屬性、環境變數、`sys.path`，測試結束自動還原 |
| `capsys` / `capfd` | 擷取 stdout / stderr |
| `caplog` | 擷取 logging 輸出 |
| `request` | 取得目前測試的上下文資訊 |

可以用 `pytest --fixtures` 列出所有可用的 fixture，用 `pytest --setup-show` 查看每個 fixture 的建立和清理時機，對除錯很有幫助。

---

## 整體流程

1. **收集階段**：pytest 掃描測試檔和 `conftest.py`，登記所有 fixture。
2. **解析階段**：針對每個測試，依參數名稱和 autouse 找出需要的 fixture，遞迴展開依賴。
3. **執行階段**：依 scope 和依賴順序建立 fixture，已建立且仍在 scope 內的就重用。
4. **清理階段**：scope 結束時，依**建立的相反順序**執行 `yield` 之後的程式碼。

和 `unittest` 的 `setUp/tearDown` 相比，fixture 的好處是：可以模組化組合、只在需要時才建立、能控制共用範圍，並透過 `conftest.py` 在多個檔案間共用。
````
