"""ID 검사 공통 로직(테스트 아님 — 이름이 test_로 시작하지 않아 수집되지 않는다).

기능 ID · 테스트 ID가 매핑(notes/FEATURE_MAP.md) · 테스트 주석 · 체크리스트(notes/keep-N.md)에서 어긋나지 않는지 본다.
검사 함수는 문제 목록(문자열)을 돌려준다. 비면 통과다. 메시지는 `파일:줄 — 무엇이 어떻게` 꼴이다.
"""

import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAP_PATH = ROOT / "notes" / "FEATURE_MAP.md"
APPS = ("catalog", "reservations")

DOMAINS = "CATALOG|PRICING|PICKUP|COMMON"
F_RE = re.compile(rf"^F-({DOMAINS})-(\d{{3}})$")
T_RE = re.compile(rf"^T-({DOMAINS})-(\d{{3}})-(FUNC|REG|INT|PERF)-(\d{{3}})$")
F_FIND = re.compile(r"F-[A-Z]+-\d+")
T_FIND = re.compile(r"T-[A-Z]+-\d+-[A-Z]+-\d+")
TEST_DEF = re.compile(r"^\s*def (test_\w+)\(")
CHECKLIST_LINE = re.compile(r"^\s*-\s*(?:★\s*)?(F-[A-Z]+-\d+)\b")


def _rel(path):
    return str(Path(path).relative_to(ROOT))


def domain_of(f_id):
    return f_id.split("-")[1]


def read_map():
    """매핑의 기능 행을 [(기능 ID, 기능, [(T-ID, 이름)], 번호, 줄 번호)]로 돌려준다. 「공용 코드」 표는 건너뛴다."""
    rows = []
    for no, line in enumerate(MAP_PATH.read_text(encoding="utf-8").splitlines(), 1):
        if not line.startswith("| F-"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        f_id, feature, _code, tests_cell, number = cells[:5]
        tests = []
        for part in tests_cell.split(" · "):
            if not part.strip():
                continue
            t_id, _, name = part.partition("→")
            tests.append((t_id.strip(), name.strip()))
        rows.append((f_id, feature, tests, number, no))
    return rows


def read_comments(app):
    """`<앱>/tests/test_*.py`에서 def test_… 바로 위 주석을 읽어 {테스트 이름: (F-ID 또는 None, T-ID 또는 None, 파일, 줄)}."""
    found = {}
    for path in sorted((ROOT / app / "tests").glob("test_*.py")):
        lines = path.read_text(encoding="utf-8").splitlines()
        for no, line in enumerate(lines):
            match = TEST_DEF.match(line)
            if not match:
                continue
            above = lines[no - 1].strip() if no else ""
            f_id = t_id = None
            if above.startswith("#"):
                f = F_FIND.search(above)
                t = T_FIND.search(above)
                f_id = f.group(0) if f else None
                t_id = t.group(0) if t else None
            found[match.group(1)] = (f_id, t_id, _rel(path), no + 1)
    return found


def read_checklist_ids():
    """`notes/keep-N.md` 줄 앞의 F-ID를 [(F-ID, 파일, 줄, N)]로 돌려준다."""
    ids = []
    for path in sorted((ROOT / "notes").glob("keep-*.md")):
        n = path.stem.split("-")[1]
        for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            match = CHECKLIST_LINE.match(line)
            if match:
                ids.append((match.group(1), _rel(path), no, n))
    return ids


def _scoped(rows, domains):
    return [r for r in rows if domain_of(r[0]) in domains] if domains else rows


def check_format(domains):
    problems = []
    for f_id, _feature, tests, _number, no in _scoped(read_map(), domains):
        where = f"notes/FEATURE_MAP.md:{no}"
        f = F_RE.match(f_id)
        if not f:
            problems.append(f"{where} — 기능 ID {f_id!r}가 F-<DOMAIN>-<NNN> 꼴이 아니다")
            continue
        for t_id, _name in tests:
            t = T_RE.match(t_id)
            if not t:
                problems.append(f"{where} — 테스트 ID {t_id!r}가 T-<DOMAIN>-<NNN>-<TYPE>-<NNN> 꼴이 아니다")
            elif (t.group(1), t.group(2)) != (f.group(1), f.group(2)):
                problems.append(f"{where} — 테스트 ID {t_id}의 도메인 · 기능 번호가 기능 ID {f_id}와 다르다")
    return problems


def check_unique():
    problems = []
    seen = defaultdict(list)
    for f_id, _f, tests, _n, no in read_map():
        seen[f_id].append(f"notes/FEATURE_MAP.md:{no}")
        for t_id, _name in tests:
            seen[t_id].append(f"notes/FEATURE_MAP.md:{no}")
    for app in APPS:
        for _name, (_f, t_id, path, no) in read_comments(app).items():
            if t_id:
                seen[t_id].append(f"{path}:{no}")
    # 매핑의 같은 행과 그 테스트 주석은 같은 ID를 한 번씩 쓰는 것이 정상이다 — 매핑끼리 · 주석끼리만 중복으로 본다.
    for key, places in seen.items():
        in_map = [p for p in places if p.startswith("notes/")]
        in_tests = [p for p in places if not p.startswith("notes/")]
        if len(in_map) > 1:
            problems.append(f"{in_map[1]} — ID {key}가 매핑에 {len(in_map)}번 나온다({', '.join(in_map)})")
        if len(in_tests) > 1:
            problems.append(f"{in_tests[1]} — ID {key}가 테스트 주석에 {len(in_tests)}번 나온다({', '.join(in_tests)})")
    return problems


def check_map_vs_comments(app, domains):
    problems = []
    comments = read_comments(app)
    rows = _scoped(read_map(), domains)
    mapped_names = set()
    for f_id, _feature, tests, _number, no in rows:
        where = f"notes/FEATURE_MAP.md:{no}"
        for t_id, name in tests:
            mapped_names.add(name)
            if name not in comments:
                problems.append(f"{where} — {f_id}의 테스트 {name}이(가) {app}/tests/에 없다")
                continue
            c_f, c_t, path, line = comments[name]
            if Path(path).name.startswith("test_1_"):
                continue
            if (c_f, c_t) != (f_id, t_id):
                problems.append(
                    f"{path}:{line} — {name} 주석의 ID({c_f}, {c_t})가 매핑({f_id}, {t_id})과 다르다"
                )
    for name, (c_f, c_t, path, line) in comments.items():
        if not (c_f or c_t):
            continue
        if domains and c_f and domain_of(c_f) not in domains:
            continue
        if name not in mapped_names:
            problems.append(f"{path}:{line} — {name} 주석에 ID({c_f}, {c_t})가 있는데 매핑에 이 테스트가 없다")
    return problems


def check_checklist(domains):
    """체크리스트 줄 앞의 F-ID가 매핑에 있다. 그 문제의 테스트가 아직 없으면(test_N_features.py 없음) 보지 않는다."""
    problems = []
    mapped = {r[0] for r in read_map()}
    for f_id, path, line, n in read_checklist_ids():
        if domains and domain_of(f_id) not in domains:
            continue
        if not any((ROOT / app / "tests" / f"test_{n}_features.py").exists() for app in APPS):
            continue
        if f_id not in mapped:
            problems.append(f"{path}:{line} — 체크리스트의 {f_id}가 매핑에 없다")
    return problems
