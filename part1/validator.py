from typing import Dict, List, Any


def _is_digits_only(value: str) -> bool:
    return value.isdigit()


def _is_valid_time(value: str) -> bool:
    # Expect HH:MM with 00-23 and 00-59.
    parts = value.split(":")
    if len(parts) != 2:
        return False
    hour, minute = parts
    if not (hour.isdigit() and minute.isdigit()):
        return False
    h = int(hour)
    m = int(minute)
    return 0 <= h <= 23 and 0 <= m <= 59


def _validate_date_field(name: str, date_obj: Any, errors: List[str]) -> None:
    # If the date field is missing, treat it as empty (no error).
    if date_obj is None:
        return

    # Date is expected to be a dict with day, month, year as strings.
    if not isinstance(date_obj, dict):
        errors.append(f"{name} must be an object with day, month, and year.")
        return

    day = (date_obj.get("day") or "").strip()
    month = (date_obj.get("month") or "").strip()
    year = (date_obj.get("year") or "").strip()

    # All empty is allowed.
    if not day and not month and not year:
        return

    # Partially filled is an error.
    if not (day and month and year):
        errors.append(f"{name} is partially filled. Please provide day, month, and year or leave all empty.")
        return

    # All filled: check digits and ranges.
    if not (day.isdigit() and month.isdigit() and year.isdigit()):
        errors.append(f"{name} must contain only digits for day, month, and year.")
        return

    d = int(day)
    m = int(month)
    y = int(year)

    if not (1 <= d <= 31):
        errors.append(f"{name} day must be between 1 and 31.")
    if not (1 <= m <= 12):
        errors.append(f"{name} month must be between 1 and 12.")
    if not (1900 <= y <= 2100):
        errors.append(f"{name} year must be between 1900 and 2100.")


def validate_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate the extracted JSON payload.
    Returns a simple report with is_valid, errors, and warnings.
    """
    errors: List[str] = []
    warnings: List[str] = []

    # Required text fields.
    first_name = (payload.get("firstName") or "").strip()
    last_name = (payload.get("lastName") or "").strip()
    id_number = (payload.get("idNumber") or "").strip()

    if not first_name:
        errors.append("firstName is required and cannot be empty.")
    if not last_name:
        errors.append("lastName is required and cannot be empty.")
    if not id_number:
        errors.append("idNumber is required and cannot be empty.")

    # Date fields: check for partial and ranges.
    _validate_date_field("dateOfBirth", payload.get("dateOfBirth"), errors)
    _validate_date_field("dateOfInjury", payload.get("dateOfInjury"), errors)
    _validate_date_field("formFillingDate", payload.get("formFillingDate"), errors)
    _validate_date_field(
        "formReceiptDateAtClinic",
        payload.get("formReceiptDateAtClinic"),
        errors,
    )

    # Warnings.
    # idNumber: digits and length 9.
    if id_number:
        if not _is_digits_only(id_number):
            warnings.append("idNumber should contain only digits.")
        else:
            if len(id_number) != 9:
                warnings.append("idNumber should be exactly 9 digits long.")

    # timeOfInjury: HH:MM format.
    time_of_injury = (payload.get("timeOfInjury") or "").strip()
    if time_of_injury and not _is_valid_time(time_of_injury):
        warnings.append("timeOfInjury should be in HH:MM format (00-23 for hours, 00-59 for minutes).")

    # Address warnings.
    address = payload.get("address") or {}
    if isinstance(address, dict):
        city = (address.get("city") or "").strip()
        street = (address.get("street") or "").strip()
        if not city:
            warnings.append("address.city is empty.")
        if not street:
            warnings.append("address.street is empty.")

    # Other content warnings.
    accident_description = (payload.get("accidentDescription") or "").strip()
    if not accident_description:
        warnings.append("accidentDescription is empty.")

    injured_body_part = (payload.get("injuredBodyPart") or "").strip()
    if not injured_body_part:
        warnings.append("injuredBodyPart is empty.")

    is_valid = len(errors) == 0

    return {
        "is_valid": is_valid,
        "errors": errors,
        "warnings": warnings,
    }


