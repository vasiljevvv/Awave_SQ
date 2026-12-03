"""Compatibility re-export; implementation lives in awavesq.core.autoeq."""
from awavesq.core.autoeq import *  # noqa: F401,F403

# Preserve legacy access to helpers used by diagnostic tests and advanced callers.
from awavesq.core.autoeq import _frequency_q_cap, _smooth_log_grid  # noqa: F401
