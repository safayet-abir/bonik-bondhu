"""Owner replies and meetings on a shared case (SUG-75). Two new tables; nothing existing changes.
Both go with their consent (ON DELETE CASCADE)."""
from alembic import op

revision = "0004_case_talk"
down_revision = "0003_benchmark_section"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
    CREATE TABLE case_replies (
        id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        consent_id  UUID        NOT NULL REFERENCES consents(id) ON DELETE CASCADE,
        user_id     UUID        NOT NULL REFERENCES users(id),
        body        TEXT        NOT NULL CHECK (char_length(body) BETWEEN 1 AND 1000),
        created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
    );
    CREATE INDEX ix_case_replies_consent ON case_replies (consent_id, created_at);
    CREATE TABLE case_meetings (
        id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        consent_id       UUID          NOT NULL REFERENCES consents(id) ON DELETE CASCADE,
        officer_user_id  UUID          NOT NULL REFERENCES lender_officers(user_id),
        mode             TEXT          NOT NULL CHECK (mode IN ('branch','business','online')),
        place            TEXT          CHECK (char_length(place) BETWEEN 3 AND 300),
        note             TEXT          CHECK (char_length(note) <= 300),
        slots            TIMESTAMPTZ[] NOT NULL CHECK (cardinality(slots) BETWEEN 1 AND 3),
        chosen_slot      TIMESTAMPTZ,
        owner_note       TEXT          CHECK (char_length(owner_note) <= 300),
        status           TEXT          NOT NULL DEFAULT 'proposed'
                         CHECK (status IN ('proposed','confirmed','declined','cancelled')),
        created_at       TIMESTAMPTZ   NOT NULL DEFAULT now(),
        updated_at       TIMESTAMPTZ   NOT NULL DEFAULT now(),
        CHECK (mode = 'business' OR place IS NOT NULL),
        CHECK (mode <> 'online' OR place LIKE 'https://%'),
        CHECK (status <> 'confirmed' OR chosen_slot = ANY (slots))
    );
    CREATE INDEX ix_case_meetings_consent ON case_meetings (consent_id, created_at);
    CREATE UNIQUE INDEX uq_case_meetings_one_proposal ON case_meetings (consent_id) WHERE status = 'proposed';
    """)


def downgrade():
    op.execute("DROP TABLE case_meetings; DROP TABLE case_replies;")
