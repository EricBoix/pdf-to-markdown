class ReferenceDisagreement(ValueError):
    """The references that an annotated markdown carries (see ReferenceComment) are
    not those that the one numbering (see Numbering) gives to the document that is
    read from it.

    The references that the file carries are the valid ones (the converter wrote
    them): that the numbering of the document read from the file does not give
    them back means that the reader does not read the structure of the file as
    the converter built it.
    """

    # How many of the differences the message tells
    SHOWN = 5

    def __init__(self, filepath: str, differences: list[tuple[str, str, str]]) -> None:
        """:param differences: for each element, the reference that the file
        wrote, the one that the numbering gave, and the beginning of the text."""
        self.filepath = filepath
        self.differences = differences
        shown = "; ".join(
            f"written {written}, numbered {numbered} ({text!r})"
            for written, numbered, text in differences[: self.SHOWN]
        )
        more = (
            f" (and {len(differences) - self.SHOWN} more)"
            if len(differences) > self.SHOWN
            else ""
        )
        super().__init__(
            f"{filepath}: {len(differences)} reference(s) written in the file differ "
            f"from the numbering of the document read from it: {shown}{more}"
        )
