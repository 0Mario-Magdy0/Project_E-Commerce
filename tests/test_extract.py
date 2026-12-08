from src.config import get_input_path
from src.extract import extract_from_file
from src.validate.validators import validate_and_split, validate_schema


def test_dataset_has_expected_shape():
    df = extract_from_file(get_input_path())
    assert df.shape == (9800, 18)
    validate_schema(df)


def test_dataset_reconciliation():
    df = extract_from_file(get_input_path())
    clean, rejected = validate_and_split(df)
    assert len(clean) + len(rejected) == len(df)
    assert len(clean) == 9799
    assert len(rejected) == 1
