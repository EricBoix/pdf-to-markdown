"""The environment variable is the default profile of a document written without
being told one (see OutputProfile): the one place that reads it."""

from pdf_to_markdown import DebugComments, MarkdownWriter, OutputProfile

MD026_GUARD = "<!-- markdownlint-disable-line MD026 -->"


class TestDebugComments:
    def test_off_by_default(self, monkeypatch):
        monkeypatch.delenv(DebugComments.ENV_VAR, raising=False)
        assert not DebugComments.enabled()
        assert OutputProfile.default() is OutputProfile.CLEAN

    def test_on_with_the_environment_variable(self, monkeypatch):
        monkeypatch.setenv(DebugComments.ENV_VAR, "1")
        assert DebugComments.enabled()
        assert OutputProfile.default() is OutputProfile.ANNOTATED

    def test_a_comment_of_a_converter_follows_the_variable(self, monkeypatch):
        monkeypatch.delenv(DebugComments.ENV_VAR, raising=False)
        assert DebugComments.only_if_enabled("<!-- a -->") == ""
        monkeypatch.setenv(DebugComments.ENV_VAR, "1")
        assert DebugComments.only_if_enabled("<!-- a -->") == "<!-- a -->"

    def test_any_other_value_is_off(self, monkeypatch):
        monkeypatch.setenv(DebugComments.ENV_VAR, "0")
        assert not DebugComments.enabled()
        assert OutputProfile.default() is OutputProfile.CLEAN


class TestTheGuard:
    def test_markdownlint_guard(self):
        # (a question mark is not among the punctuation that MD026 rejects)
        assert MarkdownWriter.get_header_line("What?", 2) == "## What?"
        assert MarkdownWriter.get_header_line("Stop.", 2) == "## Stop." + MD026_GUARD

    def test_only_the_annotated_markdown_keeps_it(self):
        line = MarkdownWriter.get_header_line("Stop.", 2)
        assert OutputProfile.ANNOTATED.strip(line) == line
        for profile in (OutputProfile.CLEAN, OutputProfile.MARKERS):
            assert profile.strip(line) == "## Stop."
