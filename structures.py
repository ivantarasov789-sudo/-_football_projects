"""Базовые структуры данных проекта: HashTable и SegmentTree."""


class HashTable:
    """Собственная хеш-таблица на цепочках (separate chaining).

    Хеш-функция - FNV-1a. При загрузке выше LOAD_FACTOR таблица
    автоматически удваивает число корзин и перераспределяет элементы.

    put / get / contains / delete - O(1) в среднем.
    """

    INIT_SIZE = 16
    LOAD_FACTOR = 0.75

    def __init__(self, size=INIT_SIZE):
        self._size = size
        self._count = 0
        self._buckets = [[] for _ in range(size)]

    @staticmethod
    def _fnv1a(key):
        """FNV-1a: быстрый детерминированный хеш строки."""
        h = 2166136261
        for b in str(key).encode("utf-8"):
            h ^= b
            h = (h * 16777619) & 0xFFFFFFFF
        return h

    def _bucket_for(self, key):
        return self._buckets[self._fnv1a(key) % self._size]

    def _maybe_resize(self):
        if self._count / self._size <= self.LOAD_FACTOR:
            return
        old = self._buckets
        self._size *= 2
        self._buckets = [[] for _ in range(self._size)]
        self._count = 0
        for bucket in old:
            for key, value in bucket:
                self._bucket_for(key).append((key, value))
                self._count += 1

    def put(self, key, value):
        """Добавляет или заменяет значение по ключу."""
        bucket = self._bucket_for(key)
        for i, (k, _) in enumerate(bucket):
            if k == key:
                bucket[i] = (key, value)
                return
        bucket.append((key, value))
        self._count += 1
        self._maybe_resize()

    def get(self, key, default=None):
        """Возвращает значение по ключу или default, если ключа нет."""
        for k, v in self._bucket_for(key):
            if k == key:
                return v
        return default

    def contains(self, key):
        for k, _ in self._bucket_for(key):
            if k == key:
                return True
        return False

    def delete(self, key):
        bucket = self._bucket_for(key)
        for i, (k, _) in enumerate(bucket):
            if k == key:
                del bucket[i]
                self._count -= 1
                return True
        return False

    def setdefault(self, key, default):
        """Как dict.setdefault: возвращает значение ключа, иначе кладёт default."""
        value = self.get(key, _MISSING)
        if value is not _MISSING:
            return value
        self.put(key, default)
        return default

    def items(self):
        for bucket in self._buckets:
            for key, value in bucket:
                yield key, value

    def keys(self):
        for key, _ in self.items():
            yield key

    def __len__(self):
        return self._count

    def __contains__(self, key):
        return self.contains(key)


_MISSING = object()


class SegmentTree:
    """Дерево отрезков для запросов суммы на отрезке [l, r).

    build - O(n), query и update - O(log n).
    Хранится в массиве размера 2n (нерекурсивная версия).
    """

    def __init__(self, values):
        self._n = len(values)
        self._tree = [0] * (2 * self._n)
        for i, v in enumerate(values):
            self._tree[self._n + i] = v
        for i in range(self._n - 1, 0, -1):
            self._tree[i] = self._tree[2 * i] + self._tree[2 * i + 1]

    def query(self, left, right):
        """Сумма элементов на полуинтервале [left, right) за O(log n)."""
        if left < 0:
            left = 0
        if right > self._n:
            right = self._n
        if left >= right:
            return 0
        total = 0
        lo = left + self._n
        hi = right + self._n
        while lo < hi:
            if lo & 1:
                total += self._tree[lo]
                lo += 1
            if hi & 1:
                hi -= 1
                total += self._tree[hi]
            lo //= 2
            hi //= 2
        return total

    def update(self, index, value):
        """Заменяет элемент index и пересчитывает путь к корню за O(log n)."""
        i = index + self._n
        self._tree[i] = value
        i //= 2
        while i >= 1:
            self._tree[i] = self._tree[2 * i] + self._tree[2 * i + 1]
            i //= 2

    def __len__(self):
        return self._n
