"""Unit tests for app.services.planner_mapper.

These functions translate raw planner-service payloads into the shapes the
frontend expects. They are pure (no I/O), so they are cheap to test and make a
good first line of defence against silent schema drift between the two
services.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.services.planner_mapper import (
    job_options,
    lesson_fields,
    lesson_quiz_sets,
    material_refs,
    parse_datetime,
    progress_percent,
    result_lessons,
    summary_fields,
    syllabus_fields,
)


class TestParseDatetime:
    def test_none_returns_none(self):
        assert parse_datetime(None) is None

    def test_blank_string_returns_none(self):
        assert parse_datetime("   ") is None

    def test_iso_string_with_z_suffix_is_parsed_as_utc(self):
        parsed = parse_datetime("2026-01-15T10:30:00Z")
        assert parsed == datetime(2026, 1, 15, 10, 30, tzinfo=timezone.utc)

    def test_naive_datetime_is_assumed_utc(self):
        parsed = parse_datetime("2026-01-15T10:30:00")
        assert parsed is not None
        assert parsed.tzinfo is timezone.utc

    def test_datetime_instance_passes_through(self):
        original = datetime(2026, 1, 15, tzinfo=timezone.utc)
        assert parse_datetime(original) is original

    @pytest.mark.parametrize("bad_value", ["not-a-date", "2026-13-45", 12345])
    def test_invalid_values_return_none(self, bad_value):
        assert parse_datetime(bad_value) is None


class TestProgressPercent:
    @pytest.mark.parametrize(
        ("status", "stage", "expected"),
        [
            ("completed", "generating_quizzes", 100),
            ("failed", "building_syllabus", 0),
            ("processing", "queued", 0),
            ("processing", "building_syllabus", 22),
            ("processing", "generating_quizzes", 78),
            ("processing", "done", 100),
        ],
    )
    def test_status_and_stage_mapping(self, status, stage, expected):
        assert progress_percent(status, stage) == expected

    def test_unknown_stage_falls_back_to_zero(self):
        assert progress_percent("processing", "some_future_stage") == 0

    def test_missing_stage_falls_back_to_zero(self):
        assert progress_percent("processing", None) == 0

    def test_completed_status_wins_over_stage(self):
        """A completed job must report 100 even if the stage lags behind."""
        assert progress_percent("completed", "starting") == 100


class TestJobOptions:
    def test_defaults_when_missing(self):
        assert job_options(None) == {
            "level": "beginner",
            "time_minutes": 20,
            "language": "english",
            "style": "concept_first",
            "teacher": None,
        }

    def test_explicit_values_are_preserved(self):
        options = job_options(
            {
                "level": "advanced",
                "time_minutes": 45,
                "language": "hinglish",
                "style": "example_first",
                "teacher": "ms-robinson",
            }
        )
        assert options["level"] == "advanced"
        assert options["time_minutes"] == 45
        assert options["language"] == "hinglish"
        assert options["teacher"] == "ms-robinson"

    def test_blank_strings_fall_back_to_defaults(self):
        options = job_options({"level": "", "language": None})
        assert options["level"] == "beginner"
        assert options["language"] == "english"


class TestMaterialRefs:
    def test_none_returns_empty_list(self):
        assert material_refs(None) == []

    def test_entries_are_normalised(self):
        refs = material_refs([{"id": 1, "key": "uploads/a.pdf", "size": 120}])
        assert refs == [
            {
                "id": 1,
                "key": "uploads/a.pdf",
                "filename": None,
                "content_type": None,
                "size": 120,
            }
        ]

    def test_missing_key_becomes_empty_string(self):
        assert material_refs([{}])[0]["key"] == ""

    def test_non_dict_entries_are_skipped(self):
        refs = material_refs([{"key": "a"}, "not-a-dict", None])
        assert len(refs) == 1


class TestLessonQuizSets:
    def test_lesson_without_quiz_sets(self):
        assert lesson_quiz_sets({}) == []

    def test_set_number_defaults_to_position(self):
        sets = lesson_quiz_sets({"quiz_sets": [{}, {}]})
        assert [s["set_number"] for s in sets] == [1, 2]

    def test_question_count_defaults_to_question_length(self):
        sanitized = lesson_quiz_sets(
            {"quiz_sets": [{"questions": [{"question": "Q1"}, {"question": "Q2"}]}]}
        )
        assert sanitized[0]["question_count"] == 2

    def test_questions_are_sanitised_to_strings(self):
        sanitized = lesson_quiz_sets(
            {"quiz_sets": [{"questions": [{"id": 7, "question": "Q", "options": [1, 2]}]}]}
        )
        question = sanitized[0]["questions"][0]
        assert question == {"id": "7", "question": "Q", "options": ["1", "2"]}

    def test_malformed_questions_are_skipped(self):
        sanitized = lesson_quiz_sets({"quiz_sets": [{"questions": ["bad", {"question": "ok"}]}]})
        assert len(sanitized[0]["questions"]) == 1


class TestLessonFields:
    def test_defaults_for_empty_lesson(self):
        fields = lesson_fields({})
        assert fields["order"] == 0
        assert fields["title"] == "Lesson"
        assert fields["duration_minutes"] == 10
        assert fields["quiz_sets"] == []

    def test_objectives_are_coerced_to_strings(self):
        fields = lesson_fields({"objectives": [1, "two"]})
        assert fields["objectives"] == ["1", "two"]


class TestSyllabusFields:
    def test_title_falls_back_to_first_prompt_line(self):
        job = {"prompt": "\n\n  Teach chapter 4 in Hindi  \nmore text"}
        assert syllabus_fields(job)["title"] == "Teach chapter 4 in Hindi"

    def test_title_defaults_when_prompt_is_empty(self):
        assert syllabus_fields({})["title"] == "Untitled study plan"

    def test_explicit_syllabus_values_win(self):
        job = {"result_json": {"syllabus": {"title": "T", "overview": "O", "total_minutes": 30}}}
        assert syllabus_fields(job) == {"title": "T", "overview": "O", "total_minutes": 30}


class TestSummaryFields:
    def test_minimal_job_gets_safe_defaults(self):
        summary = summary_fields({"id": "job-1"})
        assert summary["id"] == "job-1"
        assert summary["status"] == "queued"
        assert summary["progress_percent"] == 0
        assert summary["lesson_count"] == 0
        assert summary["title"] == "Untitled study plan"

    def test_progress_is_derived_from_status_when_absent(self):
        summary = summary_fields({"id": "j", "status": "processing", "stage": "generating_lesson"})
        assert summary["progress_percent"] == 45

    def test_explicit_progress_is_kept(self):
        summary = summary_fields({"id": "j", "progress_percent": 33})
        assert summary["progress_percent"] == 33

    def test_quiz_set_count_sums_lessons(self):
        job = {
            "id": "j",
            "result_json": {
                "lessons": [
                    {"quiz_sets": [{"set_number": 1}, {"set_number": 2}]},
                    {"quiz_set_count": 3},
                ]
            },
        }
        assert summary_fields(job)["quiz_set_count"] == 5

    def test_title_prefers_syllabus_over_prompt(self):
        job = {"id": "j", "prompt": "raw prompt", "result_json": {"syllabus": {"title": "Nice"}}}
        assert summary_fields(job)["title"] == "Nice"

    def test_timestamps_are_parsed(self):
        summary = summary_fields({"id": "j", "created_at": "2026-01-15T10:30:00Z"})
        assert isinstance(summary["created_at"], datetime)
        assert summary["created_at"].utcoffset() == timedelta(0)


class TestResultLessons:
    def test_reads_top_level_lessons_first(self):
        job = {"result_json": {"lessons": [{"title": "A"}], "syllabus": {"lessons": [{"title": "B"}]}}}
        assert result_lessons(job)[0]["title"] == "A"

    def test_falls_back_to_syllabus_lessons(self):
        job = {"result_json": {"syllabus": {"lessons": [{"title": "B"}]}}}
        assert result_lessons(job)[0]["title"] == "B"

    def test_missing_result_returns_empty_list(self):
        assert result_lessons({}) == []
