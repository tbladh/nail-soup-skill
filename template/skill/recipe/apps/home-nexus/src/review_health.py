"""Deterministic reviewer freshness; agent prose never establishes health."""
import datetime as dt


def project(review, attempt=None, at=None):
    at = at or dt.datetime.now(dt.timezone.utc)
    def age(value):
        try:return max(0,(at-dt.datetime.fromisoformat(value.replace('Z','+00:00'))).total_seconds())
        except (ValueError,TypeError,AttributeError):return None
    result=dict(review)
    attempt=attempt or {}
    published=age(review.get('generatedAt')); tried=age(attempt.get('lastAttemptAt'))
    stale=published is None or published>7200
    failed=attempt.get('ok') is False and (published is None or tried is None or tried<=published)
    overdue=tried is None or tried>5400
    status='failed' if failed else 'overdue' if stale or overdue else 'available'
    if attempt.get('state')=='running' and tried is not None and tried<600:status='refreshing'
    result.update(stale=stale,attempt=attempt,refreshStatus=status,
        publicationAgeSeconds=None if published is None else round(published),
        attemptAgeSeconds=None if tried is None else round(tried),
        refreshProblem=attempt.get('error') if failed else 'No successful review within two hours.' if stale else 'Hourly review attempt is overdue.' if overdue else None)
    return result
