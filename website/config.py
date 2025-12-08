import os
from dotenv import load_dotenv

load_dotenv()

# Load environment variables
database = os.getenv("DATABASE_URL")  # e.g., "postgresql://localhost:5432/postgres"
JWT_SECRET = "12dedcf9c01c53dc342aeccdc9a80fe279dbdb8ee39588e4dc55373b874b457d"
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

