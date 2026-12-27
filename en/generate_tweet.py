from common.generate_definition import get_random_generated_definition


async def generate_tweet_en() -> str:
    generated: dict = await get_random_generated_definition("en")
    string: str = generated["string"].capitalize()
    type: str = generated["type"]
    definition: str = generated["definition"]
    return f"{string} ({type}): {definition}"
