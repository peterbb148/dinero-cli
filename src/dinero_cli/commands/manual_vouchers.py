"""Read manual accounting vouchers."""

import typer

from dinero_cli.commands.config import Json
from dinero_cli.commands.resources import Guid, Organization, execute

app = typer.Typer(no_args_is_help=True, help="Read manual accounting vouchers.")


@app.command()
def get(guid: Guid, organization: Organization = None, json_output: Json = False) -> None:
    """Read a manual voucher by its own GUID (UUID)."""
    execute("GET", f"/v1/{{organizationId}}/vouchers/manuel/{guid}", organization, json_output)
