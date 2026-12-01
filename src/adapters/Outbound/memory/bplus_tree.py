from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field
from typing import Generic, Iterator, TypeVar


K = TypeVar("K")
V = TypeVar("V")


@dataclass
class _Leaf(Generic[K, V]):
    keys: list[K] = field(default_factory=list)
    values: list[V | None] = field(default_factory=list)
    next: "_Leaf[K, V] | None" = None


@dataclass
class _Branch(Generic[K, V]):
    keys: list[K]
    children: list["_Leaf[K, V] | _Branch[K, V]"]


class BPlusTree(Generic[K, V]):
    def __init__(self, order: int = 32) -> None:
        if order < 3:
            raise ValueError("B+ tree order must be at least 3")
        self._order = order
        self._first = _Leaf[K, V]()
        self._root: _Leaf[K, V] | _Branch[K, V] = self._first

    def _locate(self, key: K) -> tuple[_Leaf[K, V], list[tuple[_Branch[K, V], int]]]:
        node = self._root
        parents = []
        while isinstance(node, _Branch):
            index = bisect_right(node.keys, key)
            parents.append((node, index))
            node = node.children[index]
        return node, parents

    def get(self, key: K) -> V | None:
        leaf, _ = self._locate(key)
        index = bisect_left(leaf.keys, key)
        if index < len(leaf.keys) and leaf.keys[index] == key:
            return leaf.values[index]
        return None

    def put(self, key: K, value: V) -> None:
        leaf, parents = self._locate(key)
        index = bisect_left(leaf.keys, key)
        if index < len(leaf.keys) and leaf.keys[index] == key:
            leaf.values[index] = value
            return
        leaf.keys.insert(index, key)
        leaf.values.insert(index, value)
        if len(leaf.keys) < self._order:
            return

        middle = len(leaf.keys) // 2
        right = _Leaf(leaf.keys[middle:], leaf.values[middle:], leaf.next)
        del leaf.keys[middle:]
        del leaf.values[middle:]
        leaf.next = right
        separator = right.keys[0]
        left: _Leaf[K, V] | _Branch[K, V] = leaf
        sibling: _Leaf[K, V] | _Branch[K, V] = right

        for parent, index in reversed(parents):
            parent.keys.insert(index, separator)
            parent.children.insert(index + 1, sibling)
            if len(parent.keys) < self._order:
                return
            middle = len(parent.keys) // 2
            separator = parent.keys[middle]
            sibling = _Branch(parent.keys[middle + 1:], parent.children[middle + 1:])
            del parent.keys[middle:]
            del parent.children[middle + 1:]
            left = parent
        self._root = _Branch([separator], [left, sibling])

    def delete(self, key: K) -> bool:
        leaf, _ = self._locate(key)
        index = bisect_left(leaf.keys, key)
        if index == len(leaf.keys) or leaf.keys[index] != key or leaf.values[index] is None:
            return False
        leaf.values[index] = None
        return True

    def items_from(self, lower: K | None = None) -> Iterator[tuple[K, V]]:
        if lower is None:
            leaf, index = self._first, 0
        else:
            leaf, _ = self._locate(lower)
            index = bisect_left(leaf.keys, lower)
        while leaf is not None:
            for position in range(index, len(leaf.keys)):
                value = leaf.values[position]
                if value is not None:
                    yield leaf.keys[position], value
            leaf, index = leaf.next, 0
