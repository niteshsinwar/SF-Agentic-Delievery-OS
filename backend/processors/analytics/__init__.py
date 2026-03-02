"""
Analytics Processor

Aggregates data from all services to generate portfolio-level insights.
"""

from .processor import AnalyticsProcessor, get_analytics_processor

__all__ = ["AnalyticsProcessor", "get_analytics_processor"]
