# Permission caching

This document explains the caching strategies implemented for the `user_has_active_membership` function to optimise performance.

## Overview

The `user_has_active_membership` function is likely to be called frequently across many page requests. Without caching, each call would execute database queries to check membership status, which can impact performance.

## Available caching strategies

### 1. Django cache framework (default)

**Function**: `user_has_active_membership(user)`

**How it works**:

- Caches results in Django's configured Redis- or Valkey-compatible backend when `DATA_STORE_CONNECTION_STRING` is set
- Cache key: `ams:user-active-membership:v1:<user_id>` (with Django's configured key prefix)
- Cache duration: 1 hour (3,600 seconds)
- Automatic cache invalidation when memberships change

**Benefits**:

- Persistent across requests and server restarts
- Shared between multiple application instances
- Automatic invalidation ensures data consistency

**Use cases**:

- Production environments
- When you need caching across multiple requests
- When data can be slightly stale (up to 5 minutes)

### 2. Request-level caching

**Function**: `user_has_active_membership_request_cached(user)`

**How it works**:

- Caches results as attributes on the user object
- Cache persists only for the duration of a single request
- No external cache backend required

**Benefits**:

- Always fresh data (no stale cache issues)
- No cache invalidation complexity
- Prevents multiple DB queries within the same request

**Use cases**:

- When you need very fresh data
- Development environments
- When the same permission is checked multiple times per request

## Cache invalidation

Cache is automatically invalidated when:

- A new membership is created
- A membership is updated (status changes)
- A membership is deleted

This is handled by Django signals in `ams.utils.signals`.

## Configuration

### Django cache backend

The cache backend is configured with environment variables, not a separate settings-file change:

- Set `DATA_STORE_CONNECTION_STRING` to a Redis- or Valkey-compatible URL to enable shared caching.
- Set `ENVIRONMENT` to a distinct value for each deployment sharing that data store; Django adds it to the cache key prefix to avoid collisions.
- If `DATA_STORE_CONNECTION_STRING` is unset, AMS uses Django's `DummyCache`, so cached permission checks still query the database.

See [Deployment: environment variables](../hosting/deployment.md#environment-variables) for deployment configuration. The local Docker setup connects to `redis://data-store:6379/0`.

### Cache timeout adjustment

To change the cache duration, update `USER_ACTIVE_MEMBERSHIP_CACHE_TTL` in `ams/utils/permissions_cache.py`.

## Performance comparison

| Strategy | First Call | Subsequent Calls | Data Freshness | Complexity |
|----------|------------|------------------|----------------|------------|
| No Cache | DB Query | DB Query | Always Fresh | Low |
| Django Cache | DB Query | Cache Hit | Up to 5 min stale | Medium |
| Request Cache | DB Query | Memory Hit | Always Fresh | Low |

## Usage examples

```python
from ams.utils.permissions import user_has_active_membership, user_has_active_membership_request_cached

# Standard cached version (recommended for production)
if user_has_active_membership(request.user):
    # User has access
    pass

# Request-only cached version (avoids repeated checks within one request)
if user_has_active_membership_request_cached(request.user):
    # User has access
    pass
```

## Monitoring

To monitor cache performance, you can check:

- Cache hit/miss ratios in your cache backend
- Database query counts in Django Debug Toolbar
- Response times for permission-heavy pages

## Best practices

1. **Configure `DATA_STORE_CONNECTION_STRING`** in production to use shared caching; without it, the default backend is a no-op.
2. **Monitor cache hit ratios** to ensure caching is effective
3. **Consider request-level caching** for development or when data must be very fresh
4. **Test cache invalidation** to ensure consistency when memberships change
5. **Be aware of cache warming** - first requests after cache expiry will be slower
