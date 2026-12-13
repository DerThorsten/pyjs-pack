"""The options of a project (pyjs_pack.config): no browser, no network."""

import pytest

from pyjs_pack.config import PRE_MAIN, load


def project(tmp_path, options, files=("app/main.py",)):
    (tmp_path / "pyproject.toml").write_text(f'[project]\nname = "demo"\n\n[tool.pyjs-pack]\n{options}')
    for file in files:
        (tmp_path / file).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / file).write_text("")
    return tmp_path


def test_defaults(tmp_path):
    config = load(project(tmp_path, 'appdir = "app"'))
    assert config["appdir"] == tmp_path / "app"
    assert config["outdir"] == tmp_path / "deployment"
    assert config["main"] == "main.py"
    assert config["wasm-type"] == "wasm32"
    assert config["repack"] == "all"
    assert config["pre-main"] is None
    assert config["page"]["title"] == "demo"  # project.name
    assert config["page"]["canvas"] == "resize"


def test_overrides(tmp_path):
    config = load(project(tmp_path, 'appdir = "app"\nwasm-type = "wasm32"'),
                  outdir=str(tmp_path / "elsewhere"), wasm_type="wasm64", channels=["https://example.org/first"])
    assert config["outdir"] == tmp_path / "elsewhere"
    assert config["wasm-type"] == "wasm64"
    assert config["channels"][0] == "https://example.org/first"
    assert len(config["channels"]) == 3


def test_main_of_another_name(tmp_path):
    config = load(project(tmp_path, 'appdir = "app"\nmain = "game.py"', files=["app/game.py"]))
    assert config["main"] == "game.py"
    with pytest.raises(SystemExit, match="no main.py"):
        load(project(tmp_path, 'appdir = "app"', files=["app/game.py"]))


def test_pre_main(tmp_path):
    assert load(project(tmp_path, 'appdir = "app"\npre-main = "kivy"'))["pre-main"] == PRE_MAIN / "kivy.py"
    own = load(project(tmp_path, 'appdir = "app"\npre-main = "web/setup.py"', files=["app/main.py", "web/setup.py"]))
    assert own["pre-main"] == tmp_path / "web/setup.py"
    with pytest.raises(SystemExit, match="pre-main"):
        load(project(tmp_path, 'appdir = "app"\npre-main = "nothing"'))


def test_entries(tmp_path):
    options = 'appdir = "app"\n[[tool.pyjs-pack.dirs]]\npath = "data"\nmount = "/data"\n'
    config = load(project(tmp_path, options, files=["app/main.py", "data/a.txt"]))
    assert config["dirs"] == [{"path": tmp_path / "data", "mount": "/data", "exclude": []}]
    with pytest.raises(SystemExit, match="needs mount"):
        load(project(tmp_path, 'appdir = "app"\n[[tool.pyjs-pack.dirs]]\npath = "data"\n'))


@pytest.mark.parametrize("options, message", [
    ("", "appdir is required"),
    ('appdir = "app"\nprofile = "kivy"', "unknown option profile"),
    ('appdir = "app"\n[tool.pyjs-pack.page]\ncolour = "red"', "unknown option colour"),
    ('appdir = "app"\nrepack = "some"', "repack is 'some'"),
    ('appdir = "nowhere"', "no directory"),
])
def test_errors(tmp_path, options, message):
    with pytest.raises(SystemExit, match=message):
        load(project(tmp_path, options))


def test_page_dir(tmp_path):
    files = ["app/main.py", "web/index.html"]
    config = load(project(tmp_path, 'appdir = "app"\n[tool.pyjs-pack.page]\ndir = "web"\ncanvas = "fit"', files))
    assert config["page"]["dir"] == tmp_path / "web"
    # the options of the default page cannot be used with a page of its own
    with pytest.raises(SystemExit, match="title cannot be used with dir"):
        load(project(tmp_path, 'appdir = "app"\n[tool.pyjs-pack.page]\ndir = "web"\ntitle = "x"', files))
