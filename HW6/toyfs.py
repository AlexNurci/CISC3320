import struct
from pathlib import Path
from functools import wraps

B = 256
N = 256
I = 64
START = 19
MAX = 74 * B
SUPER = (B, N, I, 1, 2, 3, START)


class FSError(Exception):
    pass


def atomic(method):
    @wraps(method)
    def run(self, *args, **kwargs):
        before = self.disk[:]
        try:
            return method(self, *args, **kwargs)
        except FSError:
            self.disk[:] = before
            raise
    return run


class ToyFS:
    def __init__(self, image_path=None):
        self.disk = bytearray(B * N)
        struct.pack_into('<7I', self.disk, 0, *SUPER)
        for b in range(START):
            self.bit(2, b, True)
        root = self.allocate(1)
        self.put_inode(root, 2, 0, [self.allocate(2)])
        if image_path is not None and Path(image_path).exists():
            self.load(image_path)

    def bit(self, table, n, value=None):
        pos = table * B + n // 8
        mask = 1 << (n % 8)
        if value is True:
            self.disk[pos] |= mask
        elif value is False:
            self.disk[pos] &= ~mask
        return bool(self.disk[pos] & mask)

    def allocate(self, table):
        start, end = (0, I) if table == 1 else (START, N)
        for n in range(start, end):
            if not self.bit(table, n):
                self.bit(table, n, True)
                if table == 2:
                    self.disk[n*B:(n+1)*B] = bytes(B)
                return n
        raise FSError('no free inodes' if table == 1 else 'disk full')

    def inode(self, n):
        kind, size, *p = struct.unpack_from('<BI11I', self.disk, 3*B+n*64)
        blocks = [b for b in p[:10] if b]
        if p[10]:
            blocks += [b for b in struct.unpack_from('<64I', self.disk, p[10]*B) if b]
        return kind, size, blocks, p[10]

    def put_inode(self, n, kind, size, blocks, indirect=0):
        direct = (blocks[:10] + [0]*10)[:10]
        struct.pack_into('<BI11I', self.disk, 3*B+n*64,
                         kind, size, *direct, indirect)

    def entries(self, n):
        kind, _, blocks, _ = self.inode(n)
        if kind != 2:
            raise FSError('not a directory')
        for b in blocks:
            for pos in range(b*B, (b+1)*B, 32):
                name, child = struct.unpack_from('<28sI', self.disk, pos)
                yield name.rstrip(b'\0'), child, pos

    def parts(self, path):
        if not path.startswith('/'):
            raise FSError('absolute path required')
        parts = [p.encode() for p in path.split('/') if p]
        if any(len(p) > 28 or p in (b'.', b'..') or b'\0' in p for p in parts):
            raise FSError('invalid name')
        return parts

    def lookup(self, n, name):
        for entry, child, pos in self.entries(n):
            if entry == name:
                return child, pos
        return None, None

    def walk(self, parts):
        n = 0
        for name in parts:
            n, _ = self.lookup(n, name)
            if n is None:
                raise FSError('not found')
        return n

    def parent(self, path):
        parts = self.parts(path)
        if not parts:
            raise FSError('cannot modify root')
        return self.walk(parts[:-1]), parts[-1]

    def add_entry(self, parent, name, child):
        for entry, _, pos in self.entries(parent):
            if not entry:
                break
        else:
            kind, size, blocks, _ = self.inode(parent)
            if len(blocks) == 10:
                raise FSError('directory full')
            b = self.allocate(2)
            blocks.append(b)
            self.put_inode(parent, kind, size, blocks)
            pos = b*B
        struct.pack_into('<28sI', self.disk, pos, name, child)

    def release_blocks(self, n):
        _, _, blocks, indirect = self.inode(n)
        for b in blocks + ([indirect] if indirect else []):
            self.bit(2, b, False)

    @atomic
    def mkdir(self, path):
        parent, name = self.parent(path)
        n, _ = self.lookup(parent, name)
        if n is not None:
            raise FSError('exists')
        n = self.allocate(1)
        self.put_inode(n, 2, 0, [self.allocate(2)])
        self.add_entry(parent, name, n)

    @atomic
    def write(self, path, data):
        if isinstance(data, str):
            data = data.encode()
        if len(data) > MAX:
            raise FSError('file too large')
        parent, name = self.parent(path)
        n, _ = self.lookup(parent, name)
        new = n is None
        if new:
            n = self.allocate(1)
        else:
            if self.inode(n)[0] != 1:
                raise FSError('not a file')
            self.release_blocks(n)
        blocks = []
        for start in range(0, len(data), B):
            b = self.allocate(2)
            blocks.append(b)
            chunk = data[start:start+B]
            self.disk[b*B:b*B+len(chunk)] = chunk
        indirect = 0
        if len(blocks) > 10:
            indirect = self.allocate(2)
            pointers = (blocks[10:] + [0]*64)[:64]
            struct.pack_into('<64I', self.disk, indirect*B, *pointers)
        self.put_inode(n, 1, len(data), blocks, indirect)
        if new:
            self.add_entry(parent, name, n)

    def read(self, path):
        kind, size, blocks, _ = self.inode(self.walk(self.parts(path)))
        if kind != 1:
            raise FSError('not a file')
        return b''.join(self.disk[b*B:(b+1)*B] for b in blocks)[:size]

    @atomic
    def rm(self, path):
        parent, name = self.parent(path)
        n, pos = self.lookup(parent, name)
        if n is None:
            raise FSError('not found')
        if self.inode(n)[0] == 2 and any(e for e, _, _ in self.entries(n)):
            raise FSError('directory not empty')
        self.release_blocks(n)
        self.bit(1, n, False)
        self.disk[3*B+n*64:3*B+(n+1)*64] = bytes(64)
        self.disk[pos:pos+32] = bytes(32)

    def ls(self, path):
        result = []
        for name, n, _ in self.entries(self.walk(self.parts(path))):
            if name:
                kind, size, _, _ = self.inode(n)
                result.append((name.decode() + ('/' if kind == 2 else ''), size))
        return result

    def stat(self, path):
        n = self.walk(self.parts(path))
        kind, size, blocks, indirect = self.inode(n)
        return {'inode': n, 'type': 'file' if kind == 1 else 'directory',
                'size': size, 'blocks': blocks, 'indirect': indirect,
                'total_blocks': len(blocks) + bool(indirect)}

    def fsstat(self):
        used = [n for n in range(I) if self.bit(1, n)]
        blocks = sum(self.bit(2, b) for b in range(START, N))
        files = sum(self.inode(n)[0] == 1 for n in used)
        return {'inodes_used': len(used), 'inodes_free': I-len(used),
                'blocks_used': blocks, 'blocks_free': N-START-blocks,
                'files': files, 'dirs': len(used)-files}

    def check(self):
        assert struct.unpack_from('<7I', self.disk) == SUPER
        used = {n for n in range(I) if self.bit(1, n)}
        assert 0 in used and self.inode(0)[0] == 2
        blocks = set(range(START))
        for n in used:
            kind, size, data, indirect = self.inode(n)
            assert kind in (1, 2)
            if kind == 1:
                assert len(data) == (size+B-1)//B
                assert bool(indirect) == (len(data) > 10)
            else:
                assert data and not indirect
            for b in data + ([indirect] if indirect else []):
                assert START <= b < N and b not in blocks
                blocks.add(b)
        assert blocks == {b for b in range(N) if self.bit(2, b)}
        seen = {0}
        pending = [0]
        while pending:
            names = set()
            for name, child, _ in self.entries(pending.pop()):
                if name:
                    assert name not in names and child in used and child not in seen
                    names.add(name)
                    seen.add(child)
                    if self.inode(child)[0] == 2:
                        pending.append(child)
        assert seen == used
        return True

    def save(self, image_path):
        Path(image_path).write_bytes(self.disk)

    def load(self, image_path):
        data = Path(image_path).read_bytes()
        if len(data) != B*N:
            raise FSError('invalid image size')
        before = self.disk
        self.disk = bytearray(data)
        try:
            self.check()
        except (AssertionError, struct.error):
            self.disk = before
            raise FSError('invalid disk image')


