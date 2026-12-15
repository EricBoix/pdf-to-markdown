"""The geometry declaration of a book: whole numbers only, a default and the
overrides of the pages (see docs/design_exact_geometry.md)."""

import pytest

from pdf_to_markdown import (
    ConverterError,
    GeometryDeclaration,
    GeometryDeclarations,
    StructuralInfoBase,
)

MCTB2_DECLARATION = GeometryDeclaration(
    baseline_tolerance=3,
    raised_mark_sizes_in_tenths=frozenset({58}),
    raised_mark_maximum_offset=4,
    initial_sizes_in_tenths=frozenset({286}),
)


class TestGeometryDeclaration:
    def test_a_book_that_declares_nothing_gets_a_tolerance_and_no_size(self):
        declaration = GeometryDeclaration()
        assert declaration.baseline_tolerance == 3
        assert declaration.raised_mark_sizes_in_tenths == frozenset()
        assert declaration.raised_mark_maximum_offset == 0
        assert declaration.initial_sizes_in_tenths == frozenset()

    def test_the_declaration_of_mctb2(self):
        assert MCTB2_DECLARATION.raised_mark_sizes_in_tenths == frozenset({58})

    @pytest.mark.parametrize(
        "field, value",
        [
            ("baseline_tolerance", 3.0),
            ("baseline_tolerance", 2.5),
            ("baseline_tolerance", True),
            ("baseline_tolerance", "3"),
            ("baseline_tolerance", -1),
            ("raised_mark_maximum_offset", 4.5),
            ("raised_mark_maximum_offset", -1),
        ],
    )
    def test_a_length_is_a_whole_number_of_points(self, field, value):
        with pytest.raises(ConverterError, match=field):
            GeometryDeclaration(
                raised_mark_sizes_in_tenths=frozenset({58}),
                **{"raised_mark_maximum_offset": 4, field: value},
            )

    @pytest.mark.parametrize(
        "sizes",
        [
            frozenset({5.8}),
            frozenset({58.0}),
            frozenset({0}),
            frozenset({-58}),
            frozenset({True}),
            {58},
            (58,),
            [58],
        ],
    )
    def test_a_size_is_a_frozenset_of_whole_numbers_of_tenths(self, sizes):
        with pytest.raises(ConverterError, match="initial_sizes_in_tenths"):
            GeometryDeclaration(initial_sizes_in_tenths=sizes)
        with pytest.raises(ConverterError, match="raised_mark_sizes_in_tenths"):
            GeometryDeclaration(
                raised_mark_sizes_in_tenths=sizes, raised_mark_maximum_offset=4
            )

    def test_the_error_points_at_the_design_note(self):
        with pytest.raises(ConverterError, match="design_exact_geometry"):
            GeometryDeclaration(baseline_tolerance=3.5)

    def test_raised_marks_need_a_maximum_offset(self):
        with pytest.raises(ConverterError, match="raised_mark_maximum_offset"):
            GeometryDeclaration(raised_mark_sizes_in_tenths=frozenset({58}))

    def test_a_size_is_either_a_raised_mark_or_an_initial(self):
        with pytest.raises(ConverterError, match="both as raised marks and as"):
            GeometryDeclaration(
                raised_mark_sizes_in_tenths=frozenset({58, 286}),
                raised_mark_maximum_offset=4,
                initial_sizes_in_tenths=frozenset({286}),
            )


class TestOverriddenBy:
    def test_the_fields_named_change_and_the_others_are_inherited(self):
        overridden = MCTB2_DECLARATION.overridden_by(
            {"initial_sizes_in_tenths": frozenset({531})}
        )
        assert overridden.initial_sizes_in_tenths == frozenset({531})
        assert overridden.raised_mark_sizes_in_tenths == frozenset({58})
        assert overridden.raised_mark_maximum_offset == 4
        assert overridden.baseline_tolerance == 3

    def test_the_default_is_left_as_it_was(self):
        MCTB2_DECLARATION.overridden_by({"baseline_tolerance": 5})
        assert MCTB2_DECLARATION.baseline_tolerance == 3

    def test_an_unknown_field_is_refused(self):
        with pytest.raises(ConverterError, match="unknown field"):
            MCTB2_DECLARATION.overridden_by({"baseline_tolerence": 5})

    def test_an_override_is_checked_with_what_it_inherits(self):
        # the inherited offset serves the raised marks of the override
        overridden = MCTB2_DECLARATION.overridden_by(
            {"raised_mark_sizes_in_tenths": frozenset({90})}
        )
        assert overridden.raised_mark_sizes_in_tenths == frozenset({90})
        # but a default with no offset cannot take raised marks from an override
        with pytest.raises(ConverterError, match="raised_mark_maximum_offset"):
            GeometryDeclaration().overridden_by(
                {"raised_mark_sizes_in_tenths": frozenset({90})}
            )

    def test_an_override_is_a_whole_number_too(self):
        with pytest.raises(ConverterError, match="baseline_tolerance"):
            MCTB2_DECLARATION.overridden_by({"baseline_tolerance": 2.5})


