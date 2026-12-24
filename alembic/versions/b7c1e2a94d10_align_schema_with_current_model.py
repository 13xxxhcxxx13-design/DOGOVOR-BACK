"""align schema with current model

Revision ID: b7c1e2a94d10
Revises: 01224fe0df5f
Create Date: 2026-12-24 21:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b7c1e2a94d10"
down_revision: Union[str, Sequence[str], None] = "01224fe0df5f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        sa.text(
            """
            do $$
            begin
                if exists (select 1 from users where email is null) then
                    raise exception 'users.email is null; fill it before this migration';
                end if;
            end $$;
            """
        )
    )
    op.drop_constraint("users_contact_present", "users", type_="check")
    op.alter_column("users", "email", existing_type=sa.Text(), nullable=False)
    op.execute(sa.text("update users set email = lower(email)"))
    op.create_index("users_email", "users", [sa.text("lower(email)")], unique=True)

    op.add_column(
        "subjects",
        sa.Column("status", sa.Text(), server_default=sa.text("'черновик'"), nullable=False),
    )
    op.create_check_constraint(
        "subjects_status",
        "subjects",
        "status in ('черновик', 'действующая', 'архив')",
    )
    op.create_index(
        "subjects_passport_series_number",
        "subjects",
        ["passport_series_number"],
        unique=True,
        postgresql_where=sa.text("passport_series_number is not null"),
    )

    op.add_column(
        "rooms",
        sa.Column("name", sa.Text(), server_default=sa.text("'Новая комната'"), nullable=False),
    )
    op.add_column(
        "rooms",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.add_column(
        "rooms",
        sa.Column("last_action_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.execute(sa.text("update rooms set last_action_at = created_at"))

    op.execute(
        sa.text(
            "update matters set status_before_cancellation = 'согласование' "
            "where status_before_cancellation = 'подписано частью сторон'"
        )
    )
    op.execute(
        sa.text(
            "update matters set status = 'согласование', status_before_cancellation = null "
            "where status = 'подписано частью сторон'"
        )
    )
    op.drop_constraint("matters_status", "matters", type_="check")
    op.drop_constraint("matters_status_before_cancellation", "matters", type_="check")
    op.create_check_constraint(
        "matters_status",
        "matters",
        "status in ('согласование', 'заключено', 'отменено')",
    )
    op.create_check_constraint(
        "matters_status_before_cancellation",
        "matters",
        "status_before_cancellation is null or status_before_cancellation = 'согласование'",
    )
    op.add_column(
        "matters",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.add_column(
        "matters",
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )

    op.execute(sa.text("update document_versions set status = 'на принятии' where status = 'предложена'"))
    op.execute(
        sa.text(
            "update document_versions set status = 'снята' "
            "where status in ('отклонена', 'заменена следующей')"
        )
    )
    op.drop_constraint("document_versions_status", "document_versions", type_="check")
    op.create_check_constraint(
        "document_versions_status",
        "document_versions",
        "status in ('черновик', 'на принятии', 'принята', 'снята')",
    )

    op.execute(sa.text("delete from version_acceptances where decision = 'отклонила'"))
    op.drop_constraint("version_acceptances_decision", "version_acceptances", type_="check")
    op.create_check_constraint(
        "version_acceptances_decision",
        "version_acceptances",
        "decision = 'приняла'",
    )

    op.create_check_constraint(
        "residential_tenancy_terms_short_term",
        "residential_tenancy_terms",
        "starts_on is null or ends_on is null or "
        "(ends_on > starts_on and ends_on < starts_on + interval '1 year')",
    )

    op.create_table(
        "property_objects",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("category", sa.Text(), nullable=False),
        sa.Column("object_type", sa.Text(), nullable=False),
        sa.Column("cadastral_number", sa.Text(), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("extra_characteristics", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("status", sa.Text(), server_default=sa.text("'черновик'"), nullable=False),
        sa.Column("owner_user_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("category = 'недвижимое имущество'", name="property_objects_category"),
        sa.CheckConstraint(
            "object_type in ('квартира', 'жилая комната', 'жилой дом')",
            name="property_objects_type",
        ),
        sa.CheckConstraint("status in ('черновик', 'действующая', 'архив')", name="property_objects_status"),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "property_object_snapshots",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("version_id", sa.Uuid(), nullable=False),
        sa.Column("property_object_id", sa.Uuid(), nullable=True),
        sa.Column("category", sa.Text(), nullable=False),
        sa.Column("object_type", sa.Text(), nullable=False),
        sa.Column("cadastral_number", sa.Text(), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("extra_characteristics", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["property_object_id"], ["property_objects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["version_id"], ["document_versions.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("version_id", name="property_object_snapshots_version"),
    )
    op.create_table(
        "card_shares",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("subject_id", sa.Uuid(), nullable=True),
        sa.Column("property_object_id", sa.Uuid(), nullable=True),
        sa.Column("recipient_user_id", sa.Uuid(), nullable=False),
        sa.Column("mode", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "(subject_id is not null and property_object_id is null) "
            "or (subject_id is null and property_object_id is not null)",
            name="card_shares_one_card",
        ),
        sa.CheckConstraint("mode in ('сразу', 'только с согласия')", name="card_shares_mode"),
        sa.ForeignKeyConstraint(["property_object_id"], ["property_objects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["recipient_user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "card_shares_subject_recipient",
        "card_shares",
        ["subject_id", "recipient_user_id"],
        unique=True,
        postgresql_where=sa.text("subject_id is not null"),
    )
    op.create_index(
        "card_shares_object_recipient",
        "card_shares",
        ["property_object_id", "recipient_user_id"],
        unique=True,
        postgresql_where=sa.text("property_object_id is not null"),
    )


def downgrade() -> None:
    op.drop_index("card_shares_object_recipient", table_name="card_shares")
    op.drop_index("card_shares_subject_recipient", table_name="card_shares")
    op.drop_table("card_shares")
    op.drop_table("property_object_snapshots")
    op.drop_table("property_objects")

    op.drop_constraint("residential_tenancy_terms_short_term", "residential_tenancy_terms", type_="check")

    op.drop_constraint("version_acceptances_decision", "version_acceptances", type_="check")
    op.create_check_constraint(
        "version_acceptances_decision",
        "version_acceptances",
        "decision in ('приняла', 'отклонила')",
    )

    op.execute(sa.text("update document_versions set status = 'предложена' where status = 'на принятии'"))
    op.execute(sa.text("update document_versions set status = 'заменена следующей' where status = 'снята'"))
    op.drop_constraint("document_versions_status", "document_versions", type_="check")
    op.create_check_constraint(
        "document_versions_status",
        "document_versions",
        "status in ('черновик', 'предложена', 'принята', 'отклонена', 'заменена следующей')",
    )

    op.drop_column("matters", "updated_at")
    op.drop_column("matters", "created_at")
    op.drop_constraint("matters_status_before_cancellation", "matters", type_="check")
    op.drop_constraint("matters_status", "matters", type_="check")
    op.create_check_constraint(
        "matters_status",
        "matters",
        "status in ('согласование', 'подписано частью сторон', 'заключено', 'отменено')",
    )
    op.create_check_constraint(
        "matters_status_before_cancellation",
        "matters",
        "status_before_cancellation is null or status_before_cancellation in "
        "('согласование', 'подписано частью сторон')",
    )

    op.drop_column("rooms", "last_action_at")
    op.drop_column("rooms", "created_at")
    op.drop_column("rooms", "name")

    op.drop_index("subjects_passport_series_number", table_name="subjects")
    op.drop_constraint("subjects_status", "subjects", type_="check")
    op.drop_column("subjects", "status")

    op.drop_index("users_email", table_name="users")
    op.alter_column("users", "email", existing_type=sa.Text(), nullable=True)
    op.create_check_constraint(
        "users_contact_present",
        "users",
        "phone is not null or email is not null",
    )
