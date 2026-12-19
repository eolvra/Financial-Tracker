"""Connector registry. Add new sources here once their connector is verified."""
from app.connectors.base import Connector, ConnectorError, ConnectorNotConfigured, FetchResult
from app.connectors.fred import FredConnector

CONNECTORS: dict[str, type] = {"fred": FredConnector}


def get_connector(source_code: str) -> Connector:
    try:
        return CONNECTORS[source_code]()
    except KeyError as exc:
        raise ConnectorNotConfigured(f"No connector implemented for source '{source_code}' yet") from exc


__all__ = ["CONNECTORS", "Connector", "ConnectorError", "ConnectorNotConfigured", "FetchResult", "get_connector"]
