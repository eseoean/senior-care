import unittest

from senior_care.access import Role, authenticate, demo_login


class DemoAccessTest(unittest.TestCase):
    def test_social_worker_scope_is_limited_to_assigned_residents(self) -> None:
        identity = demo_login("worker-seongbuk")

        self.assertEqual(identity.role, Role.SOCIAL_WORKER)
        self.assertTrue(identity.can_access_resident("resident-001"))
        self.assertFalse(identity.can_access_resident("resident-006"))

    def test_admin_can_access_any_resident(self) -> None:
        identity = demo_login("admin-demo")

        self.assertTrue(identity.can_access_resident("resident-external"))
        self.assertTrue(identity.can("MANAGE_INCIDENT"))

    def test_authenticate_rejects_unknown_or_malformed_tokens(self) -> None:
        self.assertIsNone(authenticate(None))
        self.assertIsNone(authenticate("Basic demo-token-admin"))
        self.assertIsNone(authenticate("Bearer invalid"))


if __name__ == "__main__":
    unittest.main()
