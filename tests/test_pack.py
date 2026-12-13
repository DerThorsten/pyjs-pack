"""Filters and archives (pyjs_pack.pack): no browser, no network."""

import tarfile

from pyjs_pack.pack import LOCAL_EXCLUDE, PACKAGE_EXCLUDE, files, pack_directory


def tree(root, paths):
    for path in paths:
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(path)
    return root


def names(root, exclude):
    return [name for _, name in files(root, exclude)]


def test_local_exclude(tmp_path):
    root = tree(tmp_path, ["main.py", ".git/config", ".env", "__pycache__/main.pyc", "pkg/mod.py", "pkg/mod.pyc"])
    assert names(root, LOCAL_EXCLUDE) == ["main.py", "pkg/mod.py"]


def test_gitignore_syntax(tmp_path):
    root = tree(tmp_path, ["main.py", "README.md", "docs/a.md", "tests/test_a.py", "pkg/tests/data.txt", "art/a.psd"])
    assert names(root, ["tests/", "*.md"]) == ["art/a.psd", "main.py"]
    assert names(root, ["/tests/"]) == ["README.md", "art/a.psd", "docs/a.md", "main.py", "pkg/tests/data.txt"]
    # `!` takes back
    assert names(root, ["*.md", "!README.md"]) == ["README.md", "art/a.psd", "main.py", "pkg/tests/data.txt",
                                                   "tests/test_a.py"]


def test_package_exclude(tmp_path):
    root = tree(tmp_path, [
        "info/index.json", "include/python.h", "lib/libfoo.a", "lib/libfoo.so",
        "lib/python3.14/os.py", "lib/python3.14/test/test_os.py", "lib/python3.14/idlelib/idle.py",
        "lib/python3.14/site-packages/numpy/__init__.py", "lib/python3.14/site-packages/numpy/tests/test_a.py",
        "lib/python3.14/site-packages/numpy/info/x.py",  # (only the top level info/ is conda's)
        "site-packages/six.py", "python-scripts/tool.py",
    ])
    assert names(root, PACKAGE_EXCLUDE) == [
        "lib/libfoo.so", "lib/python3.14/os.py", "lib/python3.14/site-packages/numpy/__init__.py",
        "lib/python3.14/site-packages/numpy/info/x.py", "site-packages/six.py",
    ]


def test_pack_directory(tmp_path):
    root = tree(tmp_path / "app", ["main.py", "data/a.txt", ".hidden", "notes.md"])
    (tmp_path / "out").mkdir()
    name = pack_directory(root, ["*.md"], tmp_path / "out", "app")
    with tarfile.open(tmp_path / "out" / name) as tar:
        assert tar.getnames() == ["data/a.txt", "main.py"]
        assert all(member.mtime == 0 for member in tar.getmembers())
    # the same content: the same name
    (tmp_path / "again").mkdir()
    assert pack_directory(root, ["*.md"], tmp_path / "again", "app") == name
