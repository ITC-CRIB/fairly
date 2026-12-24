import os
import shutil
import zipfile

import pytest

import fairly
from fairly.dataset.remote import RemoteDataset
from fairly.file.local import LocalFile
from fairly.file.remote import RemoteFile
from fairly.metadata import Metadata


class DummyClient:
    """Offline client that serves the files of a local directory."""

    client_id = "dummy"
    repository_id = None

    def __init__(self, source):
        self.source = source

    def get_dataset_id(self, id, **kwargs):
        return {"id": id}

    def get_details(self, id):
        return {"title": "Title"}

    def get_metadata(self, id):
        return Metadata(title="Title")

    def get_files(self, id):
        return [
            RemoteFile(url="dummy", path=path.relative_to(self.source).as_posix())
            for path in sorted(self.source.rglob("*")) if path.is_file()
        ]

    def download_file(self, file, path, notify=None):
        fullpath = os.path.join(path, file.path)
        os.makedirs(os.path.dirname(fullpath), exist_ok=True)
        shutil.copy(self.source / file.path, fullpath)
        return LocalFile(fullpath, basepath=path)


def create_zip(path, items):
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        for name, content in items.items():
            archive.writestr(name, content)


@pytest.mark.parametrize("folder", ["", "organization", "organization/dataset"])
def test_store_extracts_archive_in_place(folder, tmp_path):
    """Archives are extracted into the folder they are stored in."""
    source = tmp_path / "source"
    create_zip(source / folder / "data.zip", {"a.txt": "a", "sub/b.txt": "b"})

    target = tmp_path / "target"
    RemoteDataset(DummyClient(source), "1").store(str(target), extract=True)

    assert (target / folder / "a.txt").read_text() == "a"
    assert (target / folder / "sub" / "b.txt").read_text() == "b"
    assert not (target / folder / "data.zip").exists()

    # Extracted files must be part of the local dataset
    files = {path.replace(os.sep, "/") for path in fairly.dataset(str(target)).files}
    prefix = f"{folder}/" if folder else ""
    assert files == {f"{prefix}a.txt", f"{prefix}sub/b.txt"}


def test_store_extracts_nested_archive_in_folder(tmp_path):
    """An archive that only holds another archive is extracted fully."""
    source = tmp_path / "source"
    create_zip(tmp_path / "inner.zip", {"a.txt": "a"})
    create_zip(
        source / "organization" / "data.zip",
        {"inner.zip": (tmp_path / "inner.zip").read_bytes()}
    )

    target = tmp_path / "target"
    RemoteDataset(DummyClient(source), "1").store(str(target), extract=True)

    assert [path.name for path in (target / "organization").iterdir()] == ["a.txt"]


def test_store_keeps_archives_by_default(tmp_path):
    source = tmp_path / "source"
    create_zip(source / "organization" / "data.zip", {"a.txt": "a"})

    target = tmp_path / "target"
    RemoteDataset(DummyClient(source), "1").store(str(target))

    assert [path.name for path in (target / "organization").iterdir()] == ["data.zip"]
