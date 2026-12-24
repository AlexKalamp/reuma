"""Clients for outside data. They raise SourceError rather than return partial data."""


class SourceError(RuntimeError):
    """A source failed or returned something we cannot trust."""
