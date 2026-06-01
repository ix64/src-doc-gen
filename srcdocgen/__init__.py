"""Source-code material generator for software copyright submissions."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("srcdocgen")
except PackageNotFoundError:
    __version__ = "0+unknown"
