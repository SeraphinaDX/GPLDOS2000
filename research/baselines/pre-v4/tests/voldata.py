# SPDX-License-Identifier: GPL-3.0-only
"""Independent host-side FAT12/16 inspection and original test-fixture writing."""
import struct


class Volume:
    def __init__(self, data):
        self.data = bytearray(data)
        self.bps = struct.unpack_from("<H", data, 11)[0]
        self.spc = data[13]
        self.reserved = struct.unpack_from("<H", data, 14)[0]
        self.fats = data[16]
        self.entries = struct.unpack_from("<H", data, 17)[0]
        self.sectors = struct.unpack_from("<H", data, 19)[0]
        self.fat_sectors = struct.unpack_from("<H", data, 22)[0]
        self.root_start = self.reserved + self.fats * self.fat_sectors
        self.root_sectors = (self.entries * 32 + self.bps - 1) // self.bps
        self.data_start = self.root_start + self.root_sectors
        self.clusters = (self.sectors - self.data_start) // self.spc
        self.bits = 12 if self.clusters < 4085 else 16
        assert self.bps == 512 and self.spc and len(data) == self.sectors * self.bps
        assert self.bits == 12 or self.clusters < 65525

    def get(self, cluster):
        offset = self.reserved * self.bps + (cluster * 2 if self.bits == 16 else cluster * 3 // 2)
        value = struct.unpack_from("<H", self.data, offset)[0]
        return value if self.bits == 16 else (value >> 4 if cluster & 1 else value & 0xfff)

    def put(self, cluster, value):
        offset = self.reserved * self.bps + (cluster * 2 if self.bits == 16 else cluster * 3 // 2)
        if self.bits == 12:
            prior = struct.unpack_from("<H", self.data, offset)[0]
            value = ((prior & 15) | (value << 4) if cluster & 1 else (prior & 0xf000) | value)
        struct.pack_into("<H", self.data, offset, value)

    def mirror(self):
        size = self.fat_sectors * self.bps
        first = self.reserved * self.bps
        for copy in range(1, self.fats):
            self.data[first + copy * size:first + (copy + 1) * size] = self.data[first:first + size]

    def mirrors_equal(self):
        size = self.fat_sectors * self.bps
        first = self.reserved * self.bps
        return all(self.data[first:first + size] == self.data[first + n * size:first + (n + 1) * size]
                   for n in range(1, self.fats))

    def cluster_offset(self, cluster):
        return (self.data_start + (cluster - 2) * self.spc) * self.bps

    @property
    def eof(self):
        return 0xfff if self.bits == 12 else 0xffff

    def add_file(self, name, content, first_cluster=4096):
        base, _, ext = name.partition(".")
        key = f"{base:8}{ext:3}".encode("ascii")
        root = self.root_start * self.bps
        pos = next(p for p in range(root, root + self.entries * 32, 32) if self.data[p] in (0, 0xe5))
        size = self.bps * self.spc
        count = (len(content) + size - 1) // size
        clusters = [first_cluster + i * 3 for i in range(count)]
        assert all(2 <= c <= self.clusters + 1 and self.get(c) == 0 for c in clusters)
        for i, cluster in enumerate(clusters):
            self.put(cluster, clusters[i + 1] if i + 1 < count else self.eof)
            part = content[i * size:(i + 1) * size]
            offset = self.cluster_offset(cluster)
            self.data[offset:offset + size] = part.ljust(size, b"\x00")
        self.data[pos:pos + 32] = bytes(32)
        self.data[pos:pos + 11] = key
        self.data[pos + 11] = 0x20
        struct.pack_into("<H", self.data, pos + 26, clusters[0] if clusters else 0)
        struct.pack_into("<I", self.data, pos + 28, len(content))
        self.mirror()

    def chain(self, first):
        seen = set()
        cluster = first
        while cluster:
            assert 2 <= cluster <= self.clusters + 1 and cluster not in seen
            seen.add(cluster)
            yield cluster
            value = self.get(cluster)
            if value >= (0xff8 if self.bits == 12 else 0xfff8):
                return
            cluster = value
        assert not seen

    def lookup(self, path):
        bounds = [(self.root_start * self.bps, self.data_start * self.bps)]
        components = path.replace("\\", "/").strip("/").upper().split("/")
        for part in components:
            base, _, ext = part.partition(".")
            key = f"{base:8}{ext:3}".encode("ascii")
            found = None
            ended = False
            for start, end in bounds:
                for pos in range(start, end, 32):
                    if self.data[pos] == 0:
                        ended = True
                        break
                    if self.data[pos:pos + 11] == key:
                        found = pos
                        break
                if found is not None or ended:
                    break
            if found is None:
                raise FileNotFoundError(path)
            cluster = struct.unpack_from("<H", self.data, found + 26)[0]
            record = {"offset": found, "attributes": self.data[found + 11],
                      "cluster": cluster, "size": struct.unpack_from("<I", self.data, found + 28)[0],
                      "time": struct.unpack_from("<H", self.data, found + 22)[0],
                      "date": struct.unpack_from("<H", self.data, found + 24)[0]}
            if part != components[-1]:
                assert record["attributes"] & 0x10
                bounds = [(self.cluster_offset(c), self.cluster_offset(c) + self.spc * self.bps)
                          for c in self.chain(cluster)]
        return record

    def read_file(self, path):
        record = self.lookup(path)
        data = b"".join(bytes(self.data[self.cluster_offset(c):self.cluster_offset(c) + self.spc * self.bps])
                        for c in self.chain(record["cluster"])) if record["cluster"] else b""
        assert len(data) >= record["size"]
        return data[:record["size"]]
