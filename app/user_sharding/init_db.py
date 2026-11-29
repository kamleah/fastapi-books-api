
"""Creates the user tables on every user shard (docker compose runs this for you in the
`db-init` service).
Without these tables registration and login fail.
"""
from app.user_sharding.database import (
    user_shard_engines,
)
from app.user_sharding.models import UserBase


def init_user_shards() -> None:
    for shard_id, engine in user_shard_engines.items():
        print(f"Initializing user shard {shard_id}...")

        UserBase.metadata.create_all(bind=engine)

        print(f"User shard {shard_id} initialized successfully.")

    print("All user shards initialized.")


if __name__ == "__main__":
    init_user_shards()
