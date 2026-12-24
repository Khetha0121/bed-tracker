"""Run: DATABASE_URL=... python mcp_server.py"""
from mcp.server.fastmcp import FastMCP
from app import db

mcp = FastMCP("bed-tracker")

@mcp.tool()
def find_sites(status: str = "") -> str:
    """Student accommodation sites with sources. Coverage is partial."""
    return str(db.sites(status or None))

@mcp.tool()
def compare_claims(metric: str = "") -> str:
    """What each source says, e.g. existing_beds or shortfall_beds."""
    return str(db.claims(metric or None))

if __name__ == "__main__":
    mcp.run()
