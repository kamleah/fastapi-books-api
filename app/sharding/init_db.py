
from app.sharding.database import engines
from app.sharding.models import ShardingBase


def main() -> None:
    for shard_id, engine in engines.items():
        print(f"Creating sharding tables on shard-{shard_id}...")

        ShardingBase.metadata.create_all(bind=engine)

        print(f"shard-{shard_id}: tables ready")


if __name__ == "__main__":
    main()