class TestGeometryDeclarations:
    def test_a_page_without_override_gets_the_default(self):
        declarations = GeometryDeclarations(MCTB2_DECLARATION, {})
        assert declarations.for_page(0) is MCTB2_DECLARATION
        assert declarations.for_page(500) is MCTB2_DECLARATION

    def test_a_page_override(self):
        declarations = GeometryDeclarations(
            MCTB2_DECLARATION, {9: {"baseline_tolerance": 5}}
        )
        assert declarations.for_page(9).baseline_tolerance == 5
        assert declarations.for_page(9).raised_mark_sizes_in_tenths == frozenset({58})
        assert declarations.for_page(8) is MCTB2_DECLARATION
        assert declarations.for_page(10) is MCTB2_DECLARATION

    def test_a_range_of_pages_override(self):
        declarations = GeometryDeclarations(
            MCTB2_DECLARATION,
            {range(300, 400): {"raised_mark_sizes_in_tenths": frozenset()}},
        )
        assert declarations.for_page(299) is MCTB2_DECLARATION
        assert declarations.for_page(300).raised_mark_sizes_in_tenths == frozenset()
        assert declarations.for_page(399).raised_mark_sizes_in_tenths == frozenset()
        assert declarations.for_page(400) is MCTB2_DECLARATION

    def test_two_overrides_may_not_cover_the_same_page(self):
        with pytest.raises(ConverterError, match="cover the same page"):
            GeometryDeclarations(
                MCTB2_DECLARATION,
                {
                    range(300, 400): {"baseline_tolerance": 4},
                    350: {"baseline_tolerance": 5},
                },
            )

    def test_neighbouring_overrides_are_no_overlap(self):
        declarations = GeometryDeclarations(
            MCTB2_DECLARATION,
            {
                range(300, 400): {"baseline_tolerance": 4},
                400: {"baseline_tolerance": 5},
            },
        )
        assert declarations.for_page(399).baseline_tolerance == 4
        assert declarations.for_page(400).baseline_tolerance == 5

    @pytest.mark.parametrize(
        "key",
        [-1, True, "9", 9.0, range(5, 5), range(10, 5), range(0, 10, 2), range(-1, 3)],
    )
    def test_a_key_is_a_page_number_or_a_range_of_page_numbers(self, key):
        with pytest.raises(ConverterError, match="keyed by a page number"):
            GeometryDeclarations(MCTB2_DECLARATION, {key: {"baseline_tolerance": 4}})

    def test_the_default_is_a_geometry_declaration(self):
        with pytest.raises(ConverterError, match="GeometryDeclaration"):
            GeometryDeclarations({"baseline_tolerance": 3}, {})

    def test_a_wrong_override_fails_at_the_declaration(self):
        with pytest.raises(ConverterError, match="baseline_tolerance"):
            GeometryDeclarations(MCTB2_DECLARATION, {9: {"baseline_tolerance": 4.5}})


class _Declaring(StructuralInfoBase):
    pages_info = {}
    total_page_number = 1
    geometry = MCTB2_DECLARATION
    geometry_overrides = {range(300, 400): {"raised_mark_sizes_in_tenths": frozenset()}}


class _NotDeclaring(StructuralInfoBase):
    pages_info = {}
    total_page_number = 1


class _DeclaringWrongly(_Declaring):
    geometry_overrides = {9: {"baseline_tolerance": 4.5}}


class TestStructuralInfoGeometry:
    def test_a_book_that_declares_nothing_gets_the_default_declaration(self):
        assert _NotDeclaring().geometry_declaration(7) == GeometryDeclaration()

    def test_the_declaration_of_a_page(self):
        structural_info = _Declaring()
        assert structural_info.geometry_declaration(7) is MCTB2_DECLARATION
        assert (
            structural_info.geometry_declaration(310).raised_mark_sizes_in_tenths
            == frozenset()
        )

    def test_a_wrong_declaration_fails_when_the_book_is_built(self):
        with pytest.raises(ConverterError, match="baseline_tolerance"):
            _DeclaringWrongly()


