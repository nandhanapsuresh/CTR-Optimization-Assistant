"""
Helper utilities
"""

import logging

logger = logging.getLogger(__name__)


def format_ctr(ctr_value):
    """Format CTR as percentage"""
    return f"{ctr_value * 100:.2f}%"


def format_position(position):
    """Format position value"""
    return f"{position:.1f}"


def get_ctr_status(ctr, position):
    """Determine CTR status"""
    if ctr > 0.05:
        return "✅ Good"
    elif ctr > 0.02 and position <= 10:
        return "⚠️  Fair"
    else:
        return "❌ Poor"
