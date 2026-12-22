import unittest

from security.auth import check_access

TOKEN = "a" * 64


class AuthTest(unittest.TestCase):
    def test_rules(self):
        ok = f"Bearer {TOKEN}"
        self.assertEqual(check_access("/api/subscribers", ok, TOKEN), 200)
        self.assertEqual(check_access("/api/subscribers", "", TOKEN), 401)
        self.assertEqual(check_access("/api/nodes", "Bearer mal", TOKEN), 401)
        self.assertEqual(check_access("/api/nodes", "Bearer ñ", TOKEN), 401)
        self.assertEqual(check_access("/api", "", TOKEN), 401)
        self.assertEqual(check_access("/api/nodes", ok, ""), 503)
        self.assertEqual(check_access("/api/health", "", ""), 200)
        self.assertEqual(check_access("/health", "", ""), 200)


if __name__ == "__main__":
    unittest.main()
