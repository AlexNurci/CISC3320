from toyfs import ToyFS, FSError
from tempfile import TemporaryDirectory
from pathlib import Path


def counts(fs, i, b, f, d):
    s = fs.fsstat()
    assert (s['inodes_used'], s['blocks_used'], s['files'], s['dirs']) == (i, b, f, d)
    assert fs.check()
    print(s)


def fails(fs, action, message):
    before = bytes(fs.disk)
    try:
        action()
    except FSError as e:
        assert str(e) == message
        print('Expected error:', e)
    else:
        raise AssertionError('expected failure')
    assert bytes(fs.disk) == before
    assert fs.check()


fs = ToyFS()
counts(fs, 1, 1, 0, 1)
fs.mkdir('/docs')
fs.write('/docs/a.txt', b'hello')
fs.write('/notes.txt', b'x'*600)
counts(fs, 4, 6, 2, 2)
assert fs.stat('/notes.txt')['blocks'] == [22, 23, 24]
assert fs.read('/docs/a.txt') == b'hello'
assert fs.ls('/') == [('docs/', 0), ('notes.txt', 600)]
print(fs.stat('/notes.txt'))
fails(fs, lambda: fs.mkdir('/docs'), 'exists')
fails(fs, lambda: fs.rm('/docs'), 'directory not empty')
fails(fs, lambda: fs.read('/nope'), 'not found')
fails(fs, lambda: fs.mkdir('/notes.txt/x'), 'not a directory')
fails(fs, lambda: fs.mkdir('/missing/x'), 'not found')
fs.rm('/docs/a.txt')
counts(fs, 3, 5, 1, 2)
fs.write('/big.bin', b'y'*3000)
counts(fs, 4, 18, 2, 2)
assert fs.stat('/big.bin')['inode'] == 2
assert fs.stat('/big.bin')['total_blocks'] == 13
assert fs.stat('/big.bin')['blocks'][0] == 21

with TemporaryDirectory() as tmp:
    image = Path(tmp)/'disk.img'
    fs.save(image)
    other = ToyFS(image)
    assert other.disk == fs.disk
    assert other.fsstat() == fs.fsstat()
    assert other.read('/notes.txt') == b'x'*600
    assert other.read('/big.bin') == b'y'*3000
    assert other.check()
    bad = Path(tmp)/'bad.img'
    bad.write_bytes(b'bad')
    fails(other, lambda: other.load(bad), 'invalid image size')
print('Persistence passed')

fs = ToyFS()
for size, blocks in [(0, 0), (256, 1), (257, 2), (2560, 10),
                     (2561, 12), (18944, 75)]:
    fs.write('/test', b'a'*size)
    assert fs.stat('/test')['total_blocks'] == blocks
    assert fs.read('/test') == b'a'*size
    counts(fs, 2, blocks+1, 1, 1)
fails(fs, lambda: fs.write('/test', b'a'*18945), 'file too large')
fs.rm('/test')
counts(fs, 1, 1, 0, 1)

for i in range(5):
    fs.write('/reuse', b'a'*3000)
    assert fs.check()
    fs.rm('/reuse')
    counts(fs, 1, 1, 0, 1)

fs = ToyFS()
for i in range(9):
    fs.write('/f'+str(i), b'x')
    assert fs.check()
counts(fs, 10, 11, 9, 1)
assert fs.stat('/')['total_blocks'] == 2

for i in range(9, 63):
    fs.write('/f'+str(i), b'')
    assert fs.check()
fails(fs, lambda: fs.write('/extra', b''), 'no free inodes')

fs = ToyFS()
for i in range(3):
    fs.write('/big'+str(i), b'x'*18944)
    assert fs.check()
fails(fs, lambda: fs.write('/full', b'x'*18944), 'disk full')
fails(fs, lambda: fs.write('/big0', b'x'*18945), 'file too large')
fs.write('/small', b'x')
assert fs.check()
fails(fs, lambda: fs.write('/small', b'x'*18944), 'disk full')
fs.rm('/big0')
fs.write('/full', b'x'*18944)
assert fs.check()

fs = ToyFS()
fs.mkdir('/empty')
assert fs.check()
fs.rm('/empty')
counts(fs, 1, 1, 0, 1)
fs.mkdir('/a')
fs.write('/a/x', b'x'*300)
fs.write('/y', b'y'*2600)
counts(fs, 4, 16, 2, 2)
assert fs.stat('/y')['blocks'] == list(range(23, 34))
assert fs.stat('/y')['indirect'] == 34
assert fs.read('//a/x/') == b'x'*300

print('All file system tests passed.')
