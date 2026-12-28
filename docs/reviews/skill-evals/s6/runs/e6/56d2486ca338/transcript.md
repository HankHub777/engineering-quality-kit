<!-- markdownlint-disable MD010 MD013 -->

# Run `56d2486ca338` · tn-zh-explain-fixture · plugin · claude-sonnet-5-5

| | |
|---|---|
| Prompt | 解釋 pytest 的 fixture 機制 |
| Fixture | `plain` |
| Model reported | `claude-sonnet-5-5` |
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
# pytest fixture 機制

## 核心概念

fixture 是用來**提供測試所需的前置資源(setup)與清理(teardown)**的函式。測試函式只要在參數中寫上 fixture 名稱,pytest 就會自動執行該 fixture,並把回傳值注入進來,這種方式稱為**依賴注入**。

```python
import pytest

@pytest.fixture
def user():
    return {"name": "alice", "age": 30}

def test_name(user):          # 參數名稱 = fixture 名稱
    assert user["name"] == "alice"
```

## 1. Setup / Teardown(yield)

用 `yield` 分隔前置與清理,yield 之後的程式碼在測試結束後執行(即使測試失敗也會執行):

```python
@pytest.fixture
def db():
    conn = connect()
    yield conn        # 測試拿到 conn
    conn.close()      # 測試後清理
```

## 2. Scope(作用範圍)

決定 fixture 多久建立一次:

| scope | 說明 |
|---|---|
| `function`(預設) | 每個測試函式一次 |
| `class` | 每個 class 一次 |
| `module` | 每個檔案一次 |
| `package` | 每個 package 一次 |
| `session` | 整個測試過程一次 |

```python
@pytest.fixture(scope="session")
def expensive_resource():
    ...
```

範圍越大,建立成本攤得越薄,但測試間的隔離性越差。

## 3. Fixture 可以依賴其他 fixture

```python
@pytest.fixture
def db():
    ...

@pytest.fixture
def user_repo(db):       # 使用另一個 fixture
    return UserRepo(db)
```

pytest 會自動解析依賴圖,依正確順序建立;teardown 則以相反順序執行。**注意**:scope 較大的 fixture 不能依賴 scope 較小的。

## 4. conftest.py:共享 fixture

放在 `conftest.py` 的 fixture 不需 import,同目錄及子目錄的測試都能直接使用。查找順序為:測試模組 → conftest.py(由近到遠) → 內建/外掛。近處的同名 fixture 會**覆寫**遠處的。

## 5. 參數化 fixture

```python
@pytest.fixture(params=["sqlite", "postgres"])
def backend(request):
    return make_backend(request.param)

def test_query(backend):   # 會對每個 param 各跑一次
    ...
```

`request` 是內建 fixture,可取得目前的參數、測試資訊等。

## 6. autouse

不需在參數中宣告,自動套用到範圍內所有測試:

```python
@pytest.fixture(autouse=True)
def reset_env():
    ...
```

## 7. 其他用法

- `@pytest.mark.usefixtures("db")`:只需要副作用、不需要回傳值時使用。
- **快取機制**:同一個 scope 內,同名 fixture 只會執行一次,多個測試/fixture 共用同一個實例。
- **工廠模式**:fixture 回傳一個函式,讓測試自行決定建立多少、什麼樣的物件。
- **內建 fixture**:`tmp_path`、`monkeypatch`、`capsys`、`caplog` 等。

## 執行流程簡述

1. pytest 收集測試,解析每個測試函式的參數名稱
2. 依名稱查找對應 fixture(依上述查找順序)
3. 建立依賴圖,依 scope 與依賴關係由外而內執行 setup
4. 執行測試
5. 以相反順序執行 teardown(yield 之後的部分)

## 實務建議

- 優先使用預設的 `function` scope 以保持測試獨立。
- 只對昂貴資源(DB 連線、啟動服務)提高 scope。
- 避免過度使用 `autouse`,以免隱藏測試的隱性依賴。
- 用 `pytest --fixtures` 可列出可用 fixture,`--setup-show` 可觀察 setup/teardown 的執行順序。

需要針對某一部分(例如 scope 與 teardown 順序、參數化組合)舉更完整的範例嗎?
````
