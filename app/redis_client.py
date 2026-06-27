import redis

POOL = redis.ConnectionPool(
  host="redis",
  port=6379,
  db=0,
  max_connections=2,
  decode_responses=True,
)


def get_redis_client() -> redis.Redis:
  client = redis.Redis(connection_pool=POOL)
  return client
