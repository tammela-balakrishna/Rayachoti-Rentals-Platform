"""Bounded, dependency-free parsing for administrator rental reference imports."""
import csv
import hashlib
import io
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator

MAX_ROWS = 100
MAX_CHARS = 256_000
REQUIRED = {"locality", "configuration", "monthly_rent_inr"}
# The collected reference CSV includes notes/provenance not stored in the current model.
NOT_STORED = {
    "deposit_status", "floor", "new_construction", "water_supply", "parking_spaces",
    "facing", "other_specs", "representative_photo_source_url", "photo_credit",
    "photo_description", "photo_license_url", "photo_label", "availability_status",
}
OPTIONAL = {"property_type", "furnishing", "bathrooms", "area_sqft", "deposit_inr",
            "source_url", "representative_image_url"}
ALLOWED = REQUIRED | OPTIONAL | {"source_platform"} | {"deposit_approximate", "rights_confirmed", "published", "listing_id"}


class BulkRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    format: Literal["csv", "json"]
    data: str = Field(min_length=1, max_length=MAX_CHARS)
    images: dict[int, str] = Field(default_factory=dict, max_length=15)
    publish: StrictBool = False
    confirm_rights: StrictBool = False

    @model_validator(mode="after")
    def publication_permission(self):
        if self.publish and not self.confirm_rights:
            raise ValueError("Confirm permission to publish the entire batch.")
        return self


def parse_rows(payload: BulkRequest):
    data = payload.data.removeprefix("\ufeff")
    if payload.format == "json":
        try:
            rows = json.loads(data)
        except (ValueError, RecursionError):
            raise ValueError("Invalid JSON. Supply an array of listing objects.") from None
        if not isinstance(rows, list):
            raise ValueError("JSON must contain an array of listing objects.")
    else:
        try:
            reader = csv.DictReader(io.StringIO(data, newline=""), strict=True)
            if not reader.fieldnames:
                raise ValueError("CSV header is required.")
            headers = [h.strip() for h in reader.fieldnames]
            if len(headers) != len(set(headers)) or not REQUIRED <= set(headers):
                raise ValueError("CSV requires unique headers and all three required fields.")
            reader.fieldnames = headers
            rows = []
            for row in reader:
                if len(rows) >= MAX_ROWS:
                    raise ValueError(f"Maximum {MAX_ROWS} records per import.")
                rows.append(row)
        except csv.Error:
            raise ValueError("Invalid CSV quoting or field length.") from None
    if not 1 <= len(rows) <= MAX_ROWS:
        raise ValueError(f"Supply 1–{MAX_ROWS} records per import.")
    return rows


def normalize(row, *, publish=False):
    if not isinstance(row, dict) or None in row:
        raise ValueError("Expected one object or a CSV row matching the header.")
    if set(row) - ALLOWED - NOT_STORED:
        raise ValueError("Unknown fields. Use the import template.")
    if not REQUIRED <= set(row):
        raise ValueError("Required fields: locality, configuration, monthly_rent_inr.")
    fields = {k: v for k, v in row.items() if k in ALLOWED and k != "listing_id"}
    if fields.get("source_platform") in ("", None):
        fields["source_platform"] = "Admin collected"
    for key in OPTIONAL:
        if fields.get(key) == "":
            fields[key] = None
    for key in ("deposit_approximate", "rights_confirmed", "published"):
        if fields.get(key) in ("", None):
            fields[key] = False
        elif isinstance(fields[key], str) and fields[key].strip().lower() in ("true", "false"):
            fields[key] = fields[key].strip().lower() == "true"
    if not publish and (fields.get("rights_confirmed") is not False or fields.get("published") is not False):
        raise ValueError("Use the batch publish option to import published references.")
    # Only the authenticated batch action, not spreadsheet flags, can grant publication.
    fields["rights_confirmed"] = publish
    fields["published"] = publish
    external_id = row.get("listing_id") or ""
    if not isinstance(external_id, str) or len(external_id) > 100:
        raise ValueError("listing_id must be a string of at most 100 characters.")
    return fields, external_id.strip(), sorted(set(row) & NOT_STORED)


def fingerprint(fields):
    return tuple(
        str(fields.get(key) if fields.get(key) is not None else "").strip().casefold()
        for key in sorted(REQUIRED | {"source_platform"} | (OPTIONAL - {"source_url", "representative_image_url"}) | {"deposit_approximate"})
    )


def source_key(fields, external_id):
    # Unique DB constraint guards concurrent duplicate submissions.
    if fields.get("source_url"):
        identity = ["url", fields["source_url"]]
    elif external_id:
        identity = ["id", fields["source_platform"], external_id.casefold()]
    else:
        identity = ["fields", *fingerprint(fields)]
    return "bulk-" + hashlib.sha256(json.dumps(identity, ensure_ascii=False).encode()).hexdigest()
