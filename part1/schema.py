from pydantic import BaseModel, Field


class DateFields(BaseModel):
    day: str = ""
    month: str = ""
    year: str = ""


class Address(BaseModel):
    street: str = ""
    houseNumber: str = ""
    entrance: str = ""
    apartment: str = ""
    city: str = ""
    postalCode: str = ""
    poBox: str = ""


class MedicalInstitutionFields(BaseModel):
    healthFundMember: str = ""
    natureOfAccident: str = ""
    medicalDiagnoses: str = ""


class FormPayload(BaseModel):
    lastName: str = ""
    firstName: str = ""
    idNumber: str = ""
    gender: str = ""
    dateOfBirth: DateFields = Field(default_factory=DateFields)
    address: Address = Field(default_factory=Address)
    landlinePhone: str = ""
    mobilePhone: str = ""
    jobType: str = ""
    dateOfInjury: DateFields = Field(default_factory=DateFields)
    timeOfInjury: str = ""
    accidentLocation: str = ""
    accidentAddress: str = ""
    accidentDescription: str = ""
    injuredBodyPart: str = ""
    signature: str = ""
    formFillingDate: DateFields = Field(default_factory=DateFields)
    formReceiptDateAtClinic: DateFields = Field(default_factory=DateFields)
    medicalInstitutionFields: MedicalInstitutionFields = Field(default_factory=MedicalInstitutionFields)


def empty_payload() -> dict:
    """
    Helper that returns a plain dict with all fields present
    and all values set to empty strings (or nested empty strings).
    """
    return FormPayload().model_dump()