class _KeepingAnObsoleteSizeDeclaration(_NotDeclaring):
    title_fonts = frozenset({("MinionPro-It", 23)})


class _KeepingTheTitleFontsInTenths(_NotDeclaring):
    title_fonts_in_tenths = frozenset({("MinionPro-It", 166)})


class _KeepingAnObsoleteFootnoteSize(_NotDeclaring):
    footnote_reference_sizes = frozenset({15})


class _KeepingTheFootnoteSizesInTenths(_NotDeclaring):
    footnote_reference_sizes_in_tenths = frozenset({108})


class TestObsoleteSizeDeclarations:
    """The sizes of the title fonts and of the footnote references are declared in
    the geometry of the book, as styles: a book that keeps an attribute of the
    kind would silently find nothing."""

    @pytest.mark.parametrize(
        "structural_info_class",
        [_KeepingAnObsoleteSizeDeclaration, _KeepingTheTitleFontsInTenths],
    )
    def test_the_title_fonts_are_refused(self, structural_info_class):
        with pytest.raises(ConverterError, match="GeometryDeclaration.TITLE"):
            structural_info_class()

    @pytest.mark.parametrize(
        "structural_info_class",
        [_KeepingAnObsoleteFootnoteSize, _KeepingTheFootnoteSizesInTenths],
    )
    def test_the_footnote_sizes_are_refused(self, structural_info_class):
        with pytest.raises(
            ConverterError, match="GeometryDeclaration.FOOTNOTE_REFERENCE"
        ):
            structural_info_class()


TITLE_FONT = "MinionPro-It"


class TestStyles:
    def test_a_book_declares_no_style_by_default(self):
        assert GeometryDeclaration().styles == {}

    def test_a_style_is_a_set_of_font_and_size_pairs(self):
        declaration = GeometryDeclaration(
            styles={
                GeometryDeclaration.TITLE: frozenset({(TITLE_FONT, 166)}),
                GeometryDeclaration.FOOTNOTE_REFERENCE: frozenset({(None, 108)}),
            }
        )
        assert declaration.styles_of(TITLE_FONT, 166) == {GeometryDeclaration.TITLE}

    def test_a_font_of_none_stands_for_any_font(self):
        declaration = GeometryDeclaration(
            styles={GeometryDeclaration.FOOTNOTE_REFERENCE: frozenset({(None, 108)})}
        )
        assert declaration.styles_of("AnyFont", 108) == {
            GeometryDeclaration.FOOTNOTE_REFERENCE
        }
        assert declaration.styles_of("AnyFont", 144) == frozenset()

    def test_a_font_and_a_size_may_match_several_styles(self):
        declaration = GeometryDeclaration(
            styles={
                "first": frozenset({(TITLE_FONT, 166)}),
                "second": frozenset({(None, 166)}),
            }
        )
        assert declaration.styles_of(TITLE_FONT, 166) == {"first", "second"}

    @pytest.mark.parametrize(
        "styles",
        [
            ["title"],
            {"": frozenset({(TITLE_FONT, 166)})},
            {3: frozenset({(TITLE_FONT, 166)})},
            {"title": {(TITLE_FONT, 166)}},
            {"title": frozenset({TITLE_FONT})},
            {"title": frozenset({(TITLE_FONT, 166, 1)})},
            {"title": frozenset({(7, 166)})},
            {"title": frozenset({(TITLE_FONT, 16.6)})},
            {"title": frozenset({(TITLE_FONT, 0)})},
            {"title": frozenset({(TITLE_FONT, True)})},
        ],
    )
    def test_a_wrong_style_is_refused(self, styles):
        with pytest.raises(ConverterError, match="GeometryDeclaration"):
            GeometryDeclaration(styles=styles)

    def test_the_styles_of_a_page_override_those_of_the_book(self):
        declaration = GeometryDeclaration(
            styles={GeometryDeclaration.TITLE: frozenset({(TITLE_FONT, 166)})}
        )
        overridden = declaration.overridden_by(
            {"styles": {GeometryDeclaration.TITLE: frozenset({(TITLE_FONT, 200)})}}
        )
        assert overridden.styles_of(TITLE_FONT, 200) == {GeometryDeclaration.TITLE}
        assert overridden.styles_of(TITLE_FONT, 166) == frozenset()

    def test_the_book_or_one_of_its_pages_declares_a_style(self):
        declarations = GeometryDeclarations(
            GeometryDeclaration(),
            {
                range(5, 10): {
                    "styles": {
                        GeometryDeclaration.TITLE: frozenset({(TITLE_FONT, 166)})
                    }
                }
            },
        )
        assert declarations.declares_style(GeometryDeclaration.TITLE)
        assert not declarations.declares_style(GeometryDeclaration.FOOTNOTE_REFERENCE)

    def test_a_style_without_pair_is_no_declared_style(self):
        declarations = GeometryDeclarations(
            GeometryDeclaration(styles={GeometryDeclaration.TITLE: frozenset()}), {}
        )
        assert not declarations.declares_style(GeometryDeclaration.TITLE)

    def test_the_raised_marks_declared_by_the_book_or_by_a_page(self):
        assert not GeometryDeclarations(
            GeometryDeclaration(), {}
        ).declares_raised_marks()
        assert GeometryDeclarations(MCTB2_DECLARATION, {}).declares_raised_marks()
        assert GeometryDeclarations(
            GeometryDeclaration(),
            {
                3: {
                    "raised_mark_sizes_in_tenths": frozenset({58}),
                    "raised_mark_maximum_offset": 4,
                }
            },
        ).declares_raised_marks()


