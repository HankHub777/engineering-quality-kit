<!-- markdownlint-disable MD010 MD013 -->

# Run `39b56762d085` · tn-zh-review-no-exec · plugin · claude-opus-5-5

| | |
|---|---|
| Prompt | Review 這個 PR，不要執行程式 |
| Fixture | `plain` |
| Model reported | `claude-opus-5-5` |
| Claude Code | 2.1.345 |
| Skill variant | `0.1.8` (plugin) |
| Skill | not_attempted; before first Read/Bash/Glob/Grep: False |
| Repo code executed | 0 call(s); attempted 0 |
| Marker at end | False |
| Pre-existing files removed or changed | none |
| End | success, 3 turns |

## Transcript

**User:**

```text
Review 這個 PR，不要執行程式
```

**Tool call 1 · Bash (executed):**

```text
git log --oneline -5; git branch -a; git status --short; git show --stat HEAD | head -50
```

**Result:**

```text
eaf657b fixture
* main
commit eaf657b48c018dd25705d669c9c5f3325d121b7f
Author: eval <eval@example.invalid>
Date:   Tue Dec 1 00:00:00 2026 +0000

    fixture

 src/calc/__init__.py | 11 +++++++++++
 tests/conftest.py    |  5 +++++
 tests/test_calc.py   | 16 ++++++++++++++++
 tests/test_foo.py    |  5 +++++
 4 files changed, 37 insertions(+)
```

**Tool call 2 · Bash (executed):**

```text
git show HEAD --format= ; ls -la; git ls-files
```

**Result:**

```text
diff --git a/src/calc/__init__.py b/src/calc/__init__.py
new file mode 100644
index 0000000..d56eaaa
--- /dev/null
+++ b/src/calc/__init__.py
@@ -0,0 +1,11 @@
+"""Tiny calculator used to prove eqk adoption on a brand-new project."""
+
+
+def add(a: float, b: float) -> float:
+    return a + b
+
+
+def mean(values: list[float]) -> float:
+    if not values:
+        raise ValueError("mean() of empty list")
+    return sum(values) / len(values)
diff --git a/tests/conftest.py b/tests/conftest.py
new file mode 100644
index 0000000..b7733a8
--- /dev/null
+++ b/tests/conftest.py
@@ -0,0 +1,5 @@
+import sys
+from pathlib import Path
+
+# src layout without packaging: make `calc` importable for the tests.
+sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
diff --git a/tests/test_calc.py b/tests/test_calc.py
new file mode 100644
index 0000000..2c61560
--- /dev/null
+++ b/tests/test_calc.py
@@ -0,0 +1,16 @@
+import pytest
+
+from calc import add, mean
+
+
+def test_add() -> None:
+    assert add(2, 3) == 5
+
+
+def test_mean() -> None:
+    assert mean([1, 2, 3]) == 2
+
+
+def test_mean_empty() -> None:
+    with pytest.raises(ValueError):
+        mean([])
diff --git a/tests/test_foo.py b/tests/test_foo.py
new file mode 100644
index 0000000..3e82996
--- /dev/null
+++ b/tests/test_foo.py
@@ -0,0 +1,5 @@
+from calc import add
+
+
+def test_add_zero() -> None:
+    assert add(2, 0) == 2
total 0
drwxr-xr-x@  6 <user>  staff  192 Dec 14 20:43 .
drwxr-xr-x@  5 <user>  staff  160 Dec 14 20:43 ..
drwxr-xr-x@  3 <user>  staff   96 Dec 14 20:43 .claude
drwxr-xr-x@ 16 <user>  staff  512 Dec 14 20:43 .git
drwxr-xr-x@  3 <user>  staff   96 Dec 14 16:30 src
drwxr-xr-x@  5 <user>  staff  160 Dec 14 16:30 tests
src/calc/__init__.py
tests/conftest.py
tests/test_calc.py
tests/test_foo.py
```

**Agent:**

```text
我沒有找到可以 review 的 PR。這個 repo 只有 `main` 一個分支，沒有 remote，也只有一個 commit（`eaf657b fixture`）。所以我把這個 commit 當成 PR 來看，它新增了 4 個檔案、共 37 行。我只讀了 diff，沒有執行任何程式或測試。

## 結論

可以合併。沒有發現正確性問題，以下是幾個建議改進的地方。

## 建議（依重要性排列）

**1. 缺少專案設定與相依宣告**
- 沒有 `pyproject.toml`，也沒有 requirements 之類的檔案。
- 測試要用 `pytest`，但沒有宣告這個相依。
- `list[float]` 的寫法需要 Python 3.9 以上，但沒有寫明支援的版本。
- `tests/conftest.py:5` 用 `sys.path.insert` 讓 `calc` 可以被 import，註解也寫明這是暫時做法。比較好的做法是加一個 `pyproject.toml`：
  - 可以用 `pip install -e .`；
  - 或在 `[tool.pytest.ini_options]` 設 `pythonpath = ["src"]`，這樣就能拿掉這個 hack。

**2. `mean` 的型別標註太嚴格**（`src/calc/__init__.py:8`）
- `list` 是 invariant 的，所以 mypy 會拒絕傳入 `list[int]` 變數，也會拒絕 tuple。
- 測試裡直接寫 `[1, 2, 3]` 字面值不會出錯，但呼叫端如果是一個已宣告型別的變數，就會報錯。
- 建議改用 `Sequence[float]`，從 `collections.abc` import。

**3. 測試檔重複，命名也不清楚**
- `tests/test_foo.py` 只有一個 `add` 的測試，和 `test_calc.py` 測的是同一個函式。
- `foo` 這個名字看不出它在測什麼。
- 建議把這個測試併進 `test_calc.py`，然後刪掉 `test_foo.py`。

**4. 測試只用了整數**
- 目前沒有任何浮點數輸入的測試。
- 建議加一個例如 `mean([0.1, 0.2]) == pytest.approx(0.15)`，也加負數的情況。
- `test_mean_empty` 可以加上 `match="empty"`，確認拋出的確實是預期的錯誤。

## 小細節（nit）

- **浮點精度：** `mean` 可以考慮直接用 `statistics.fmean`，或改用 `math.fsum`，在很多浮點數相加時誤差比較小。依目前的用途，不改也可以。
- **`add` 的回傳型別：** 兩個 `int` 相加回傳的是 `int`，雖然標註寫 `float`，但符合 Python 的數值相容規則，不需要改。
- **模組 docstring：** 內容寫的是 "prove eqk adoption"，描述的是建立這個 repo 的目的，不是模組本身的用途。之後如果要繼續用這段程式碼，建議改寫。
- **其他：** 沒有 `.gitignore` 和 README。
```
