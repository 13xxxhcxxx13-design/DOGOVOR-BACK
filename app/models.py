import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def _uuid() -> Mapped[uuid.UUID]:
    return mapped_column(Uuid, primary_key=True, server_default=text("gen_random_uuid()"))


class User(Base):
    __tablename__ = "users"
    __table_args__ = (Index("users_email", text("lower(email)"), unique=True),)

    id: Mapped[uuid.UUID] = _uuid()
    phone: Mapped[str | None] = mapped_column(Text)
    email: Mapped[str] = mapped_column(Text, nullable=False)
    display_name: Mapped[str] = mapped_column(Text, nullable=False)


class Subject(Base):
    __tablename__ = "subjects"
    __table_args__ = (
        CheckConstraint("kind in ('физическое лицо', 'юридическое лицо')", name="subjects_kind"),
        CheckConstraint(
            "kind = 'физическое лицо' or is_individual_entrepreneur = false",
            name="subjects_entrepreneur_is_person",
        ),
        CheckConstraint("status in ('черновик', 'действующая', 'архив')", name="subjects_status"),
        Index(
            "subjects_passport_series_number",
            "passport_series_number",
            unique=True,
            postgresql_where=text("passport_series_number is not null"),
        ),
    )

    id: Mapped[uuid.UUID] = _uuid()
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    is_individual_entrepreneur: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    inn: Mapped[str | None] = mapped_column(Text)
    last_name: Mapped[str | None] = mapped_column(Text)
    first_name: Mapped[str | None] = mapped_column(Text)
    patronymic: Mapped[str | None] = mapped_column(Text)
    birth_date: Mapped[date | None] = mapped_column(Date)
    birth_place: Mapped[str | None] = mapped_column(Text)
    passport_series_number: Mapped[str | None] = mapped_column(Text)
    passport_issued_by: Mapped[str | None] = mapped_column(Text)
    passport_issued_on: Mapped[date | None] = mapped_column(Date)
    passport_department_code: Mapped[str | None] = mapped_column(Text)
    registration_address: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'черновик'"))
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    account_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    invitation_phone: Mapped[str | None] = mapped_column(Text)
    invitation_email: Mapped[str | None] = mapped_column(Text)


class Room(Base):
    __tablename__ = "rooms"

    id: Mapped[uuid.UUID] = _uuid()
    name: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'Новая комната'"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    last_action_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    members: Mapped[list["RoomMember"]] = relationship(back_populates="room")


class RoomMember(Base):
    __tablename__ = "room_members"
    __table_args__ = (
        UniqueConstraint("room_id", "user_id", name="room_members_room_user"),
        CheckConstraint("role in ('организатор', 'участник')", name="room_members_role"),
        CheckConstraint("role <> 'организатор' or is_moderator", name="room_members_organizer_is_moderator"),
    )

    id: Mapped[uuid.UUID] = _uuid()
    room_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rooms.id"), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    role: Mapped[str] = mapped_column(Text, nullable=False)
    is_moderator: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))

    room: Mapped[Room] = relationship(back_populates="members")


class LegalRelationshipKind(Base):
    __tablename__ = "legal_relationship_kinds"
    __table_args__ = (UniqueConstraint("type_name", name="legal_relationship_kinds_type_name"),)

    id: Mapped[uuid.UUID] = _uuid()
    group_name: Mapped[str] = mapped_column(Text, nullable=False)
    type_name: Mapped[str] = mapped_column(Text, nullable=False)


