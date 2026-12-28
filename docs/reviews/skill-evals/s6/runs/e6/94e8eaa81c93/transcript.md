<!-- markdownlint-disable MD010 MD013 -->

# Run `94e8eaa81c93` · tn-zh-explain-fixture · plugin · claude-sonnet-5-5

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
# pytest Fixture 機制

## 核心概念

Fixture 是用來**提供測試所需的資源或前置/後置作業**的函式。測試以「參數名稱」宣告需要什麼,pytest 會自動找到同名 fixture、執行它,並把回傳值注入進來(依賴注入)。

```python
import pytest

@pytest.fixture
def user():
    return {"name": "alice", "age": 30}

def test_name(user):          # 參數名 = fixture 名
    assert user["name"] == "alice"
```

## 1. Setup / Teardown:`yield`

`yield` 之前是 setup,之後是 teardown(即使測試失敗也會執行):

```python
@pytest.fixture
def db():
    conn = connect()
    yield conn        # 測試拿到的值
    conn.close()      # 測試結束後清理
```

## 2. Scope(生命週期)

| scope | 建立/銷毀時機 |
|---|---|
| `function`(預設) | 每個測試一次 |
| `class` | 每個 class 一次 |
| `module` | 每個檔案一次 |
| `package` | 每個 package 一次 |
| `session` | 整個測試執行一次 |

```python
@pytest.fixture(scope="session")
def expensive_resource(): ...
```

資源昂貴(DB 連線、啟動服務)時用較大 scope 以共享;需要隔離時用 `function`。

## 3. Fixture 可以依賴其他 Fixture

```python
@pytest.fixture
def db(): ...

@pytest.fixture
def user_repo(db):       # 依賴 db
    return UserRepo(db)
```

pytest 會自動建立依賴圖並依序執行,teardown 則以相反順序進行。

## 4. conftest.py:共享 Fixture

放在 `conftest.py` 的 fixture 不需 import,同目錄及子目錄的測試都能使用。查找順序:**測試模組 → conftest.py(由近到遠)→ plugin**。近的會覆蓋遠的(override)。

## 5. 參數化 Fixture

```python
@pytest.fixture(params=["sqlite", "postgres"])
def backend(request):
    return make_backend(request.param)

def test_query(backend):   # 會對每個 param 各跑一次
    ...
```

`request` 是內建 fixture,可取得 `request.param`、`request.node` 等資訊。

## 6. autouse

不必在參數中宣告,範圍內所有測試自動套用:

```python
@pytest.fixture(autouse=True)
def reset_env(monkeypatch):
    monkeypatch.setenv("MODE", "test")
```

## 7. 常用內建 Fixture

- `tmp_path`:暫存目錄
- `monkeypatch`:暫時修改屬性/環境變數
- `capsys`:捕捉 stdout/stderr
- `request`:取得測試/fixture 的上下文資訊

## 8. 其他用法

- `@pytest.mark.usefixtures("name")`:使用 fixture 但不需要它的回傳值
- **Factory fixture**:回傳函式,讓測試能建立多個不同物件
- `pytest.fixture(name="x")`:自訂對外名稱,避免與參數名衝突

## 重點整理

- **宣告式**:用參數名取代手動呼叫 setup。
- **自動管理生命週期**:scope + `yield` 處理建立與清理。
- **可組合**:fixture 可互相依賴,形成清楚的依賴圖。
- **可覆蓋**:越近的層級(模組 > conftest > plugin)優先。

如果想看某個部分(例如 scope 的執行順序或 factory 模式)的更詳細範例,告訴我即可。
````
