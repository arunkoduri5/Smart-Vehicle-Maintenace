from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Text = Annotated[str, Field(min_length=1, max_length=120)]
Odometer = Annotated[int, Field(strict=True, ge=0, le=10000000)]
Money = Annotated[Decimal, Field(ge=0, le=10000000, max_digits=10, decimal_places=2, allow_inf_nan=False)]

class Input(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

class Credentials(Input):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=10, max_length=128)

    @field_validator('email')
    @classmethod
    def valid_email(cls, value):
        value = value.lower()
        if value.count('@') != 1 or ' ' in value or '.' not in value.split('@')[-1]:
            raise ValueError('Enter a valid email address')
        return value

    @field_validator('password', mode='before')
    @classmethod
    def preserve_password(cls, value):
        # Global string trimming must not silently change passwords.
        if isinstance(value, str) and value != value.strip():
            raise ValueError('Password cannot start or end with whitespace')
        return value

class Register(Credentials):
    name: Text

class Vehicle(Input):
    registration_number: str = Field(min_length=3, max_length=24, pattern=r'^[A-Za-z0-9 -]+$')
    brand: Text
    model: Text
    fuel_type: Literal['petrol','diesel','cng','hybrid']
    current_odometer: Odometer
    color: str = Field(default='#245673', pattern=r'^#[0-9a-fA-F]{6}$')
    viewer_model: str | None = None

    @field_validator('registration_number')
    @classmethod
    def normalize(cls, value):
        normalized = value.replace(' ', '').replace('-', '').upper()
        if len(normalized) < 3:
            raise ValueError('Registration must contain at least three letters or digits')
        return normalized

    @model_validator(mode='after')
    def supported_units(self):
        from .catalog import BY_ID, matching_model
        match = matching_model(self.brand, self.model)
        if self.viewer_model is not None and (self.viewer_model not in BY_ID or self.viewer_model != match):
            raise ValueError('The 3D model must match the vehicle manufacturer and model')
        self.viewer_model = match
        if self.fuel_type == 'cng':
            raise ValueError('CNG uses kg; this litre-based version supports petrol, diesel and hybrid only')
        return self

class Appearance(Input):
    color: str = Field(pattern=r'^#[0-9a-fA-F]{6}$')

class OdometerUpdate(Input):
    current_odometer: Odometer

class Dated(Input):
    date: date
    odometer: Odometer

    @field_validator('date')
    @classmethod
    def no_future(cls, value):
        if value > date.today():
            raise ValueError('Record date cannot be in the future')
        return value

class Fuel(Dated):
    litres: Decimal = Field(gt=0, le=1000, max_digits=7, decimal_places=3, allow_inf_nan=False)
    price_per_litre: Decimal = Field(gt=0, le=10000, max_digits=7, decimal_places=2, allow_inf_nan=False)
    is_full_tank: bool = Field(strict=True)

class Service(Dated):
    service_type: Text
    cost: Money
    notes: str = Field(default='', max_length=2000)
    schedule_id: int | None = Field(default=None, gt=0)

class Schedule(Input):
    service_type: Text
    due_date: date | None = None
    due_odometer: Odometer | None = None

    @model_validator(mode='after')
    def has_trigger(self):
        if self.due_date is None and self.due_odometer is None:
            raise ValueError('Specify due_date or due_odometer, or both')
        return self