def main():
    image = 'disk.img'
    try:
        fs = ToyFS(image)
    except (FSError, OSError) as e:
        print('Error:', e, '- rename or remove the image to reformat.')
        return
    while True:
        try:
            words = input('fs> ').split(maxsplit=2)
            if not words:
                continue
            cmd = words[0]
            if cmd == 'exit' and len(words) == 1:
                break
            elif cmd in ('mkdir', 'rm') and len(words) == 2:
                getattr(fs, cmd)(words[1])
            elif cmd == 'write' and len(words) in (2, 3):
                fs.write(words[1], words[2] if len(words) == 3 else '')
            elif cmd == 'cat' and len(words) == 2:
                print(fs.read(words[1]).decode(errors='replace'))
            elif cmd == 'ls' and len(words) == 2:
                for name, size in fs.ls(words[1]):
                    print(name, size)
            elif cmd == 'stat' and len(words) == 2:
                print(fs.stat(words[1]))
            elif cmd == 'fsstat' and len(words) == 1:
                print(fs.fsstat())
            elif cmd in ('save', 'load') and len(words) == 1:
                getattr(fs, cmd)(image)
            else:
                print('Error: invalid command')
        except (FSError, OSError) as e:
            print('Error:', e)
        except (EOFError, KeyboardInterrupt):
            break
    try:
        fs.save(image)
    except OSError as e:
        print('Error saving:', e)


if __name__ == '__main__':
    main()
