from rest_framework.throttling import SimpleRateThrottle


# Limits login attempts, as a brake on password guessing. The real protection
# is still a strong password: this only slows an attacker down.
#
# One GLOBAL counter, not one per IP. With a single user, what matters is the
# total number of guesses against that account: per IP, an attacker with many
# IPs multiplies the limit, and DRF's default IP (X-Forwarded-For) can be faked
# by the client. The cost: during an attack the owner can't log in either.
#
# Known limit: the default cache lives in each gunicorn worker's memory, so
# with 2 workers the real limit is up to twice the rate.
#
# Multi-user (milestone M6, task 41): a global counter would let one attacker
# lock everyone out. Switch get_cache_key to the real client IP
# (CF-Connecting-IP, set by Cloudflare) and the username.
class LoginRateThrottle(SimpleRateThrottle):
    # Name of the rate in REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"].
    scope = "login"

    # The key decides who shares a counter: the same fixed "all" for every
    # request gives throttle_login_all, one counter for everyone.
    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": "all"}