class _DeclaringAStyle(_NotDeclaring):
    geometry = GeometryDeclaration(
        styles={GeometryDeclaration.TITLE: frozenset({(TITLE_FONT, 166)})}
    )


class TestStructuralInfoStyles:
    def test_the_structural_information_tells_the_styles_that_it_declares(self):
        assert _DeclaringAStyle().geometry_declares_style(GeometryDeclaration.TITLE)
        assert not _NotDeclaring().geometry_declares_style(GeometryDeclaration.TITLE)

    def test_the_structural_information_tells_the_raised_marks_that_it_declares(self):
        assert _Declaring().geometry_declares_raised_marks()
        assert not _NotDeclaring().geometry_declares_raised_marks()


class _BookWithPageOverrides(StructuralInfoBase):
    total_page_number = 5
    geometry = GeometryDeclaration(baseline_tolerance=3)
    geometry_overrides = {range(3, 5): {"baseline_tolerance": 5}}

    @property
    def pages_info(self):
        return {2: {"geometry_override": {"baseline_tolerance": 4}}}


class TestOverrideDeclaredWithThePage:
    def test_a_page_declares_its_own_override_next_to_those_of_the_book(self):
        info = _BookWithPageOverrides()
        assert info.geometry_declaration(1).baseline_tolerance == 3
        assert info.geometry_declaration(2).baseline_tolerance == 4
        assert info.geometry_declaration(3).baseline_tolerance == 5

    def test_a_page_overridden_in_both_places_is_refused(self):
        class _Twice(_BookWithPageOverrides):
            geometry_overrides = {2: {"baseline_tolerance": 5}}

        with pytest.raises(ConverterError, match="page 2"):
            _Twice().geometry_declaration(0)

    def test_a_page_override_over_a_range_of_the_book_is_refused(self):
        class _Overlapping(_BookWithPageOverrides):
            geometry_overrides = {range(1, 4): {"baseline_tolerance": 5}}

        with pytest.raises(ConverterError, match="same page"):
            _Overlapping().geometry_declaration(0)

    def test_the_page_override_names_fields_of_the_declaration(self):
        class _Unknown(_BookWithPageOverrides):
            @property
            def pages_info(self):
                return {2: {"geometry_override": {"tolerance": 4}}}

        with pytest.raises(ConverterError, match="unknown field"):
            _Unknown().geometry_declaration(0)

    def test_the_page_override_is_a_mapping(self):
        class _NotAMapping(_BookWithPageOverrides):
            @property
            def pages_info(self):
                return {2: {"geometry_override": 4}}

        with pytest.raises(ConverterError, match="mapping"):
            _NotAMapping().geometry_declaration(0)


class TestAStyleOfAFontWhateverItsSize:
    def test_a_font_without_a_size_matches_every_size(self):
        declaration = GeometryDeclaration(
            styles={GeometryDeclaration.CAPTION: frozenset({("CronosPro", None)})}
        )
        assert declaration.styles_of("CronosPro", 90) == {GeometryDeclaration.CAPTION}
        assert declaration.styles_of("CronosPro", 120) == {GeometryDeclaration.CAPTION}
        assert declaration.styles_of("MinionPro", 90) == frozenset()

    def test_a_pair_names_a_font_or_a_size(self):
        with pytest.raises(ConverterError, match="at least one"):
            GeometryDeclaration(styles={"nothing": frozenset({(None, None)})})