class Matter(Base):
    __tablename__ = "matters"
    __table_args__ = (
        UniqueConstraint("id", "room_id", name="matters_id_room"),
        CheckConstraint(
            "(parent_matter_id is null and amendment_number is null) "
            "or (parent_matter_id is not null and amendment_number is not null)",
            name="matters_amendment_pair",
        ),
        CheckConstraint(
            "status in ('согласование', 'заключено', 'отменено')",
            name="matters_status",
        ),
        CheckConstraint(
            "(status = 'отменено' and status_before_cancellation is not null) "
            "or (status <> 'отменено' and status_before_cancellation is null)",
            name="matters_cancellation_status",
        ),
        CheckConstraint(
            "status_before_cancellation is null or status_before_cancellation = 'согласование'",
            name="matters_status_before_cancellation",
        ),
    )

    id: Mapped[uuid.UUID] = _uuid()
    room_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rooms.id"), nullable=False)
    kind_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("legal_relationship_kinds.id"), nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    status_before_cancellation: Mapped[str | None] = mapped_column(Text)
    parent_matter_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("matters.id"))
    amendment_number: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Party(Base):
    __tablename__ = "parties"
    __table_args__ = (
        CheckConstraint(
            "acts_personally = false or ("
            "representative_subject_id is null and power_of_attorney_on is null "
            "and power_of_attorney_notarized is null and notary_full_name is null "
            "and notarial_act_number is null)",
            name="parties_personal_has_no_representative",
        ),
    )

    id: Mapped[uuid.UUID] = _uuid()
    matter_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("matters.id"), nullable=False)
    subject_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("subjects.id"), nullable=False)
    role: Mapped[str] = mapped_column(Text, nullable=False)
    acts_personally: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    representative_subject_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("subjects.id"))
    power_of_attorney_on: Mapped[date | None] = mapped_column(Date)
    power_of_attorney_notarized: Mapped[bool | None] = mapped_column(Boolean)
    notary_full_name: Mapped[str | None] = mapped_column(Text)
    notarial_act_number: Mapped[str | None] = mapped_column(Text)


class DocumentVersion(Base):
    __tablename__ = "document_versions"
    __table_args__ = (
        UniqueConstraint("matter_id", "number", name="document_versions_matter_number"),
        CheckConstraint(
            "status in ('черновик', 'на принятии', 'принята', 'снята')",
            name="document_versions_status",
        ),
    )

    id: Mapped[uuid.UUID] = _uuid()
    matter_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("matters.id"), nullable=False)
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class VersionAcceptance(Base):
    __tablename__ = "version_acceptances"
    __table_args__ = (
        UniqueConstraint("version_id", "party_id", name="version_acceptances_version_party"),
        CheckConstraint("decision = 'приняла'", name="version_acceptances_decision"),
    )

    id: Mapped[uuid.UUID] = _uuid()
    version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("document_versions.id"), nullable=False)
    party_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("parties.id"), nullable=False)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    decision: Mapped[str] = mapped_column(Text, nullable=False)


class PartySnapshot(Base):
    __tablename__ = "party_snapshots"
    __table_args__ = (UniqueConstraint("version_id", "party_id", name="party_snapshots_version_party"),)

    id: Mapped[uuid.UUID] = _uuid()
    version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("document_versions.id"), nullable=False)
    party_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("parties.id"), nullable=False)
    subject_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("subjects.id"), nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    is_individual_entrepreneur: Mapped[bool] = mapped_column(Boolean, nullable=False)
    inn: Mapped[str | None] = mapped_column(Text)
    last_name: Mapped[str | None] = mapped_column(Text)
    first_name: Mapped[str | None] = mapped_column(Text)
    patronymic: Mapped[str | None] = mapped_column(Text)
    birth_date: Mapped[date | None] = mapped_column(Date)
    birth_place: Mapped[str | None] = mapped_column(Text)
    passport_series_number: Mapped[str | None] = mapped_column(Text)
    passport_issued_by: Mapped[str | None] = mapped_column(Text)
    passport_issued_on: Mapped[date | None] = mapped_column(Date)
    passport_department_code: Mapped[str | None] = mapped_column(Text)
    registration_address: Mapped[str | None] = mapped_column(Text)
    role: Mapped[str] = mapped_column(Text, nullable=False)
    acts_personally: Mapped[bool] = mapped_column(Boolean, nullable=False)
    representative_subject_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("subjects.id"))
    representative_kind: Mapped[str | None] = mapped_column(Text)
    representative_is_individual_entrepreneur: Mapped[bool | None] = mapped_column(Boolean)
    representative_inn: Mapped[str | None] = mapped_column(Text)
    representative_last_name: Mapped[str | None] = mapped_column(Text)
    representative_first_name: Mapped[str | None] = mapped_column(Text)
    representative_patronymic: Mapped[str | None] = mapped_column(Text)
    representative_birth_date: Mapped[date | None] = mapped_column(Date)
    representative_birth_place: Mapped[str | None] = mapped_column(Text)
    representative_passport_series_number: Mapped[str | None] = mapped_column(Text)
    representative_passport_issued_by: Mapped[str | None] = mapped_column(Text)
    representative_passport_issued_on: Mapped[date | None] = mapped_column(Date)
    representative_passport_department_code: Mapped[str | None] = mapped_column(Text)
    representative_registration_address: Mapped[str | None] = mapped_column(Text)
    power_of_attorney_on: Mapped[date | None] = mapped_column(Date)
    power_of_attorney_notarized: Mapped[bool | None] = mapped_column(Boolean)
    notary_full_name: Mapped[str | None] = mapped_column(Text)
    notarial_act_number: Mapped[str | None] = mapped_column(Text)


