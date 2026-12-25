from decimal import Decimal
import pytest

from apps.fuel.importer import identify_country, import_fuel_dataset
from apps.fuel.models import FuelPriceObservation, FuelStation


def test_identify_country_us_and_ca():
    assert identify_country("WA") == "US"
    assert identify_country("tx") == "US"
    assert identify_country("ON") == "CA"
    assert identify_country("bc") == "CA"
    with pytest.raises(ValueError, match="Unknown state/province code"):
        identify_country("ZZ")


def test_missing_columns_raises_value_error(make_excel_file):
    path = make_excel_file(
        rows=[[1, "Station A", "123 Main", "Seattle", "WA", 10]],
        headers=["OPIS Truckstop ID", "Truckstop Name", "Address", "City", "State", "Rack ID"],
    )
    with pytest.raises(ValueError, match="Missing columns"):
        import_fuel_dataset(path)


@pytest.mark.django_db
def test_importer_deduplicates_and_is_idempotent(make_excel_file):
    rows = [
        [101, "Love's #1", "I-90 Exit 1", "Seattle", "WA", 500, "3.459"],
        [101, "Love's #1", "I-90 Exit 1", "Seattle", "WA", 500, "3.459"],  # exact duplicate
        [101, "Loves Travel Stop", "I-90 Exit 1", "Seattle", "WA", 500, "3.559"],  # second price & name variant
        [202, "Petro Canada", "Hwy 401", "London", "ON", 600, "1.659"],
    ]
    path = make_excel_file(rows=rows)

    report1 = import_fuel_dataset(path)
    assert report1.rows_read == 4
    assert report1.duplicates_skipped == 1
    assert report1.stations_created == 2
    assert report1.observations_created == 3

    us_station = FuelStation.objects.get(opis_id=101, country_code="US")
    ca_station = FuelStation.objects.get(opis_id=202, country_code="CA")
    assert set(us_station.name_variants) == {"Love's #1", "Loves Travel Stop"}
    assert ca_station.country_code == "CA"
    assert us_station.price_observations.count() == 2

    # Re-importing the exact same file creates no duplicates
    report2 = import_fuel_dataset(path)
    assert report2.stations_created == 0
    assert report2.observations_created == 0
    assert FuelStation.objects.count() == 2
    assert FuelPriceObservation.objects.count() == 3


@pytest.mark.django_db
@pytest.mark.parametrize("bad_price", ["0", "-2.5", "not-a-number"])
def test_importer_rejects_invalid_prices(make_excel_file, bad_price):
    path = make_excel_file(
        rows=[[101, "Station A", "123 Main", "Seattle", "WA", 10, bad_price]]
    )
    with pytest.raises(ValueError, match="Invalid"):
        import_fuel_dataset(path)
