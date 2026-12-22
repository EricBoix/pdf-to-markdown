import atexit
import shutil
import tempfile
from pathlib import Path

import nltk

from .Errors import ConverterError


class TokenizerData:
    """Where the sentence tokenizer data of NLTK (the resource punkt_tab) comes
    from, and the check that it is there.

    Nothing is ever downloaded when pdf-to-markdown runs: importing the package
    does not reach the network. The data is brought by the install of
    pdf-to-markdown (see setup.py at the root of the repository), which downloads
    the english tokenizer from the official NLTK source into INSTALLED_DATA_ROOT.
    The package does not carry the data itself: the NLTK project lists it as a
    package whose license is unclarified (see
    docs/design_sentence_tokenizer_data.md).

    In a checkout (an editable install) the install downloads nothing: the data
    is then the one NLTK finds in its usual places (e.g. ~/nltk_data, see
    `uv run python -m nltk.downloader punkt_tab`).

    Trap: NLTK (pathsec) refuses to load a data file that has several hard links,
    and uv installs the files of a wheel as hard links to its cache (its default
    on Linux, hence in the docker images of the converters). The installed data is
    then copied once, when it is needed, into a private temporary folder that is
    removed at the end of the process, and NLTK is pointed to the copy.
    """

    # Written by setup.py, which cannot import this class (the build environment
    # holds neither nltk nor the package): both name the same folder.
    INSTALLED_DATA_ROOT = Path(__file__).parent / "nltk_data"
    RESOURCE = "tokenizers/punkt_tab"

    # The private copy made of an installed data root that holds linked files,
    # by installed data root
    _private_copies: dict[Path, Path] = {}

    @classmethod
    def require(cls, language: str) -> None:
        """Make the data of the tokenizer of the language findable by NLTK.

        Raises a ConverterError naming the language and telling how to get the
        data when it is not there, instead of the bare LookupError of NLTK on the
        first paragraph.
        """
        cls._declare_installed_data_root()
        try:
            nltk.data.find(f"{cls.RESOURCE}/{language}")
        except LookupError as lookup_error:
            raise ConverterError(
                f"NLTK has no sentence tokenizer data for the language "
                f"{language!r} (for a book: class attribute language of its "
                f"structural information). The install of pdf-to-markdown "
                f"downloads the english one; in a checkout, or for another "
                f"language, run: uv run python -m nltk.downloader punkt_tab"
            ) from lookup_error

    @classmethod
    def _declare_installed_data_root(cls) -> None:
        """Add the data that the install brought to the places NLTK looks into,
        after the usual ones (so that the data of the user stays usable)."""
        if not cls.INSTALLED_DATA_ROOT.is_dir():
            return
        data_root = str(cls._loadable_data_root())
        if data_root not in nltk.data.path:
            nltk.data.path.append(data_root)

    @classmethod
    def _loadable_data_root(cls) -> Path:
        """The installed data root itself, or a private copy of it when NLTK
        would refuse its files (see the trap above)."""
        if not cls._holds_linked_files(cls.INSTALLED_DATA_ROOT):
            return cls.INSTALLED_DATA_ROOT
        if cls.INSTALLED_DATA_ROOT not in cls._private_copies:
            private_root = Path(tempfile.mkdtemp(prefix="pdf_to_markdown_nltk_data_"))
            atexit.register(shutil.rmtree, private_root, ignore_errors=True)
            shutil.copytree(cls.INSTALLED_DATA_ROOT, private_root, dirs_exist_ok=True)
            cls._private_copies[cls.INSTALLED_DATA_ROOT] = private_root
        return cls._private_copies[cls.INSTALLED_DATA_ROOT]

    @staticmethod
    def _holds_linked_files(data_root: Path) -> bool:
        """Whether a file of the folder has several hard links."""
        return any(
            path.is_file() and path.stat().st_nlink > 1 for path in data_root.rglob("*")
        )
