class IngestError(Exception):
    """A feed could not be fetched or parsed."""


class NotPublishedError(IngestError):
    """The feed has no file for this URL (HTTP 404), e.g. a day EPSS skipped."""
