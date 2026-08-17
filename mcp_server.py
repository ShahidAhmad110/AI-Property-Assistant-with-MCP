import warnings

warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", message=".*incomplete definition.*")

from mcp.server.fastmcp import FastMCP
from mcp_tools import register_property_tools

mcp = FastMCP(
    "Property Server",
    instructions=(
        "You are a property assistant for listings in Pakistan. "
        "Use tools to search properties, look up customers, and manage viewings. "
        "Available cities include Islamabad, Karachi, Lahore, Peshawar, and Quetta. "
        "Never invent property, customer, or viewing data."
    ),
)

register_property_tools(mcp)

if __name__ == "__main__":
    mcp.run(transport="stdio")
