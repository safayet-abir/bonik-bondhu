"""Allow the consent section `benchmark_proofs` (F6, SUG-64). Only widens the two consent
CHECK lists; no table or column changes."""
import importlib.util
from pathlib import Path

from alembic import op
from sqlalchemy import text

revision = "0003_benchmark_section"
down_revision = "0002_applicant_details"
branch_labels = None
depends_on = None


def _m0002():
    # Reuse 0002's constraint rewrite; its file name starts with a digit, so load it by path.
    spec = importlib.util.spec_from_file_location("m0002", Path(__file__).with_name("0002_applicant_details.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def upgrade():
    m = _m0002()
    m._sections((*m.OLD_SECTIONS, "applicant_details", "benchmark_proofs"))


def downgrade():
    if op.get_bind().execute(text("""SELECT EXISTS(SELECT 1 FROM consents WHERE 'benchmark_proofs' = ANY(requested_sections)
            OR 'benchmark_proofs' = ANY(approved_sections))""")).scalar():
        raise RuntimeError("benchmark_proofs consents exist; destructive downgrade refused")
    m = _m0002()
    m._sections((*m.OLD_SECTIONS, "applicant_details"))
