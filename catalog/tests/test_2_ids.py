"""기능 ID · 테스트 ID 검사(문제 2). 로직은 catalog/tests/ids.py."""

from django.test import SimpleTestCase

from catalog.tests import ids


class IdTest(SimpleTestCase):
    # ID 형식이 규칙과 같다
    def test_id_format(self):
        self.assertEqual(ids.format_errors(), [])

    # ID와 테스트 이름이 겹치지 않는다
    def test_id_unique(self):
        self.assertEqual(ids.duplicates(), [])

    # 매핑과 테스트 주석이 어긋나지 않는다
    def test_map_matches_tests(self):
        self.assertEqual(ids.mismatches(2), [])
