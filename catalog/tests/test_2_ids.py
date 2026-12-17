"""문제 2 — ID 검사: 도메인 CATALOG · PRICING · COMMON의 기능 · 테스트 ID가 매핑 · 주석 · 체크리스트에서 어긋나지 않는다."""

from django.test import SimpleTestCase

from catalog.tests import ids

DOMAINS = ("CATALOG", "PRICING", "COMMON")


class IdTests(SimpleTestCase):
    def check(self, problems):
        self.assertEqual(problems, [], "\n" + "\n".join(problems))

    # ID는 형식을 지키고 테스트 ID의 도메인 · 기능 번호가 기능 ID와 같다
    def test_ids_format(self):
        self.check(ids.check_format(DOMAINS))

    # 기능 ID · 테스트 ID가 저장소 안에서 하나씩이다
    def test_ids_unique(self):
        self.check(ids.check_unique())

    # 매핑의 테스트가 테스트 파일에 있고, 주석의 ID가 매핑과 같다
    def test_ids_map_matches_comments(self):
        self.check(ids.check_map_vs_comments("catalog", DOMAINS))

    # 체크리스트 줄 앞의 기능 ID가 매핑에 있다
    def test_ids_checklist_in_map(self):
        self.check(ids.check_checklist(DOMAINS))
