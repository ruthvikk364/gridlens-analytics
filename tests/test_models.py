from app.models import Base, Tenant, Meter, Feeder, Transformer, MeterReading, DataQualityLog, MeterType


def test_all_models_have_tablenames():
    tables = {cls.__tablename__ for cls in [Tenant, Meter, Feeder, Transformer, MeterReading, DataQualityLog]}
    assert tables == {"tenants", "meters", "feeders", "transformers", "meter_readings", "data_quality_log"}


def test_meter_reading_has_time_column():
    cols = {c.name for c in MeterReading.__table__.columns}
    assert "time" in cols
    assert "meter_id" in cols
    assert "quality_score" in cols


def test_meter_types_are_defined():
    assert MeterType.FEEDER.value == "FEEDER"
    assert MeterType.DT.value == "DT"
    assert MeterType.CONSUMER.value == "CONSUMER"
