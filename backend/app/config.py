"""Application configuration and domain constants for Polaris."""

from datetime import timedelta
import os


# Domain constants (no magic numbers in application logic)
DEFAULT_SCALE_MIN = 0
DEFAULT_SCALE_MAX = 100

MIN_OPEN_ENDED_LENGTH = 1
MAX_OPEN_ENDED_LENGTH = 2000
MAX_BIPOLAR_EXPLANATION_LENGTH = 500

MIN_USERNAME_LENGTH = 3
MAX_USERNAME_LENGTH = 80
MAX_EMAIL_LENGTH = 255
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128
PASSWORD_HASH_MAX_LENGTH = 255

MAX_SURVEY_TITLE_LENGTH = 200
MAX_SURVEY_CATEGORY_LENGTH = 100
MAX_COVER_URL_LENGTH = 500
MAX_WAVE_LABEL_LENGTH = 100
SURVEY_ENUM_MAX_LENGTH = 20

MAX_QUESTION_TEXT_LENGTH = 1000
MAX_LABEL_LENGTH = 100
MAX_OPTION_TEXT_LENGTH = 500
QUESTION_TYPE_MAX_LENGTH = 30
MIN_CHOICE_OPTIONS = 2

TOKEN_HASH_LENGTH = 64
JTI_MAX_LENGTH = 64

DEFAULT_PAGE = 1
DEFAULT_PER_PAGE = 20
MAX_PER_PAGE = 100

PARTICIPATION_TOKEN_BYTES = 32
JWT_ACCESS_TOKEN_EXPIRES_HOURS = 24
TEST_JWT_ACCESS_TOKEN_EXPIRES_HOURS = 1

# Analytics & statistical constants
HISTOGRAM_BIN_COUNT = 10
STAT_ROUND_DECIMALS = 2
PERCENTAGE_MULTIPLIER = 100.0
MIN_KEYWORD_LENGTH = 3
MAX_TOP_KEYWORDS = 20

# Consensus & polarization constants
CONSENSUS_HIGH_THRESHOLD = 75.0
CONSENSUS_MODERATE_THRESHOLD = 50.0
CONSENSUS_MAX_SCORE = 100.0
CONSENSUS_MIN_SCORE = 0.0
MIN_RESPONSES_FOR_POLARIZATION = 30
BIMODALITY_COEFFICIENT_THRESHOLD = 0.555
POLARIZATION_MIN_CLUSTER_SHARE = 0.25
POLARIZATION_MAX_CENTER_SHARE = 0.30

# Opinion battle constants
BATTLE_CLOSE_CALL_GAP_PERCENT = 5.0

# Decision passport & PDF rendering constants
VALID_PASSPORT_FORMATS = ("json", "pdf")
PDF_CHART_DPI = 150
PDF_CHART_FIG_WIDTH = 6.2
PDF_CHART_FIG_HEIGHT = 2.6
PDF_IMAGE_WIDTH_INCH = 5.8
PDF_IMAGE_HEIGHT_INCH = 2.4
PDF_MARGIN_INCH = 0.75

# Platform statistics constants
STATS_RECENT_ACTIVITY_LIMIT = 10
STATS_LATEST_RESULTS_LIMIT = 5
STATS_TREND_DAYS = 30
DAYS_IN_WEEK = 7
WEEKDAY_LABELS_FR = ("Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim")

ACTIVITY_TYPE_MAX_LENGTH = 50
ACTIVITY_SURVEY_PUBLISHED = "survey_published"
ACTIVITY_SURVEY_CLOSED = "survey_closed"
ACTIVITY_RESPONSE_RECEIVED = "response_received"
ACTIVITY_PASSPORT_GENERATED = "decision_passport_generated"
VALID_ACTIVITY_TYPES = (
    ACTIVITY_SURVEY_PUBLISHED,
    ACTIVITY_SURVEY_CLOSED,
    ACTIVITY_RESPONSE_RECEIVED,
    ACTIVITY_PASSPORT_GENERATED,
)

STOPWORDS_EN_FR = frozenset({
    # English
    "the", "and", "for", "are", "but", "not", "you", "all", "can", "had", "her",
    "was", "one", "our", "out", "has", "have", "been", "were", "they", "this",
    "that", "with", "from", "will", "what", "when", "where", "which", "who",
    "how", "why", "into", "more", "some", "such", "than", "then", "them",
    "these", "those", "very", "just", "also", "its", "about", "there", "their",
    "would", "could", "should", "being", "each", "other", "only",
    # French
    "les", "des", "une", "uns", "unes", "pour", "dans", "avec", "par", "sur",
    "pas", "que", "qui", "quoi", "dont", "est", "sont", "etre", "avoir", "fait",
    "mais", "plus", "moins", "tout", "tous", "toute", "toutes", "elle", "elles",
    "nous", "vous", "ils", "leur", "leurs", "cette", "ces", "cet", "mon", "ton",
    "son", "mes", "tes", "ses", "nos", "vos", "aux", "comme", "bien", "tres",
    "très", "être", "aussi", "même", "meme", "entre", "sans", "sous", "vers",
    "chez", "car", "donc", "alors", "encore", "depuis", "avant", "apres", "après",
})

YES_NO_OPTION_YES = "Oui"
YES_NO_OPTION_NO = "Non"

VALID_VISIBILITIES = ("public", "private")
VALID_SURVEY_STATUSES = ("draft", "published", "closed")
VALID_QUESTION_TYPES = (
    "bipolar",
    "multiple_choice",
    "yes_no",
    "ranking",
    "open_ended",
)
VALID_SORT_OPTIONS = ("newest", "popular")

ERROR_CODE_VALIDATION = "VALIDATION_ERROR"
ERROR_CODE_BAD_REQUEST = "BAD_REQUEST"
ERROR_CODE_UNAUTHORIZED = "UNAUTHORIZED"
ERROR_CODE_FORBIDDEN = "FORBIDDEN"
ERROR_CODE_BLIND_HIDDEN = "BLIND_RESULTS_HIDDEN"
ERROR_CODE_NOT_FOUND = "NOT_FOUND"
ERROR_CODE_CONFLICT = "CONFLICT"
ERROR_CODE_INTERNAL = "INTERNAL_SERVER_ERROR"
ERROR_CODE_TOKEN_REVOKED = "TOKEN_REVOKED"
ERROR_CODE_TOKEN_EXPIRED = "TOKEN_EXPIRED"
ERROR_CODE_TOKEN_INVALID = "TOKEN_INVALID"


class BaseConfig:
    """Base configuration shared across all environments."""

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "dev-jwt-secret-change-in-production")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=JWT_ACCESS_TOKEN_EXPIRES_HOURS)
    JWT_TOKEN_LOCATION = ["headers"]
    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "*").split(",")


class DevelopmentConfig(BaseConfig):
    """Configuration for local development."""

    DEBUG = True
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///polaris_dev.db")


class TestingConfig(BaseConfig):
    """Configuration for automated pytest runs with an in-memory database."""

    TESTING = True
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=TEST_JWT_ACCESS_TOKEN_EXPIRES_HOURS)


class ProductionConfig(BaseConfig):
    """Configuration for production deployments."""

    DEBUG = False
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///polaris.db")
    CORS_ORIGINS = [
        origin.strip()
        for origin in os.getenv("CORS_ORIGINS", "").split(",")
        if origin.strip()
    ]


CONFIG_BY_NAME = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
