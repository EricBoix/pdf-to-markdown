"""The install of pdf-to-markdown downloads the sentence tokenizer data of NLTK.

pdf-to-markdown cuts the paragraphs into sentences with the english tokenizer of
NLTK (the resource punkt_tab). The data is not shipped with the package: the NLTK
project lists it without a license (nltk_data, LICENSE-OVERVIEW.md). It is
downloaded from the official NLTK source when a wheel is built, i.e. at each
install from source (git or path), into the folder of the package where
TokenizerData looks for it. An editable install builds no wheel: see TokenizerData.

Standard library only: the build environment holds neither nltk nor the package.
"""

import hashlib
import io
import zipfile
from pathlib import Path
from urllib.request import urlopen

from setuptools import setup
from setuptools.command.build_py import build_py


class TokenizerDataDownload:
    """The english sentence tokenizer data, as the official NLTK source serves it."""

    URL = (
        "https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/"
        "tokenizers/punkt_tab.zip"
    )
    # The sha256 that the index of nltk_data gives for the archive: the data is the
    # same on every machine
    SHA256 = "e57f64187974277726a3417ca6f181ec5403676c717672eef6a748a7b20e0106"
    ENGLISH_FOLDER = "punkt_tab/english/"
    TIMEOUT_SECONDS = 60

    @classmethod
    def install_into(cls, tokenizers_folder: Path) -> None:
        """Download the archive, check it, extract the english tokenizer.

        A failure stops the install: the converter would be installed without the
        data it needs to cut a paragraph into sentences.
        """
        try:
            with urlopen(cls.URL, timeout=cls.TIMEOUT_SECONDS) as response:
                archive_bytes = response.read()
        except OSError as error:
            raise RuntimeError(
                f"pdf-to-markdown cannot be installed: the sentence tokenizer data "
                f"of NLTK (punkt_tab) cannot be downloaded from {cls.URL} "
                f"({error}). The install needs network access to that address."
            ) from error
        if hashlib.sha256(archive_bytes).hexdigest() != cls.SHA256:
            raise RuntimeError(
                f"pdf-to-markdown cannot be installed: the archive downloaded from "
                f"{cls.URL} is not the expected one (sha256 {cls.SHA256})."
            )
        with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
            for member in archive.namelist():
                if member.startswith(cls.ENGLISH_FOLDER) and not member.endswith("/"):
                    archive.extract(member, tokenizers_folder)


class BuildPyWithTokenizerData(build_py):
    def run(self) -> None:
        super().run()
        # An editable install links the source tree and carries no built data:
        # nothing to download for it
        if self.editable_mode:
            return
        # Same folder as TokenizerData.INSTALLED_DATA_ROOT
        TokenizerDataDownload.install_into(
            Path(self.build_lib) / "pdf_to_markdown" / "nltk_data" / "tokenizers"
        )


setup(cmdclass={"build_py": BuildPyWithTokenizerData})