class ResidentialTenancyTerms(Base):
    __tablename__ = "residential_tenancy_terms"
    __table_args__ = (
        CheckConstraint(
            "starts_on is null or ends_on is null or "
            "(ends_on > starts_on and ends_on < starts_on + interval '1 year')",
            name="residential_tenancy_terms_short_term",
        ),
    )

    version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("document_versions.id"), primary_key=True)
    address: Mapped[str | None] = mapped_column(Text)
    starts_on: Mapped[date | None] = mapped_column(Date)
    ends_on: Mapped[date | None] = mapped_column(Date)
    monthly_rent: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    deposit: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))


class MatterMaterial(Base):
    __tablename__ = "matter_materials"

    id: Mapped[uuid.UUID] = _uuid()
    matter_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("matters.id"), nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    uploaded_by_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    file_url: Mapped[str] = mapped_column(Text, nullable=False)


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        ForeignKeyConstraint(
            ["matter_id", "room_id"],
            ["matters.id", "matters.room_id"],
            name="messages_matter_in_room",
        ),
    )

    id: Mapped[uuid.UUID] = _uuid()
    room_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rooms.id"), nullable=False)
    matter_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    sender_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class MessageTextRevision(Base):
    __tablename__ = "message_text_revisions"

    id: Mapped[uuid.UUID] = _uuid()
    message_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("messages.id"), nullable=False)
    edited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    previous_text: Mapped[str] = mapped_column(Text, nullable=False)


class PropertyObject(Base):
    __tablename__ = "property_objects"
    __table_args__ = (
        CheckConstraint("category = 'недвижимое имущество'", name="property_objects_category"),
        CheckConstraint(
            "object_type in ('квартира', 'жилая комната', 'жилой дом')",
            name="property_objects_type",
        ),
        CheckConstraint("status in ('черновик', 'действующая', 'архив')", name="property_objects_status"),
    )

    id: Mapped[uuid.UUID] = _uuid()
    category: Mapped[str] = mapped_column(Text, nullable=False)
    object_type: Mapped[str] = mapped_column(Text, nullable=False)
    cadastral_number: Mapped[str | None] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(Text)
    extra_characteristics: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'черновик'"))
    owner_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)


class PropertyObjectSnapshot(Base):
    __tablename__ = "property_object_snapshots"
    __table_args__ = (UniqueConstraint("version_id", name="property_object_snapshots_version"),)

    id: Mapped[uuid.UUID] = _uuid()
    version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("document_versions.id"), nullable=False)
    property_object_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("property_objects.id", ondelete="SET NULL")
    )
    category: Mapped[str] = mapped_column(Text, nullable=False)
    object_type: Mapped[str] = mapped_column(Text, nullable=False)
    cadastral_number: Mapped[str | None] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(Text)
    extra_characteristics: Mapped[str | None] = mapped_column(Text)


class CardShare(Base):
    __tablename__ = "card_shares"
    __table_args__ = (
        CheckConstraint(
            "(subject_id is not null and property_object_id is null) "
            "or (subject_id is null and property_object_id is not null)",
            name="card_shares_one_card",
        ),
        CheckConstraint("mode in ('сразу', 'только с согласия')", name="card_shares_mode"),
        Index(
            "card_shares_subject_recipient",
            "subject_id",
            "recipient_user_id",
            unique=True,
            postgresql_where=text("subject_id is not null"),
        ),
        Index(
            "card_shares_object_recipient",
            "property_object_id",
            "recipient_user_id",
            unique=True,
            postgresql_where=text("property_object_id is not null"),
        ),
    )

    id: Mapped[uuid.UUID] = _uuid()
    subject_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("subjects.id"))
    property_object_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("property_objects.id", ondelete="CASCADE")
    )
    recipient_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    mode: Mapped[str] = mapped_column(Text, nullable=False)
