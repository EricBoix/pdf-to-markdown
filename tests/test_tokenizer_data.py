"""The sentence tokenizer data of NLTK is checked, never downloaded when the
package runs (the install brings it, see setup.py)."""

import os
import shutil
from pathlib import Path

import nltk
import pytest
from nltk.tokenize.punkt import PunktTokenizer

from pdf_to_markdown import ConverterError, TokenizerData

DATA_FOLDER_OF_ENGLISH = "tokenizers/punkt_tab/english"


@pytest.fixture
def nltk_without_data(monkeypatch, tmp_path):
    """NLTK that finds no data, and an install that brought none."""
    monkeypatch.setattr(nltk.data, "path", [])
    monkeypatch.setattr(TokenizerData, "INSTALLED_DATA_ROOT", tmp_path / "nltk_data")
    return tmp_path / "nltk_data"


class TestRequire:
    def test_the_data_of_a_language_is_found_where_nltk_looks(self):
        TokenizerData.require("english")

    def test_missing_data_is_refused_naming_the_language_and_the_way_to_get_it(
        self, nltk_without_data
    ):
        with pytest.raises(ConverterError, match="'english'") as raised:
            TokenizerData.require("english")
        assert "nltk.downloader punkt_tab" in str(raised.value)

    def test_the_data_that_the_install_brought_is_found(self, nltk_without_data):
        (nltk_without_data / DATA_FOLDER_OF_ENGLISH).mkdir(parents=True)
        TokenizerData.require("english")

    def test_the_data_that_the_install_brought_is_declared_once(
        self, nltk_without_data
    ):
        (nltk_without_data / DATA_FOLDER_OF_ENGLISH).mkdir(parents=True)
        TokenizerData.require("english")
        TokenizerData.require("english")
        assert nltk.data.path == [str(nltk_without_data)]

    def test_a_folder_that_the_install_did_not_make_is_not_declared(
        self, nltk_without_data
    ):
        with pytest.raises(ConverterError):
            TokenizerData.require("english")
        assert nltk.data.path == []

    def test_the_data_of_the_user_comes_before_the_one_of_the_install(
        self, monkeypatch, nltk_without_data, tmp_path
    ):
        user_data_root = tmp_path / "user_nltk_data"
        (nltk_without_data / DATA_FOLDER_OF_ENGLISH).mkdir(parents=True)
        monkeypatch.setattr(nltk.data, "path", [str(user_data_root)])
        TokenizerData.require("english")
        assert nltk.data.path == [str(user_data_root), str(nltk_without_data)]


class TestLinkedFiles:
    """uv installs the files of a wheel as hard links to its cache (its default on
    Linux), and NLTK refuses to load a file that has several of them."""

    @pytest.fixture
    def real_english(self):
        """The english data of the user, found before NLTK is made blind."""
        return Path(str(nltk.data.find(DATA_FOLDER_OF_ENGLISH)))

    @pytest.fixture
    def linked_installed_data(self, real_english, nltk_without_data, tmp_path):
        installed_english = nltk_without_data / DATA_FOLDER_OF_ENGLISH
        shutil.copytree(real_english, installed_english)
        other_links = tmp_path / "uv_cache"
        other_links.mkdir()
        for installed_file in installed_english.iterdir():
            os.link(installed_file, other_links / installed_file.name)
        return nltk_without_data

    def test_nltk_refuses_the_linked_files_themselves(self, linked_installed_data):
        nltk.data.path.append(str(linked_installed_data))
        with pytest.raises(PermissionError, match="multiply-linked"):
            PunktTokenizer("english")

    def test_a_copy_of_the_linked_files_is_loaded_instead(self, linked_installed_data):
        TokenizerData.require("english")
        assert nltk.data.path != [str(linked_installed_data)]
        sentences = PunktTokenizer("english").tokenize("Hello Mr. Smith. Bye now.")
        assert sentences == ["Hello Mr. Smith.", "Bye now."]

    def test_the_copy_is_made_once(self, linked_installed_data):
        TokenizerData.require("english")
        TokenizerData.require("english")
        assert len(nltk.data.path) == 1

    def test_files_with_a_single_link_are_used_as_they_are(self, nltk_without_data):
        (nltk_without_data / DATA_FOLDER_OF_ENGLISH).mkdir(parents=True)
        (nltk_without_data / DATA_FOLDER_OF_ENGLISH / "collocations.tab").write_text("")
        TokenizerData.require("english")
        assert nltk.data.path == [str(nltk_without_data)]
