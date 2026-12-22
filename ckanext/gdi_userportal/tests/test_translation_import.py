# SPDX-FileCopyrightText: 2026 Stichting Health-RI
#
# SPDX-License-Identifier: Apache-2.0

"""``ckan gdi-userportal translations import``: the labels of terms that have none (SNOMED CT concepts) from a CSV
file somebody maintains. No database: the write is replaced by a recorder."""

from unittest.mock import patch

from click.testing import CliRunner

from ckanext.gdi_userportal.cli import import_translations
from ckanext.gdi_userportal.migrations.versions.term_translation_helpers import read_csv

HEADER = "term,term_translation,lang_code\n"


def write(tmp_path, body, header=HEADER):
    path = tmp_path / "labels.csv"
    path.write_text(header + body, encoding="utf-8")
    return str(path)


def test_a_good_file_is_read_row_by_row(tmp_path):
    path = write(
        tmp_path,
        "http://snomed.info/id/22298006,Myocardial infarction,en\n"
        "http://snomed.info/id/22298006,Hartinfarct,nl\n",
    )

    rows, problems = read_csv(path)

    assert problems == []
    assert rows == [
        ("http://snomed.info/id/22298006", "Myocardial infarction", "en"),
        ("http://snomed.info/id/22298006", "Hartinfarct", "nl"),
    ]


def test_blank_lines_and_the_white_space_around_cells_are_ignored(tmp_path):
    path = write(tmp_path, " http://x.org/a , Label A , en \n,,\n\n")

    rows, problems = read_csv(path)

    assert problems == []
    assert rows == [("http://x.org/a", "Label A", "en")]


def test_a_byte_order_mark_from_a_spreadsheet_does_not_hide_the_first_column(tmp_path):
    path = tmp_path / "labels.csv"
    path.write_bytes(b"\xef\xbb\xbf" + (HEADER + "http://x.org/a,Label A,en\n").encode("utf-8"))

    rows, problems = read_csv(str(path))

    assert problems == []
    assert rows == [("http://x.org/a", "Label A", "en")]


def test_every_problem_of_a_file_is_reported_with_its_line(tmp_path):
    path = write(tmp_path, "http://x.org/a,,en\nhttp://x.org/b,Label B,english-ish language\nhttp://x.org/c,Label C,nl\n")

    rows, problems = read_csv(path)

    assert rows == [("http://x.org/c", "Label C", "nl")]
    assert len(problems) == 2
    assert problems[0].startswith("line 2:")
    assert problems[1].startswith("line 3:")


def test_a_file_without_the_columns_is_refused(tmp_path):
    path = write(tmp_path, "a,b\n", header="iri,label\n")

    rows, problems = read_csv(path)

    assert rows == []
    assert "term" in problems[0] and "lang_code" in problems[0]


def run(path, *options):
    with patch(
        "ckanext.gdi_userportal.migrations.versions.term_translation_helpers.bulk_insert_translations",
        side_effect=lambda rows: len(rows),
    ) as insert:
        result = CliRunner().invoke(import_translations, [path, *options])
    return result, insert


def test_the_import_writes_the_rows_and_says_to_rebuild_the_index(tmp_path):
    path = write(tmp_path, "http://x.org/a,Label A,en\nhttp://x.org/a,Label A nl,nl\nhttp://x.org/b,Label B,en\n")

    result, insert = run(path)

    assert result.exit_code == 0
    insert.assert_called_once()
    assert len(insert.call_args.args[0]) == 3
    assert "Wrote 3 label(s) for 2 term(s) in en, nl" in result.output
    assert "search-index rebuild" in result.output


def test_a_dry_run_writes_nothing(tmp_path):
    path = write(tmp_path, "http://x.org/a,Label A,en\n")

    result, insert = run(path, "--dry-run")

    assert result.exit_code == 0
    insert.assert_not_called()
    assert "Dry run: 1 label(s) for 1 term(s) in en would be written" in result.output


def test_a_file_with_problems_writes_nothing_and_fails(tmp_path):
    path = write(tmp_path, "http://x.org/a,Label A,en\nhttp://x.org/b,,nl\n")

    result, insert = run(path)

    assert result.exit_code == 1
    insert.assert_not_called()
    assert "nothing was written" in result.output
    assert "line 3" in result.output
