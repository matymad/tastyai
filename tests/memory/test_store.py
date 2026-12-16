import asyncio

from tastyai.memory.profile import UserProfile
from tastyai.memory.store import open_store, read_profile, save_profile


def test_missing_user_is_empty_and_a_written_profile_round_trips(tmp_path) -> None:
    asyncio.run(_round_trip(tmp_path))


async def _round_trip(tmp_path) -> None:
    path = tmp_path / "memory.sqlite"
    async with open_store(path) as store:
        empty = await read_profile(store, "new-user")
        assert empty == UserProfile()
        await save_profile(
            store,
            "user-1",
            UserProfile(allergies=["peanut"], diet=["vegetarian"]),
        )
    async with open_store(path) as store:
        stored = await read_profile(store, "user-1")
        other = await read_profile(store, "user-2")
    assert stored.allergies == ["peanut"]
    assert stored.diet == ["vegetarian"]
    assert other == UserProfile()
