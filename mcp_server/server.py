
import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import AnyHttpUrl

from mcp.server.fastmcp import FastMCP
from mcp.server.auth.settings import AuthSettings

from mcp_server.auth import TwiggyTokenVerifier

from mcp_server.tools import (
    search_restaurants,
    get_menu,
    add_to_cart,
    view_cart,
    preview_order,
    place_order,
    track_order,
    cancel_order,
    update_cart_item,
    remove_cart_item,
    recommend_safe_dishes,
)

# Load project root environment variables
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# Commerce API URL
COMMERCE_API_URL = os.getenv(
    "COMMERCE_API_URL",
    "http://127.0.0.1:8000",
).rstrip("/")

# Public MCP URL
MCP_PUBLIC_URL = os.getenv(
    "MCP_PUBLIC_URL",
    "http://127.0.0.1:8001/mcp",
).rstrip("/")

# MCP Server
mcp = FastMCP(
    name="Twiggy Genie MCP Server",
    host=os.getenv("MCP_HOST", "127.0.0.1"),
    port=int(os.getenv("PORT", "8001")),
    stateless_http=True,
    json_response=True,
    token_verifier=TwiggyTokenVerifier(),
    auth=AuthSettings(
        issuer_url=AnyHttpUrl(COMMERCE_API_URL),
        resource_server_url=AnyHttpUrl(MCP_PUBLIC_URL),
        required_scopes=["twiggy:commerce"],
        validate_token_resource=False,
    ),
)

# Register MCP tools
mcp.tool()(search_restaurants)
mcp.tool()(get_menu)
mcp.tool()(add_to_cart)
mcp.tool()(view_cart)
mcp.tool()(preview_order)
mcp.tool()(place_order)
mcp.tool()(track_order)
mcp.tool()(cancel_order)
mcp.tool()(update_cart_item)
mcp.tool()(remove_cart_item)
mcp.tool()(recommend_safe_dishes)


if __name__ == "__main__":
    mcp.run(transport="streamable-http")