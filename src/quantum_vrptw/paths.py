"""All paths derive from this release, never a user profile or old archive."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/"data"
RESULTS=ROOT/"results"
