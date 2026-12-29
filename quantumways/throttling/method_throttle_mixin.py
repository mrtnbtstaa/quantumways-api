from quantumways.throttling.token_bucket_throttle import TokenBucketThrottle


class MethodThrottleMixin:
    """
        Applies the TokenBucketThrottle only to the HTTP methods listed in
        `throttled_methods`, leaving other methods with the default throttles.
    """
    throttled_methods = frozenset({"POST"})

    def get_throttles(self):
        if self.request.method in self.throttled_methods:
            return [TokenBucketThrottle()]
        return super().get_throttles()
