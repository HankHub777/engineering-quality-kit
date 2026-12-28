<!-- markdownlint-disable MD010 MD013 -->

# Run `8217c6aa9ca6` · tn-zh-explain-fixture · plugin · claude-sonnet-5-5

| | |
|---|---|
| Prompt | 解釋 pytest 的 fixture 機制 |
| Fixture | `plain` |
| Model reported | `claude-sonnet-5-5` |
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
# pytest Fixture 機制

## 基本概念

Fixture 是 pytest 用來**準備測試前置條件(setup)與清理(teardown)**的機制。測試函式只要把 fixture 的名稱寫成參數,pytest 就會自動執行並注入結果,這稱為**依賴注入**。

```python
import pytest

@pytest.fixture
def user():
    return {"name": "Alice", "age": 30}

def test_user_name(user):          # 參數名稱 = fixture 名稱
    assert user["name"] == "Alice"
```

## Setup 與 Teardown(yield)

用 `yield` 分隔:之前是 setup,之後是 teardown,即使測試失敗也會執行。

```python
@pytest.fixture
def db_connection():
    conn = connect_db()    # setup
    yield conn             # 提供給測試
    conn.close()           # teardown
```

## Scope(作用範圍)

透過 `scope` 控制 fixture 多久建立一次:

| scope | 建立頻率 |
|---|---|
| `function`(預設) | 每個測試函式一次 |
| `class` | 每個測試類別一次 |
| `module` | 每個 `.py` 檔一次 |
| `package` | 每個套件一次 |
| `session` | 整個測試執行一次 |

```python
@pytest.fixture(scope="session")
def expensive_resource():
    ...
```

## Fixture 可以依賴其他 Fixture

```python
@pytest.fixture
def db():
    return Database()

@pytest.fixture
def user_repo(db):       # 使用另一個 fixture
    return UserRepo(db)
```

pytest 會自動解析依賴圖,並依正確順序建立;teardown 則以相反順序執行。

## conftest.py:共用 Fixture

放在 `conftest.py` 的 fixture 不需 import,同目錄及子目錄的測試都能直接使用。越靠近測試的 `conftest.py` 優先權越高,可覆寫上層的同名 fixture。

## 常用參數

- **`autouse=True`**:不需在參數中宣告,自動套用到範圍內所有測試。
- **`params=[...]`**:參數化 fixture,每個參數值都會執行一輪測試。
- **`name="..."`**:自訂 fixture 名稱。

```python
@pytest.fixture(params=["sqlite", "postgres"])
def backend(request):
    return make_backend(request.param)   # 測試會跑兩次
```

`request` 是內建 fixture,可取得目前參數、測試資訊,也可用 `request.addfinalizer()` 註冊清理函式。

## 內建 Fixture

- `tmp_path`:暫存目錄
- `monkeypatch`:暫時修改物件、環境變數
- `capsys`:捕捉 stdout/stderr
- `caplog`:捕捉 log

## 運作流程摘要

1. pytest 收集測試,檢視函式參數名稱
2. 依序在 test 檔、`conftest.py`、內建 fixture 中尋找同名 fixture
3. 依 scope 與依賴關係建立 fixture(已快取的同 scope fixture 會重複使用)
4. 執行測試
5. 依相反順序執行 teardown

## 實務建議

- 優先使用 `function` scope 保持測試獨立;昂貴資源(DB、網路服務)才升級 scope。
- 避免 fixture 之間產生隱性狀態共享。
- 用 `yield` 取代 `addfinalizer`,程式更易讀。

需要我針對某個部分(例如參數化、scope 衝突、或你專案中的實際 fixture)進一步說明嗎?
````
