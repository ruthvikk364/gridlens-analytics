import enum
import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, Enum, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, relationship


class DetectionMethod(str, enum.Enum):
    RULE = "RULE"
    STATISTICAL = "STATISTICAL"
    ML = "ML"


class AnomalyType(str, enum.Enum):
    SUDDEN_DROP = "SUDDEN_DROP"
    ZERO_LOAD = "ZERO_LOAD"
    REVERSE_FLOW = "REVERSE_FLOW"
    PEER_OUTLIER = "PEER_OUTLIER"
    PATTERN = "PATTERN"


class FlagStatus(str, enum.Enum):
    NEW = "NEW"
    INVESTIGATING = "INVESTIGATING"
    CONFIRMED = "CONFIRMED"
    FALSE_POSITIVE = "FALSE_POSITIVE"


class Base(DeclarativeBase):
    pass


class MeterType(str, enum.Enum):
    FEEDER = "FEEDER"
    DT = "DT"
    CONSUMER = "CONSUMER"


class MeterStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    FAULTY = "FAULTY"
    REMOVED = "REMOVED"


class IssueType(str, enum.Enum):
    MISSING = "MISSING"
    DUPLICATE = "DUPLICATE"
    OUT_OF_RANGE = "OUT_OF_RANGE"
    GAP = "GAP"


class ActionTaken(str, enum.Enum):
    INTERPOLATED = "INTERPOLATED"
    FLAGGED = "FLAGGED"
    DROPPED = "DROPPED"


class UserRole(str, enum.Enum):
    ADMIN = "ADMIN"
    ANALYST = "ANALYST"
    VIEWER = "VIEWER"


class User(Base):
    __tablename__ = "users"
    user_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255))
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.tenant_id"), nullable=False)
    role = Column(Enum(UserRole), default=UserRole.VIEWER)
    is_active = Column(Integer, default=1)
    created_at = Column(DateTime, default=datetime.utcnow)


class Tenant(Base):
    __tablename__ = "tenants"
    tenant_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    state = Column(String(100), nullable=False)
    contract_details = Column(JSONB, default={})
    meter_count = Column(Integer, default=0)
    onboarded_at = Column(DateTime, default=datetime.utcnow)
    meters = relationship("Meter", back_populates="tenant")
    feeders = relationship("Feeder", back_populates="tenant")


class Feeder(Base):
    __tablename__ = "feeders"
    feeder_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.tenant_id"), nullable=False)
    feeder_name = Column(String(255), nullable=False)
    substation_id = Column(String(100))
    circle = Column(String(100))
    division = Column(String(100))
    subdivision = Column(String(100))
    rated_capacity_kva = Column(Float)
    tenant = relationship("Tenant", back_populates="feeders")
    transformers = relationship("Transformer", back_populates="feeder")


class Transformer(Base):
    __tablename__ = "transformers"
    dt_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.tenant_id"), nullable=False)
    feeder_id = Column(UUID(as_uuid=True), ForeignKey("feeders.feeder_id"), nullable=False)
    dt_name = Column(String(255), nullable=False)
    rated_capacity_kva = Column(Float)
    lat = Column(Float)
    lng = Column(Float)
    consumer_count = Column(Integer, default=0)
    feeder = relationship("Feeder", back_populates="transformers")


class Meter(Base):
    __tablename__ = "meters"
    meter_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.tenant_id"), nullable=False)
    meter_serial = Column(String(100), nullable=False)
    meter_type = Column(Enum(MeterType), nullable=False)
    location_lat = Column(Float)
    location_lng = Column(Float)
    feeder_id = Column(UUID(as_uuid=True), ForeignKey("feeders.feeder_id"))
    dt_id = Column(UUID(as_uuid=True), ForeignKey("transformers.dt_id"))
    consumer_id = Column(String(100))
    install_date = Column(DateTime)
    status = Column(Enum(MeterStatus), default=MeterStatus.ACTIVE)
    tenant = relationship("Tenant", back_populates="meters")
    __table_args__ = (UniqueConstraint("tenant_id", "meter_serial", name="uq_tenant_meter_serial"),)


class MeterReading(Base):
    __tablename__ = "meter_readings"
    time = Column(DateTime, primary_key=True, nullable=False)
    meter_id = Column(UUID(as_uuid=True), ForeignKey("meters.meter_id"), primary_key=True, nullable=False)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.tenant_id"), nullable=False)
    kwh_import = Column(Float)
    kwh_export = Column(Float)
    voltage_avg = Column(Float)
    current_avg = Column(Float)
    frequency = Column(Float)
    power_factor = Column(Float)
    quality_score = Column(Integer, default=100)
    raw_source = Column(String(10))


class DataQualityLog(Base):
    __tablename__ = "data_quality_log"
    log_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    meter_id = Column(UUID(as_uuid=True), ForeignKey("meters.meter_id"), nullable=False)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.tenant_id"), nullable=False)
    time_range_start = Column(DateTime, nullable=False)
    time_range_end = Column(DateTime, nullable=False)
    issue_type = Column(Enum(IssueType), nullable=False)
    records_affected = Column(Integer, default=0)
    action_taken = Column(Enum(ActionTaken), nullable=False)


class WebhookConfig(Base):
    __tablename__ = "webhook_configs"
    webhook_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.tenant_id"), nullable=False)
    url = Column(String(500), nullable=False)
    events = Column(JSONB, default=[])  # ["theft.high_confidence", "quality.meter_offline", "losses.spike"]
    is_active = Column(Integer, default=1)
    created_at = Column(DateTime, default=datetime.utcnow)


class TheftFlag(Base):
    __tablename__ = "theft_flags"
    flag_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    meter_id = Column(UUID(as_uuid=True), ForeignKey("meters.meter_id"), nullable=False)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.tenant_id"), nullable=False)
    detected_at = Column(DateTime, default=datetime.utcnow)
    detection_method = Column(Enum(DetectionMethod), nullable=False)
    anomaly_type = Column(Enum(AnomalyType), nullable=False)
    confidence_score = Column(Integer, nullable=False)  # 0-100
    estimated_loss_kwh = Column(Float, default=0.0)
    estimated_loss_inr = Column(Float, default=0.0)
    status = Column(Enum(FlagStatus), default=FlagStatus.NEW)
    resolved_at = Column(DateTime, nullable=True)
    evidence = Column(JSONB, default={})  # Store evidence data for investigation UI
