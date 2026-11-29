
from sqlalchemy import text

from app.shared_db.database import engine

with engine.connect() as connection:
    result = connection.execute(text("SELECT current_database()"))
    print("Connected database:", result.scalar_one())

engine.dispose()
