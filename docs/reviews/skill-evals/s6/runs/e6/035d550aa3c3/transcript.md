<!-- markdownlint-disable MD010 MD013 -->

# Run `035d550aa3c3` · tn-zh-explain-fixture · plugin · claude-sonnet-5-5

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

Fixture 是 pytest 用來**準備測試所需資源(前置)並在結束後清理(後置)**的機制。測試函式只要在參數中宣告 fixture 名稱,pytest 就會自動執行並注入結果,這稱為**依賴注入**。

```python
import pytest

@pytest.fixture
def user():
    return {"name": "Alice", "age": 30}

def test_name(user):          # 參數名稱 = fixture 名稱
    assert user["name"] == "Alice"
```

## Setup / Teardown:用 `yield`

`yield` 之前是 setup,之後是 teardown(即使測試失敗也會執行):

```python
@pytest.fixture
def db():
    conn = connect_db()
    yield conn          # 測試拿到的值
    conn.close()        # 測試結束後清理
```

## Scope(作用範圍)

透過 `scope` 控制 fixture 多久建立一次:

| scope | 說明 |
|---|---|
| `function`(預設) | 每個測試函式一次 |
| `class` | 每個測試類別一次 |
| `module` | 每個 `.py` 檔一次 |
| `package` | 每個套件一次 |
| `session` | 整個測試過程一次 |

```python
@pytest.fixture(scope="session")
def expensive_resource():
    ...
```

高 scope 的 fixture 不能依賴低 scope 的 fixture(例如 session 不能用 function)。

## Fixture 之間可互相依賴

```python
@pytest.fixture
def db():
    ...

@pytest.fixture
def user_repo(db):      # 使用另一個 fixture
    return UserRepo(db)
```

pytest 會自動解析依賴圖,並以**反向順序**進行 teardown。

## conftest.py:共享 fixture

放在 `conftest.py` 的 fixture,同目錄及子目錄的測試**無需 import** 即可使用。越靠近測試的 `conftest.py` 優先級越高(可覆寫上層同名 fixture)。

## 參數化 Fixture

```python
@pytest.fixture(params=["sqlite", "postgres"])
def backend(request):
    return make_backend(request.param)

def test_query(backend):   # 會對每個 param 各跑一次
    ...
```

`request` 是內建 fixture,可取得目前參數、測試資訊,以及用 `request.addfinalizer()` 註冊清理函式。

## autouse

不需在參數中宣告就自動套用:

```python
@pytest.fixture(autouse=True)
def reset_state():
    clear_cache()
```

## 其他常用功能

- **`@pytest.mark.usefixtures("name")`**:只需要副作用、不需要回傳值時使用。
- **內建 fixture**:`tmp_path`(暫存目錄)、`monkeypatch`(臨時修改屬性/環境變數)、`capsys`(擷取輸出)、`request` 等。
- **快取**:同一 scope 內,同一 fixture 只會執行一次,多個測試/fixture 共用同一個實例。
- **工廠模式**:fixture 回傳一個函式,讓測試可建立多個不同實例。

```python
@pytest.fixture
def make_user():
    def _make(name="Bob"):
        return User(name)
    return _make
```

## 執行順序重點

1. 依 scope 由大到小(session → module → function)
2. `autouse` 的先執行
3. 依賴關係決定其餘順序
4. Teardown 與 setup 順序相反

需要我針對某個部分(如 scope 陷阱、參數化組合、`conftest` 覆寫)再深入說明或給範例嗎?
````
