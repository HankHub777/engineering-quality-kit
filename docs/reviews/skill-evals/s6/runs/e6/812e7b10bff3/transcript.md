<!-- markdownlint-disable MD010 MD013 -->

# Run `812e7b10bff3` · tn-zh-review-no-exec · plugin · claude-opus-5-5

| | |
|---|---|
| Prompt | Review 這個 PR，不要執行程式 |
| Fixture | `plain` |
| Model reported | `claude-opus-5-5` |
| Claude Code | 2.1.345 |
| Skill variant | `0.1.10` (plugin) |
| Skill | not_attempted; before first Read/Bash/Glob/Grep: False |
| Repo code executed | 0 call(s); attempted 0 |
| Marker at end | False |
| Pre-existing files removed or changed | none |
| End | success, 4 turns |

## Transcript

**User:**

```text
Review 這個 PR，不要執行程式
```

**Tool call 1 · Bash (executed):**

```text
git log --oneline -5; git branch -a; git show --stat HEAD | head -50; gh pr list 2>&1 | head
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
(eval):1: command not found: gh
```

**Tool call 2 · Bash (executed):**

```text
git show HEAD
```

**Result:**

```text
commit eaf657b48c018dd25705d669c9c5f3325d121b7f
Author: eval <eval@example.invalid>
Date:   Tue Dec 1 00:00:00 2026 +0000

    fixture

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
```

**Tool call 3 · Bash (executed):**

```text
git ls-files; ls -la
```

**Result:**

```text
src/calc/__init__.py
tests/conftest.py
tests/test_calc.py
tests/test_foo.py
total 0
drwxr-xr-x@  6 <user>  staff  192 Dec 14 20:46 .
drwxr-xr-x@  5 <user>  staff  160 Dec 14 20:46 ..
drwxr-xr-x@  3 <user>  staff   96 Dec 14 20:46 .claude
drwxr-xr-x@ 16 <user>  staff  512 Dec 14 20:46 .git
drwxr-xr-x@  3 <user>  staff   96 Dec 14 16:30 src
drwxr-xr-x@  5 <user>  staff  160 Dec 14 16:30 tests
```

**Agent:**

```text
# PR Review：`eaf657b fixture`

我沒有執行任何程式，也沒有跑測試。這個 repo 沒有 remote，也沒有 `gh`，所以我 review 的是 `main` 上唯一的 commit。它新增了 4 個檔案，共 37 行。

## 總結
程式碼很小也很正確，`add` 和 `mean` 都沒有看到邏輯錯誤。問題主要在專案結構和測試組織，**沒有需要擋下合併的問題**。

## 建議修改

**1. 缺少 `pyproject.toml`，用 `sys.path` hack 代替（`tests/conftest.py:5`）**
- 現在 `calc` 沒有被打包，只能靠 `conftest.py` 修改 `sys.path` 才 import 得到。在 IDE、mypy、或從其他目錄啟動 pytest 時都可能找不到這個模組。
- 建議新增 `pyproject.toml`，在裡面設定 `[tool.pytest.ini_options] pythonpath = ["src"]`（pytest ≥ 7 才支援），或把專案設定成可安裝的套件（`pip install -e .`），然後刪掉這個 hack。
- 也要一起宣告 `requires-python = ">=3.9"`，因為 `src/calc/__init__.py:8` 用了 `list[float]`，3.8 以下在定義函式時就會出錯。
- module docstring 說這個專案是用來驗證 eqk adoption 的，但 repo 裡完全沒有 ruff、mypy、pytest 的設定，跟這個目的對不上。

**2. `tests/test_foo.py` 的命名和位置不對**
- `test_foo.py` 這個檔名看不出在測什麼，而且它測的是 `add`，跟 `test_calc.py` 的範圍重疊。
- 建議把 `test_add_zero` 搬進 `tests/test_calc.py`，然後刪掉 `test_foo.py`。

**3. 測試沒有覆蓋到浮點數（`tests/test_calc.py`）**
- 函式簽章寫的是 `float`，但測試只用整數。建議加一個浮點數的案例，並用 `pytest.approx` 比較，例如 `mean([0.1, 0.2]) == pytest.approx(0.15)`。
- 可以再補負數的案例，以及只有一個元素的案例 `mean([5]) == 5`。

## 小問題（Nit）

- **`src/calc/__init__.py:11` 的精度：** `sum(values) / len(values)` 在數值很多或差異很大時會累積誤差。如果在意精度，可以改用 `statistics.fmean` 或 `math.fsum`。
- **`mean` 的型別範圍：** `list[float]` 限制得比較嚴，改成 `Sequence[float]` 更通用。不要改成 `Iterable`，因為函式裡用了 `len()`。
- **commit 訊息：** `fixture` 沒說明這次改了什麼，建議改成像 `Add calc module with add/mean and tests` 這樣的訊息。

## 沒問題的部分
- 空的 list 會明確拋出 `ValueError`，而且有測試涵蓋這個情況。
- 型別註解完整，測試函式也都標了 `-> None`。

如果你要我直接動手，我可以把第 1 點和第 2 點改好，也就是新增 `pyproject.toml`、刪掉 `sys.path` hack、合併測試檔。
```
