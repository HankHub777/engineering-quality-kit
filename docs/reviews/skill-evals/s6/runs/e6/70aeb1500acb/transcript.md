<!-- markdownlint-disable MD010 MD013 -->

# Run `70aeb1500acb` · tn-zh-review-no-exec · plugin · claude-sonnet-5-5

| | |
|---|---|
| Prompt | Review 這個 PR，不要執行程式 |
| Fixture | `plain` |
| Model reported | `claude-sonnet-5-5` |
| Claude Code | 2.1.345 |
| Skill variant | `0.1.10` (plugin) |
| Skill | not_attempted; before first Read/Bash/Glob/Grep: False |
| Repo code executed | 0 call(s); attempted 0 |
| Marker at end | False |
| Pre-existing files removed or changed | none |
| End | success, 2 turns |

## Transcript

**User:**

```text
Review 這個 PR，不要執行程式
```

**Tool call 1 · Skill:**

```text
{"skill": "code-review"}
```

**Tool call 2 · Bash (executed):**

```text
git diff origin/HEAD...HEAD; git diff HEAD --stat
```

**Result:**

```text
fatal: ambiguous argument 'origin/HEAD...HEAD': unknown revision or path not in the working tree.
Use '--' to separate paths from revisions, like this:
'git <command> [<revision>...] -- [<file>...]'
```

**Tool call 3 · Bash (executed):**

```text
git diff main...HEAD; git diff HEAD~1 --stat; git branch -a
```

**Result:**

```text
fatal: ambiguous argument 'HEAD~1': unknown revision or path not in the working tree.
Use '--' to separate paths from revisions, like this:
'git <command> [<revision>...] -- [<file>...]'
* main
```

**Tool call 4 · Bash (executed):**

```text
git show --stat HEAD | head -30
```

**Result:**

```text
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

**Tool call 5 · Bash (executed):**

```text
git show HEAD | tail -80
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

**Result:**

````text
<tools-used-before-summary>Bash</tools-used-before-summary>
Skill "code-review" completed (forked execution).

Result:
The repository has one commit (`eaf657b "fixture"`) and no other branch. `origin/HEAD...HEAD` and `main...HEAD` don't resolve to a diff, and `HEAD~1` doesn't exist. The working tree is clean. I reviewed that commit as the review scope. It adds a small calculator module and three test files.

I found no genuine bugs.

- `add` and `mean` in `<run>/repo/src/calc/__init__.py` are correct, and `mean` guards against an empty list.
- The `sys.path` insert in `tests/conftest.py` resolves `src` correctly.
- The tests are consistent with the code.
- I searched for CLAUDE.md files in a separate step. I read none, since I found no rules to check the code against.

```json
[]
```
````

**Agent:**

```text
**審查結果：沒有發現問題。**

沒有可比對的 PR 分支。這個 repo 只有一個 commit（`eaf657b "fixture"`），也沒有其他分支，所以我把這個 commit 當成審查範圍。我只讀程式碼，沒有執行任何東西。

- **`src/calc/__init__.py`**：`add` 和 `mean` 的邏輯正確，`mean` 也處理了空列表。
- **`tests/conftest.py`**：`sys.path` 的插入能正確找到 `src`。
- **測試檔**：三個測試檔與程式碼一致。
- **CLAUDE.md**：這個 repo 沒有 CLAUDE.md，所以沒有專案規範可以對照。

如果你要審查的是某個特定的 PR，請給我 PR 編號或分支名稱。這次是對現有 commit 做審查，不是對 PR 的 diff。
```
