"""기능 ID · 테스트 ID 검사의 공통 로직(test_2_ids.py · test_3_ids.py가 쓴다).

매핑(notes/FEATURE_MAP.md)과 테스트 파일을 읽어 어긋난 곳을 문장 목록으로 돌려준다. 빈 목록이면 통과다.
ID 규칙은 CLAUDE.md 「이름 규칙」을 따른다.
"""

import ast
import re
from collections import Counter
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
MAP = APP / "notes" / "FEATURE_MAP.md"
DOMAINS = "CATALOG|PRICING|PICKUP|COMMON"
FEATURE_ID = re.compile(rf"F-(?:{DOMAINS})-\d{{3}}")
TEST_ID = re.compile(rf"T-(?:{DOMAINS})-\d{{3}}-(?:FUNC|REG|INT|PERF)-\d{{3}}")
ENTRY = re.compile(r"(T-\S+) → ([\w.]+)")
COMMENT_IDS = re.compile(r"(F-\S+) · (T-\S+)\s*$")


def map_rows():
    """매핑의 행 목록: (기능 ID, 테스트 칸의 항목 목록, 칸 수가 맞는가)."""
    rows = []
    for line in MAP.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| F-"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        complete = len(cells) == 5
        entries = [e.strip() for e in cells[3].split("<br>") if e.strip()] if complete else []
        rows.append((cells[0], entries, complete))
    return rows


def map_tests():
    """매핑의 테스트 항목: [(기능 ID, 테스트 ID, 파일.클래스.함수)]."""
    found = []
    for feature, entries, _ in map_rows():
        for entry in entries:
            match = ENTRY.fullmatch(entry)
            if match:
                found.append((feature, match.group(1), match.group(2)))
    return found


def format_errors():
    errors = [] if map_rows() else ["매핑에 기능 행이 없다"]
    for feature, entries, complete in map_rows():
        if not complete:
            errors.append(f"{feature}: 칸이 5개가 아니다")
        if not FEATURE_ID.fullmatch(feature):
            errors.append(f"{feature}: 기능 ID 형식이 아니다")
        for entry in entries:
            match = ENTRY.fullmatch(entry)
            if not match or not TEST_ID.fullmatch(match.group(1)):
                errors.append(f"{feature}: 테스트 칸의 형식이 아니다: {entry}")
            elif not match.group(1).startswith("T-" + feature[2:] + "-"):
                errors.append(f"{feature}: 다른 기능의 테스트 ID다: {match.group(1)}")
    return errors


def duplicates():
    errors = []
    for title, values in (
        ("기능 ID", [feature for feature, _, _ in map_rows()]),
        ("테스트 ID", [test_id for _, test_id, _ in map_tests()]),
        ("테스트 이름", [name for _, _, name in map_tests()]),
    ):
        errors += [f"{title} 중복: {value}" for value, count in Counter(values).items() if count > 1]
    return errors


def code_tests():
    """테스트 파일의 테스트: {파일.클래스.함수: 바로 위 주석 글}. ID 검사 파일은 뺀다."""
    found = {}
    for file in sorted(APP.glob("*/tests/test_*.py")):
        if file.stem.endswith("_ids"):
            continue
        source = file.read_text(encoding="utf-8")
        lines = source.splitlines()
        for cls in (n for n in ast.parse(source).body if isinstance(n, ast.ClassDef)):
            for func in (n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")):
                index = min([func.lineno] + [d.lineno for d in func.decorator_list]) - 2
                comment = []
                while index >= 0 and lines[index].strip().startswith("#"):
                    comment.insert(0, lines[index].strip())
                    index -= 1
                found[f"{file.stem}.{cls.name}.{func.name}"] = " ".join(comment)
    return found


def mismatches(problem):
    """매핑과 테스트가 어긋나는 곳. 테스트 칸이 빈 행(테스트를 만들기 전인 기능)은 건너뛴다.

    주석의 ID는 그 문제의 테스트 파일(test_<문제>_*.py)만 본다.
    """
    code = code_tests()
    mapped = {name: (feature, test_id) for feature, test_id, name in map_tests()}
    errors = [f"매핑에 적힌 테스트가 없다: {name}" for name in mapped if name not in code]
    for name, comment in code.items():
        if not name.startswith(f"test_{problem}_"):
            continue
        ids = COMMENT_IDS.search(comment)
        if not ids:
            errors.append(f"{name}: 바로 위 주석 끝에 기능 ID · 테스트 ID가 없다")
        elif name not in mapped:
            errors.append(f"{name}: 매핑에 없다")
        elif mapped[name] != ids.groups():
            errors.append(f"{name}: 주석 {ids.groups()} ≠ 매핑 {mapped[name]}")
    return errors
