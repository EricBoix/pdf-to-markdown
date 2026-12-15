import re


class FontName:
    """The name of a font as the pdf gives it ("/ABCDEF+MinionPro-It")."""

    # The name of a font subset starts with six capital letters and a plus sign.
    SUBSET_PREFIX = re.compile(r"^/?(?:[A-Z]{6}\+)?")

    @classmethod
    def base(cls, font_name: str | None) -> str:
        """The name of a font without its leading slash and its subset prefix."""
        return cls.SUBSET_PREFIX.sub("", font_name or "")
