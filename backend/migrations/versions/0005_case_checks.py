"""The lender's private verification checklist on a case (SUG-76). One new table; nothing existing changes."""
from alembic import op

revision = "0005_case_checks"
down_revision = "0004_case_talk"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
    CREATE TABLE case_checks (
        consent_id       UUID        NOT NULL REFERENCES consents(id) ON DELETE CASCADE,
        item             TEXT        NOT NULL CHECK (item IN ('identity','cib','visit','papers','prices','other_loans')),
        state            TEXT        NOT NULL CHECK (state IN ('ok','problem')),
        note             TEXT        CHECK (char_length(note) <= 300),
        officer_user_id  UUID        NOT NULL REFERENCES lender_officers(user_id),
        updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
        PRIMARY KEY (consent_id, item)
    );
    """)


def downgrade():
    op.execute("DROP TABLE case_checks;")
