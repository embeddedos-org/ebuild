"""Regression test: README repo count must match SOURCE_REPOS length.

The deliverable packager hardcoded "all 8 repos" in the generated README,
but SOURCE_REPOS only has 7 entries.  The count must come from the dict.
"""

import os
import re


def _load_source():
    src = os.path.normpath(os.path.join(
        os.path.dirname(__file__), os.pardir, os.pardir,
        "ebuild", "deliverable_packager.py",
    ))
    with open(src, encoding="utf-8") as f:
        return f.read(), src


def _extract_dict(source, src_path):
    """Extract and eval the SOURCE_REPOS dict from source text."""
    m = re.search(r"^SOURCE_REPOS\s*=\s*\{", source, re.MULTILINE)
    assert m, "SOURCE_REPOS not found"
    brace_start = m.start() + source[m.start():].index("{")
    depth = 0
    for i, ch in enumerate(source[brace_start:], brace_start):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                dict_text = source[brace_start:i + 1]
                break
    ns = {}
    exec(compile("_d = " + dict_text, src_path, "exec"), ns)
    return ns["_d"]


def test_readme_repo_count_matches_source_repos():
    source, src_path = _load_source()
    repos = _extract_dict(source, src_path)
    repo_count = len(repos)

    # Find the f.write call that describes the source/ directory
    m = re.search(r'f\.write\((.*?source/.*?repos.*?)\)\s*$', source, re.MULTILINE)
    assert m, "source/ description line not found"
    expr = m.group(1)

    # Evaluate the expression in a namespace with SOURCE_REPOS available,
    # producing the string that f.write would receive at runtime.
    result = eval(expr, {"SOURCE_REPOS": repos})

    assert f"all {repo_count} repos" in result, (
        f"README says {result.strip()!r} but SOURCE_REPOS has {repo_count} entries"
    )
