from random import Random
from unittest import TestCase

from adapters.outbound.memory.bplus_tree import BPlusTree


class BPlusTreeTests(TestCase):
    def test_random_operations_match_dictionary_for_multiple_orders(self) -> None:
        for order in (3, 4, 8, 32):
            with self.subTest(order=order):
                rng = Random(order)
                tree = BPlusTree[int, int](order)
                expected = {}
                for value in range(1500):
                    key = rng.randrange(200)
                    if rng.randrange(3) == 0:
                        self.assertEqual(tree.delete(key), key in expected)
                        expected.pop(key, None)
                    else:
                        tree.put(key, value)
                        expected[key] = value
                    self.assertEqual(tree.get(key), expected.get(key))
                    if value % 50 == 0:
                        lower = rng.randrange(200)
                        self.assertEqual(
                            list(tree.items_from(lower)),
                            sorted((k, v) for k, v in expected.items() if k >= lower),
                        )
                self.assertEqual(list(tree.items_from()), sorted(expected.items()))

    def test_deleted_separator_can_be_inserted_again(self) -> None:
        tree = BPlusTree[int, str](3)
        for key in range(20):
            tree.put(key, str(key))
        for key in range(20):
            self.assertTrue(tree.delete(key))
        self.assertEqual(list(tree.items_from()), [])
        tree.put(10, "new")
        self.assertEqual(list(tree.items_from(10)), [(10, "new")])
