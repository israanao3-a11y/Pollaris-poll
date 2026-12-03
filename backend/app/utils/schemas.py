"""Marshmallow schemas for request payload validation."""

from marshmallow import Schema, ValidationError, fields, pre_load, validate, validates_schema

from backend.app.config import (
    DEFAULT_SCALE_MAX,
    DEFAULT_SCALE_MIN,
    MAX_COVER_URL_LENGTH,
    MAX_EMAIL_LENGTH,
    MAX_LABEL_LENGTH,
    MAX_OPTION_TEXT_LENGTH,
    MAX_PASSWORD_LENGTH,
    MAX_QUESTION_TEXT_LENGTH,
    MAX_SURVEY_CATEGORY_LENGTH,
    MAX_SURVEY_TITLE_LENGTH,
    MAX_USERNAME_LENGTH,
    MAX_WAVE_LABEL_LENGTH,
    MIN_PASSWORD_LENGTH,
    MIN_USERNAME_LENGTH,
    VALID_QUESTION_TYPES,
    VALID_VISIBILITIES,
)
from backend.app.utils.time import ensure_utc


class RegisterSchema(Schema):
    """Schema validating user registration payloads."""

    username = fields.Str(
        required=True,
        validate=validate.Length(min=MIN_USERNAME_LENGTH, max=MAX_USERNAME_LENGTH),
    )
    email = fields.Email(
        required=True,
        validate=validate.Length(max=MAX_EMAIL_LENGTH),
    )
    password = fields.Str(
        required=True,
        validate=validate.Length(min=MIN_PASSWORD_LENGTH, max=MAX_PASSWORD_LENGTH),
    )

    @pre_load
    def normalize_fields(self, data, **_kwargs):
        """Trim username and lowercase/trim email before validation."""
        cleaned = dict(data)
        if isinstance(cleaned.get("username"), str):
            cleaned["username"] = cleaned["username"].strip()
        if isinstance(cleaned.get("email"), str):
            cleaned["email"] = cleaned["email"].strip().lower()
        return cleaned


class LoginSchema(Schema):
    """Schema validating user login payloads."""

    email = fields.Email(
        required=True,
        validate=validate.Length(max=MAX_EMAIL_LENGTH),
    )
    password = fields.Str(
        required=True,
        validate=validate.Length(min=1, max=MAX_PASSWORD_LENGTH),
    )

    @pre_load
    def normalize_email(self, data, **_kwargs):
        """Lowercase and trim email before validation."""
        cleaned = dict(data)
        if isinstance(cleaned.get("email"), str):
            cleaned["email"] = cleaned["email"].strip().lower()
        return cleaned


class _BaseSurveySchema(Schema):
    """Shared survey fields and date validation."""

    description = fields.Str(allow_none=True, load_default=None)
    category = fields.Str(
        allow_none=True,
        load_default=None,
        validate=validate.Length(max=MAX_SURVEY_CATEGORY_LENGTH),
    )
    cover_image_url = fields.Str(
        allow_none=True,
        load_default=None,
        validate=validate.Length(max=MAX_COVER_URL_LENGTH),
    )
    visibility = fields.Str(
        validate=validate.OneOf(VALID_VISIBILITIES),
    )
    is_anonymous = fields.Bool()
    is_blind = fields.Bool()
    one_response_per_user = fields.Bool()
    start_date = fields.DateTime(format="iso", allow_none=True)
    end_date = fields.DateTime(format="iso", allow_none=True)
    parent_survey_id = fields.Int(allow_none=True)
    wave_label = fields.Str(
        allow_none=True,
        validate=validate.Length(max=MAX_WAVE_LABEL_LENGTH),
    )
    is_demo = fields.Bool()

    @pre_load
    def normalize_strings(self, data, **_kwargs):
        """Strip whitespace from string fields when provided."""
        cleaned = dict(data)
        for key in ("title", "category", "cover_image_url", "wave_label"):
            if isinstance(cleaned.get(key), str):
                cleaned[key] = cleaned[key].strip()
        return cleaned

    @validates_schema
    def validate_dates(self, data, **_kwargs):
        """Ensure end_date is strictly after start_date when both are present."""
        start_date = ensure_utc(data.get("start_date"))
        end_date = ensure_utc(data.get("end_date"))
        if start_date is not None and end_date is not None and end_date <= start_date:
            raise ValidationError(
                "end_date must be strictly after start_date.",
                field_name="end_date",
            )


class SurveyCreateSchema(_BaseSurveySchema):
    """Schema validating survey creation payloads."""

    title = fields.Str(
        required=True,
        validate=validate.Length(min=1, max=MAX_SURVEY_TITLE_LENGTH),
    )
    visibility = fields.Str(
        load_default="public",
        validate=validate.OneOf(VALID_VISIBILITIES),
    )
    is_anonymous = fields.Bool(load_default=False)
    is_blind = fields.Bool(load_default=False)
    one_response_per_user = fields.Bool(load_default=True)
    start_date = fields.DateTime(format="iso", allow_none=True, load_default=None)
    end_date = fields.DateTime(format="iso", allow_none=True, load_default=None)
    parent_survey_id = fields.Int(allow_none=True, load_default=None)
    wave_label = fields.Str(
        allow_none=True,
        load_default=None,
        validate=validate.Length(max=MAX_WAVE_LABEL_LENGTH),
    )
    is_demo = fields.Bool(load_default=False)


