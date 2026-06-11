PRIORITY_QUEUE_KEY = "email:priority"


async def enqueue_email(redis, email_id: str, priority_score: float) -> None:
    await redis.zadd(PRIORITY_QUEUE_KEY, {email_id: priority_score})


async def dequeue_next(redis) -> str | None:
    result = await redis.zpopmax(PRIORITY_QUEUE_KEY)
    if result:
        return result[0][0]
    return None


async def get_queue_size(redis) -> int:
    return await redis.zcard(PRIORITY_QUEUE_KEY)


async def remove_from_queue(redis, email_id: str) -> None:
    await redis.zrem(PRIORITY_QUEUE_KEY, email_id)
