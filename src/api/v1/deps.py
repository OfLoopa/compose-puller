from functools import lru_cache

from src.core.center import UpdateCenter


@lru_cache
def get_center() -> UpdateCenter:
    return UpdateCenter()
