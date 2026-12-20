"""U.S. geography codes used by the platform.

* United States: ``US``
* States (50 + DC): ``US-<postal>``, e.g. ``US-CA``. Census uses FIPS codes, FHFA uses
  postal abbreviations; both map here.
* Metro areas: ``MSA-<CBSA code>``, e.g. ``MSA-31080``. FHFA publishes its largest metros by
  metropolitan division instead (``MSA-<division code>``, level ``metro_division``).
"""
from __future__ import annotations

# FIPS -> (postal, name)
STATES: dict[str, tuple[str, str]] = {
    "01": ("AL", "Alabama"), "02": ("AK", "Alaska"), "04": ("AZ", "Arizona"), "05": ("AR", "Arkansas"),
    "06": ("CA", "California"), "08": ("CO", "Colorado"), "09": ("CT", "Connecticut"), "10": ("DE", "Delaware"),
    "11": ("DC", "District of Columbia"), "12": ("FL", "Florida"), "13": ("GA", "Georgia"), "15": ("HI", "Hawaii"),
    "16": ("ID", "Idaho"), "17": ("IL", "Illinois"), "18": ("IN", "Indiana"), "19": ("IA", "Iowa"),
    "20": ("KS", "Kansas"), "21": ("KY", "Kentucky"), "22": ("LA", "Louisiana"), "23": ("ME", "Maine"),
    "24": ("MD", "Maryland"), "25": ("MA", "Massachusetts"), "26": ("MI", "Michigan"), "27": ("MN", "Minnesota"),
    "28": ("MS", "Mississippi"), "29": ("MO", "Missouri"), "30": ("MT", "Montana"), "31": ("NE", "Nebraska"),
    "32": ("NV", "Nevada"), "33": ("NH", "New Hampshire"), "34": ("NJ", "New Jersey"), "35": ("NM", "New Mexico"),
    "36": ("NY", "New York"), "37": ("NC", "North Carolina"), "38": ("ND", "North Dakota"), "39": ("OH", "Ohio"),
    "40": ("OK", "Oklahoma"), "41": ("OR", "Oregon"), "42": ("PA", "Pennsylvania"), "44": ("RI", "Rhode Island"),
    "45": ("SC", "South Carolina"), "46": ("SD", "South Dakota"), "47": ("TN", "Tennessee"), "48": ("TX", "Texas"),
    "49": ("UT", "Utah"), "50": ("VT", "Vermont"), "51": ("VA", "Virginia"), "53": ("WA", "Washington"),
    "54": ("WV", "West Virginia"), "55": ("WI", "Wisconsin"), "56": ("WY", "Wyoming"),
}
POSTAL_TO_FIPS = {postal: fips for fips, (postal, _) in STATES.items()}


def state_code(postal: str) -> str:
    return f"US-{postal.upper()}"


def metro_code(cbsa: str) -> str:
    return f"MSA-{cbsa}"


def state_name(postal: str) -> str | None:
    f = POSTAL_TO_FIPS.get(postal.upper())
    return STATES[f][1] if f else None


# Metropolitan division -> metropolitan statistical area (CBSA) it belongs to, under the
# July 2023 OMB delineations (OMB Bulletin 23-01), which FHFA's HPI uses. Reference
# geography, not data: it only links a division's own series to its metro in the UI.
# https://www.census.gov/geographies/reference-files/time-series/demo/metro-micro/delineation-files.html
DIVISION_PARENT_2023: dict[str, str] = {
    # Atlanta-Sandy Springs-Roswell, GA
    "12054": "12060", "31924": "12060",
    # Boston-Cambridge-Newton, MA-NH
    "14454": "14460", "15764": "14460", "40484": "14460",
    # Chicago-Naperville-Elgin, IL-IN
    "16984": "16980", "20994": "16980", "29404": "16980", "29414": "16980",
    # Dallas-Fort Worth-Arlington, TX
    "19124": "19100", "23104": "19100",
    # Detroit-Warren-Dearborn, MI
    "19804": "19820", "47664": "19820",
    # Los Angeles-Long Beach-Anaheim, CA
    "11244": "31080", "31084": "31080",
    # Miami-Fort Lauderdale-West Palm Beach, FL
    "22744": "33100", "33124": "33100", "48424": "33100",
    # New York-Newark-Jersey City, NY-NJ
    "29484": "35620", "35004": "35620", "35084": "35620", "35614": "35620",
    # Philadelphia-Camden-Wilmington, PA-NJ-DE-MD
    "15804": "37980", "33874": "37980", "37964": "37980", "48864": "37980",
    # San Francisco-Oakland-Fremont, CA
    "36084": "41860", "41884": "41860", "42034": "41860",
    # Seattle-Tacoma-Bellevue, WA
    "21794": "42660", "42644": "42660", "45104": "42660",
    # Tampa-St. Petersburg-Clearwater, FL
    "41304": "45300", "45294": "45300",
    # Washington-Arlington-Alexandria, DC-VA-MD-WV
    "11694": "47900", "23224": "47900", "47764": "47900",
}


def division_parent(division: str) -> str | None:
    p = DIVISION_PARENT_2023.get(division)
    return metro_code(p) if p else None
