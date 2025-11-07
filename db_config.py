from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker
from sqlalchemy.ext.declarative import declarative_base
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Database configuration
DATABASE_URI = os.getenv('DATABASE_URL', 'mysql+pymysql://root:@localhost:3306/loan_calculator')

# Create engine
engine = create_engine(DATABASE_URI)

# Create session factory
db_session = scoped_session(sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
))

# Base class for models
Base = declarative_base()
Base.query = db_session.query_property

def init_db():
    """Initialize the database."""
    import models  # Import models to ensure they are registered with SQLAlchemy
    Base.metadata.create_all(bind=engine)

def shutdown_session(exception=None):
    """Remove database session at the end of the request."""
    db_session.remove()
