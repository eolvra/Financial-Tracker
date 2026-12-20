"""Connector registry. A source's catalog entry stays "planned" until its connector has been
verified against the live API (see sources.yaml)."""
from app.connectors.base import Connector, ConnectorError, ConnectorNotConfigured, FetchResult
from app.connectors.bea import BeaConnector
from app.connectors.bls import BlsConnector
from app.connectors.census import CensusConnector
from app.connectors.census_acs import CensusAcsConnector
from app.connectors.fhfa import FhfaConnector
from app.connectors.fred import FredConnector
from app.connectors.treasury import TreasuryConnector
from app.connectors.worldbank import WorldBankConnector

CONNECTORS: dict[str, type] = {
    "fred": FredConnector,
    "bls": BlsConnector,
    "treasury": TreasuryConnector,
    "bea": BeaConnector,
    "census": CensusConnector,
    "census_acs": CensusAcsConnector,
    "fhfa": FhfaConnector,
    "worldbank": WorldBankConnector,
}


def get_connector(source_code: str) -> Connector:
    try:
        return CONNECTORS[source_code]()
    except KeyError as exc:
        raise ConnectorNotConfigured(f"No connector implemented for source '{source_code}' yet") from exc


__all__ = ["CONNECTORS", "Connector", "ConnectorError", "ConnectorNotConfigured", "FetchResult", "get_connector"]
