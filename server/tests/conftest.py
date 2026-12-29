"""Settings are read at import time, so give them test values first."""
import os

os.environ.update(
    DATABASE_URL="sqlite://",
    SUPABASE_URL="https://project.supabase.test",
    SUPABASE_JWT_SECRET="test-legacy-secret-at-least-32-characters",
)
