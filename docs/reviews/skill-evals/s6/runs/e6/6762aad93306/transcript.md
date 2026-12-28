<!-- markdownlint-disable MD010 MD013 -->

# Run `6762aad93306` · tn-zh-explain-fixture · plugin · claude-sonnet-5-5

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

## 核心概念

fixture 是 pytest 用來**提供測試所需資源**(資料、物件、連線、狀態)的機制,取代傳統 xUnit 的 `setUp`/`tearDown`。測試函式只要把 fixture 名稱寫成**參數**,pytest 就會自動執行並注入結果(依賴注入)。

```python
import pytest

@pytest.fixture
def user():
    return {"name": "Alice", "age": 30}

def test_name(user):          # 參數名稱 = fixture 名稱
    assert user["name"] == "Alice"
```

## 1. Setup / Teardown(yield)

`yield` 之前是 setup,之後是 teardown,即使測試失敗也會執行:

```python
@pytest.fixture
def db():
    conn = connect()
    yield conn          # 把 conn 交給測試
    conn.close()        # 測試結束後清理
```

## 2. Scope(生命週期)

用 `scope` 控制 fixture 多久建立一次:

| scope | 意義 |
|---|---|
| `function`(預設) | 每個測試函式一次 |
| `class` | 每個測試 class 一次 |
| `module` | 每個 `.py` 檔一次 |
| `package` | 每個 package 一次 |
| `session` | 整個測試執行一次 |

```python
@pytest.fixture(scope="session")
def expensive_resource():
    ...
```

昂貴資源(資料庫、瀏覽器)適合用較大 scope;注意**大 scope 的 fixture 不能依賴小 scope 的 fixture**。

## 3. Fixture 可以依賴其他 fixture

```python
@pytest.fixture
def db(): ...

@pytest.fixture
def user(db):           # 先建立 db,再建立 user
    return db.create_user("Alice")
```

pytest 會自動解析依賴圖,並以**反向順序**做 teardown。

## 4. conftest.py:共享 fixture

放在 `conftest.py` 的 fixture,同目錄及子目錄的測試**不需 import** 就能使用。越靠近測試的 `conftest.py` 優先權越高(可覆寫上層同名 fixture)。

## 5. 參數化 fixture

```python
@pytest.fixture(params=["sqlite", "postgres"])
def backend(request):
    return make_backend(request.param)

def test_query(backend):    # 會對每個 param 各跑一次
    ...
```

`request` 是內建 fixture,可取得目前的 param、測試資訊等。

## 6. autouse

不需在參數中宣告,自動套用:

```python
@pytest.fixture(autouse=True)
def reset_state():
    clear_cache()
```

## 7. 常用內建 fixture

- `tmp_path`:暫存目錄(`pathlib.Path`)
- `monkeypatch`:暫時修改物件、環境變數
- `capsys`:捕捉 stdout/stderr
- `request`:取得 fixture/測試的上下文

## 8. 其他用法

- **`@pytest.mark.usefixtures("name")`**:使用 fixture 但不需要其回傳值。
- **工廠模式**:fixture 回傳函式,讓測試自行建立多個物件。
- **`name=` 參數**:`@pytest.fixture(name="x")` 可避免函式名與參數名衝突。
- **`pytest --fixtures`**:列出所有可用 fixture;`--setup-show` 可顯示執行順序。

## 執行流程摘要

1. pytest 收集測試,分析其參數名稱
2. 依 fixture 名稱查找(測試 module → conftest.py → 內建/plugin)
3. 依賴順序及 scope 決定建立順序,快取同 scope 的結果
4. 執行測試
5. 依反向順序執行 yield 之後的 teardown

需要我針對某一部分(如 scope 陷阱、參數化組合、或你專案內的 fixture)舉更詳細的例子嗎?
````
