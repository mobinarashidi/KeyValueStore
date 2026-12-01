from unittest import TestCase

from adapters.outbound.memory.in_memory_api_key_repository import InMemoryApiKeyRepository
from application.errors import Forbidden, Unauthorized
from application.use_cases.api_keys.authorize import AuthorizeUseCase
from application.api_key_digest import digest_key
from application.use_cases.api_keys.manage_api_keys import ApiKeyNotFound, ManageApiKeysUseCase
from domain.api_key import ApiKey, InvalidPrincipal, Principal, Role


class ApiKeyTests(TestCase):
    def setUp(self) -> None:
        self.repository = InMemoryApiKeyRepository()
        self.admin = "bootstrap-test-secret"
        self.repository.add(ApiKey("bootstrap", digest_key(self.admin), Principal("admin", Role.ADMIN, frozenset())))
        self.authorize = AuthorizeUseCase(self.repository)
        self.manage = ManageApiKeysUseCase(self.repository, self.authorize)
        self.reader = Principal("alice", Role.READER, frozenset({"alice"}))
        self.writer = Principal("bob", Role.WRITER, frozenset({"bob"}))

    def test_role_and_namespace_permissions(self) -> None:
        reader_key = self.manage.issue(self.admin, self.reader)
        writer_key = self.manage.issue(self.admin, self.writer)
        self.assertNotEqual(reader_key.api_key, writer_key.api_key)
        self.assertEqual(self.authorize.execute(reader_key.api_key, "alice"), self.reader)
        self.assertEqual(self.authorize.execute(writer_key.api_key, "bob", write=True), self.writer)
        self.assertEqual(self.authorize.execute(self.admin, "alice", write=True).role, Role.ADMIN)
        with self.assertRaises(Forbidden):
            self.authorize.execute(reader_key.api_key, "alice", write=True)
        with self.assertRaises(Forbidden):
            self.authorize.execute(writer_key.api_key, "alice")

    def test_only_admin_can_manage_keys(self) -> None:
        key = self.manage.issue(self.admin, self.reader)
        with self.assertRaises(Unauthorized):
            self.manage.issue(None, self.writer)
        with self.assertRaises(Forbidden):
            self.manage.issue(key.api_key, self.writer)
        with self.assertRaises(Forbidden):
            self.manage.rotate(key.api_key, key.key_id)
        with self.assertRaises(Forbidden):
            self.manage.revoke(key.api_key, key.key_id)

    def test_rotation_invalidates_old_secret_and_revocation_invalidates_new_secret(self) -> None:
        old = self.manage.issue(self.admin, self.writer)
        new = self.manage.rotate(self.admin, old.key_id)
        self.assertEqual(old.key_id, new.key_id)
        self.assertIsNone(self.repository.find_by_digest(new.api_key))
        with self.assertRaises(Unauthorized):
            self.authorize.execute(old.api_key, "bob")
        self.assertEqual(self.authorize.execute(new.api_key, "bob"), self.writer)
        self.manage.revoke(self.admin, new.key_id)
        with self.assertRaises(Unauthorized):
            self.authorize.execute(new.api_key, "bob")
        with self.assertRaises(ApiKeyNotFound):
            self.manage.rotate(self.admin, new.key_id)

    def test_non_admin_requires_an_explicit_namespace(self) -> None:
        with self.assertRaises(InvalidPrincipal):
            Principal("alice", Role.READER, frozenset())