class SurveyUpdateSchema(_BaseSurveySchema):
    """Schema validating partial survey updates."""

    title = fields.Str(
        validate=validate.Length(min=1, max=MAX_SURVEY_TITLE_LENGTH),
    )


def _normalize_options_list(raw_options):
    """Normalize option inputs from strings or {'text': ...} objects."""
    if not isinstance(raw_options, list):
        return raw_options
    normalized = []
    for item in raw_options:
        if isinstance(item, dict) and "text" in item and isinstance(item["text"], str):
            normalized.append(item["text"].strip())
        elif isinstance(item, str):
            normalized.append(item.strip())
        else:
            normalized.append(item)
    return normalized


class QuestionCreateSchema(Schema):
    """Schema validating creation of a survey question."""

    text = fields.Str(
        required=True,
        validate=validate.Length(min=1, max=MAX_QUESTION_TEXT_LENGTH),
    )
    question_type = fields.Str(
        required=True,
        validate=validate.OneOf(VALID_QUESTION_TYPES),
    )
    is_required = fields.Bool(load_default=True)
    left_label = fields.Str(
        allow_none=True,
        load_default=None,
        validate=validate.Length(min=1, max=MAX_LABEL_LENGTH),
    )
    right_label = fields.Str(
        allow_none=True,
        load_default=None,
        validate=validate.Length(min=1, max=MAX_LABEL_LENGTH),
    )
    scale_min = fields.Int(load_default=DEFAULT_SCALE_MIN)
    scale_max = fields.Int(load_default=DEFAULT_SCALE_MAX)
    position = fields.Int(allow_none=True, load_default=None, validate=validate.Range(min=0))
    options = fields.List(
        fields.Str(validate=validate.Length(min=1, max=MAX_OPTION_TEXT_LENGTH)),
        load_default=None,
        allow_none=True,
    )

    @pre_load
    def normalize_fields(self, data, **_kwargs):
        """Strip question text, labels, and option texts before validation."""
        cleaned = dict(data)
        for key in ("text", "left_label", "right_label"):
            if isinstance(cleaned.get(key), str):
                cleaned[key] = cleaned[key].strip()
        if "options" in cleaned and cleaned["options"] is not None:
            cleaned["options"] = _normalize_options_list(cleaned["options"])
        return cleaned


class QuestionUpdateSchema(Schema):
    """Schema validating partial updates to a question."""

    text = fields.Str(validate=validate.Length(min=1, max=MAX_QUESTION_TEXT_LENGTH))
    question_type = fields.Str(validate=validate.OneOf(VALID_QUESTION_TYPES))
    is_required = fields.Bool()
    left_label = fields.Str(
        allow_none=True,
        validate=validate.Length(min=1, max=MAX_LABEL_LENGTH),
    )
    right_label = fields.Str(
        allow_none=True,
        validate=validate.Length(min=1, max=MAX_LABEL_LENGTH),
    )
    scale_min = fields.Int()
    scale_max = fields.Int()
    position = fields.Int(validate=validate.Range(min=0))
    options = fields.List(
        fields.Str(validate=validate.Length(min=1, max=MAX_OPTION_TEXT_LENGTH)),
        allow_none=True,
    )

    @pre_load
    def normalize_fields(self, data, **_kwargs):
        """Strip question text, labels, and option texts before validation."""
        cleaned = dict(data)
        for key in ("text", "left_label", "right_label"):
            if isinstance(cleaned.get(key), str):
                cleaned[key] = cleaned[key].strip()
        if "options" in cleaned and cleaned["options"] is not None:
            cleaned["options"] = _normalize_options_list(cleaned["options"])
        return cleaned


class QuestionReorderSchema(Schema):
    """Schema validating question reorder requests."""

    question_ids = fields.List(fields.Int(), required=True)


class WaveCreateSchema(Schema):
    """Schema validating creation of a dated survey wave."""

    wave_label = fields.Str(
        required=True,
        validate=validate.Length(min=1, max=MAX_WAVE_LABEL_LENGTH),
    )
    title = fields.Str(
        allow_none=True,
        load_default=None,
        validate=validate.Length(min=1, max=MAX_SURVEY_TITLE_LENGTH),
    )
    start_date = fields.DateTime(format="iso", allow_none=True, load_default=None)
    end_date = fields.DateTime(format="iso", allow_none=True, load_default=None)

    @pre_load
    def normalize_fields(self, data, **_kwargs):
        """Strip whitespace from wave_label and optional title."""
        cleaned = dict(data)
        for key in ("wave_label", "title"):
            if isinstance(cleaned.get(key), str):
                cleaned[key] = cleaned[key].strip()
        return cleaned

    @validates_schema
    def validate_dates(self, data, **_kwargs):
        """Ensure end_date is strictly after start_date when both are present."""
        start_date = ensure_utc(data.get("start_date"))
        end_date = ensure_utc(data.get("end_date"))
        if start_date is not None and end_date is not None and end_date <= start_date:
            raise ValidationError(
                "end_date must be strictly after start_date.",
                field_name="end_date",
            )
