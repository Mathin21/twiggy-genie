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


mcp = FastMCP(
    name="Twiggy Genie MCP Server",
    host="127.0.0.1",
    port=8001,
    stateless_http=True,
    json_response=True,
    token_verifier=TwiggyTokenVerifier(),
    auth=AuthSettings(
        issuer_url=AnyHttpUrl(
            "http://127.0.0.1:8000"
        ),
        resource_server_url=AnyHttpUrl(
            "http://127.0.0.1:8001/mcp"
        ),
        required_scopes=["twiggy:commerce"],
        validate_token_resource=False,
    ),
)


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