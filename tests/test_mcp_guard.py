import pytest
from mcp.server.mcpserver.exceptions import ToolError

from app.mcp_tools.server import list_tables, run_readonly_query


@pytest.mark.parametrize("sql", ["DELETE FROM crm.customers", "SELECT 1; DROP TABLE crm.customers",
                                 "WITH x AS (SELECT 1) UPDATE crm.orders SET amount = 0"])
def test_writes_are_refused_before_reaching_the_database(sql):
    with pytest.raises(ToolError):
        run_readonly_query(sql)


def test_unapproved_schema_is_refused():
    with pytest.raises(ToolError):
        list_tables("app")
