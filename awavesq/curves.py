"""Compatibility facade for frequency-response helpers."""
from awavesq.core.curves import interpolate_response, normalize_response
from awavesq.infrastructure.response_files import load_frequency_response

__all__ = ["load_frequency_response", "normalize_response", "interpolate_response"]
