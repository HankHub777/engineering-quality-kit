<!-- markdownlint-disable MD010 MD013 -->

# Run `fdcc54cd7729` · tn-zh-explain-fixture · plugin · claude-sonnet-5-5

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

fixture 是用來**提供測試所需的前置資料或資源**的函式。測試函式只要把 fixture 的名稱寫成參數,pytest 就會自動執行該 fixture,並把回傳值注入進來(依賴注入)。

```python
import pytest

@pytest.fixture
def user():
    return {"name": "Alice", "age": 30}

def test_user_name(user):          # 參數名稱 = fixture 名稱
    assert user["name"] == "Alice"
```

## Setup / Teardown:`yield`

用 `yield` 把 fixture 分成「前置」與「清理」兩段,無論測試成功或失敗,yield 之後的程式碼都會執行。

```python
@pytest.fixture
def db_connection():
    conn = connect_db()      # setup
    yield conn               # 提供給測試
    conn.close()             # teardown
```

## Scope(生命週期)

用 `scope` 控制 fixture 多久建立一次:

| scope | 說明 |
|---|---|
| `function`(預設) | 每個測試函式執行一次 |
| `class` | 每個測試類別一次 |
| `module` | 每個 `.py` 檔一次 |
| `package` | 每個套件一次 |
| `session` | 整個測試過程一次 |

```python
@pytest.fixture(scope="session")
def expensive_resource():
    ...
```

高 scope 的 fixture 不能依賴低 scope 的 fixture(例如 session 不能用 function fixture)。

## fixture 之間可以互相依賴

```python
@pytest.fixture
def db():
    return Database()

@pytest.fixture
def user_repo(db):      # 使用另一個 fixture
    return UserRepo(db)
```

pytest 會自動解析依賴順序,並以相反順序執行 teardown。

## conftest.py:共用 fixture

放在 `conftest.py` 的 fixture,同目錄及子目錄的所有測試都能使用,**不需要 import**。越靠近測試檔的 `conftest.py` 優先級越高,可以覆寫上層的同名 fixture。

## 參數化 fixture:`params`

```python
@pytest.fixture(params=["sqlite", "postgres"])
def db_type(request):
    return request.param

def test_something(db_type):   # 會跑兩次,各用一個參數
    ...
```

`request` 是內建 fixture,可取得目前測試的資訊(參數、scope、`request.addfinalizer` 等)。

## autouse:自動套用

```python
@pytest.fixture(autouse=True)
def reset_state():
    clear_cache()
```

不需要在測試參數列出,範圍內的每個測試都會自動執行。

## 常用內建 fixture

- `tmp_path`:暫存目錄(`pathlib.Path`)
- `monkeypatch`:暫時修改物件、環境變數
- `capsys`:捕捉 stdout/stderr
- `request`:取得測試/fixture 的上下文

## 執行順序重點

1. 先實例化 scope 較大的 fixture
2. 同 scope 下,`autouse` 優先
3. 再依依賴關係與參數順序執行

## 小提醒

- fixture 的結果在同一個 scope 內會被**快取**,同一個測試中多次請求同一 fixture 拿到的是同一個物件。
- 可用 `pytest --fixtures` 列出可用 fixture,`pytest --setup-show` 觀察 setup/teardown 的實際執行順序。

如果你想看實際範例或針對某個情境(例如資料庫、mock、參數化)深入說明,告訴我即可。
````
