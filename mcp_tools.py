from mcp.server.fastmcp import FastMCP

from db import execute, fetch_all, fetch_one


def register_property_tools(mcp: FastMCP):

    @mcp.tool()
    def list_cities() -> list[str]:
        """List all cities that currently have properties in the database."""
        rows = fetch_all("SELECT DISTINCT city FROM properties ORDER BY city")
        return [row["city"] for row in rows]

    @mcp.tool()
    def list_property_types() -> list[str]:
        """List all property types in the database, such as Apartment, House, or Studio."""
        rows = fetch_all(
            "SELECT DISTINCT property_type FROM properties ORDER BY property_type"
        )
        return [row["property_type"] for row in rows]

    @mcp.tool()
    def search_property(
        city: str | None = None,
        bedrooms: int | None = None,
        bathrooms: int | None = None,
        min_price: float | None = None,
        max_price: float | None = None,
        property_type: str | None = None,
        parking: bool | None = None,
        available_only: bool = True,
    ) -> list[dict]:
        """Search properties in PostgreSQL.

        Args:
            city: Optional city name, for example Peshawar or Lahore.
            bedrooms: Optional exact bedroom count.
            bathrooms: Optional exact bathroom count.
            min_price: Optional minimum monthly price.
            max_price: Optional maximum monthly price.
            property_type: Optional type such as Apartment, House, or Studio.
            parking: Optional parking filter. True means parking is required.
            available_only: If True, only return available listings. Defaults to True.
        """
        query = """
            SELECT
                id,
                title,
                city,
                property_type,
                bedrooms,
                bathrooms,
                price,
                parking,
                available,
                address,
                description
            FROM properties
            WHERE 1 = 1
        """
        params: list = []

        if city:
            query += " AND city ILIKE %s"
            params.append(city)
        if bedrooms is not None:
            query += " AND bedrooms = %s"
            params.append(bedrooms)
        if bathrooms is not None:
            query += " AND bathrooms = %s"
            params.append(bathrooms)
        if min_price is not None:
            query += " AND price >= %s"
            params.append(min_price)
        if max_price is not None:
            query += " AND price <= %s"
            params.append(max_price)
        if property_type:
            query += " AND property_type ILIKE %s"
            params.append(property_type)
        if parking is not None:
            query += " AND parking = %s"
            params.append(parking)
        if available_only:
            query += " AND available = TRUE"

        query += " ORDER BY price ASC"
        return fetch_all(query, params)

    @mcp.tool()
    def get_property(property_id: int) -> dict:
        """Get one property by its id, including unavailable listings."""
        property_row = fetch_one(
            """
            SELECT
                id,
                title,
                city,
                property_type,
                bedrooms,
                bathrooms,
                price,
                parking,
                available,
                address,
                description
            FROM properties
            WHERE id = %s
            """,
            [property_id],
        )
        if not property_row:
            return {"error": f"Property {property_id} was not found."}
        return property_row

    @mcp.tool()
    def search_customers(name: str | None = None, email: str | None = None) -> list[dict]:
        """Search customers by name or email. Leave both empty to list all customers."""
        query = """
            SELECT id, name, email, phone, created_at
            FROM customers
            WHERE 1 = 1
        """
        params: list = []
        if name:
            query += " AND name ILIKE %s"
            params.append(f"%{name}%")
        if email:
            query += " AND email ILIKE %s"
            params.append(f"%{email}%")
        query += " ORDER BY id"
        return fetch_all(query, params)

    @mcp.tool()
    def add_customer(name: str, email: str, phone: str) -> dict:
        """Create a new customer and return the saved record."""
        return execute(
            """
            INSERT INTO customers (name, email, phone)
            VALUES (%s, %s, %s)
            RETURNING id, name, email, phone, created_at
            """,
            [name, email, phone],
        )

    @mcp.tool()
    def list_viewings(
        property_id: int | None = None,
        customer_id: int | None = None,
        status: str | None = None,
    ) -> list[dict]:
        """List property viewings, optionally filtered by property, customer, or status."""
        query = """
            SELECT
                v.id,
                v.property_id,
                p.title AS property_title,
                p.city,
                v.customer_id,
                c.name AS customer_name,
                c.phone AS customer_phone,
                v.viewing_date,
                v.viewing_time,
                v.status,
                v.created_at
            FROM viewings v
            JOIN properties p ON p.id = v.property_id
            JOIN customers c ON c.id = v.customer_id
            WHERE 1 = 1
        """
        params: list = []
        if property_id is not None:
            query += " AND v.property_id = %s"
            params.append(property_id)
        if customer_id is not None:
            query += " AND v.customer_id = %s"
            params.append(customer_id)
        if status:
            query += " AND v.status ILIKE %s"
            params.append(status)
        query += " ORDER BY v.viewing_date, v.viewing_time"
        return fetch_all(query, params)

    @mcp.tool()
    def schedule_viewing(
        property_id: int,
        customer_id: int,
        viewing_date: str,
        viewing_time: str,
    ) -> dict:
        """Schedule a viewing for an existing property and customer.

        Args:
            property_id: Existing property id.
            customer_id: Existing customer id.
            viewing_date: Date as YYYY-MM-DD.
            viewing_time: Time as HH:MM or HH:MM:SS.
        """
        property_row = fetch_one("SELECT id FROM properties WHERE id = %s", [property_id])
        if not property_row:
            return {"error": f"Property {property_id} was not found."}

        customer_row = fetch_one("SELECT id FROM customers WHERE id = %s", [customer_id])
        if not customer_row:
            return {"error": f"Customer {customer_id} was not found."}

        return execute(
            """
            INSERT INTO viewings (property_id, customer_id, viewing_date, viewing_time, status)
            VALUES (%s, %s, %s, %s, 'scheduled')
            RETURNING id, property_id, customer_id, viewing_date, viewing_time, status, created_at
            """,
            [property_id, customer_id, viewing_date, viewing_time],
        )

    @mcp.tool()
    def update_viewing_status(viewing_id: int, status: str) -> dict:
        """Update a viewing status. Use scheduled, completed, cancelled, or no-show."""
        viewing = execute(
            """
            UPDATE viewings
            SET status = %s
            WHERE id = %s
            RETURNING id, property_id, customer_id, viewing_date, viewing_time, status, created_at
            """,
            [status, viewing_id],
        )
        if not viewing:
            return {"error": f"Viewing {viewing_id} was not found."}
        return viewing
