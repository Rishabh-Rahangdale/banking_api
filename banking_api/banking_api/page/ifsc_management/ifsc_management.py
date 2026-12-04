
import frappe
import psycopg2
import re

from frappe import _
from datetime import date, datetime
from decimal import Decimal


# ---------------------------------------------------------
# ACCESS VALIDATION
# ---------------------------------------------------------

def check_ifsc_management_access():
    """Allow only authorized users."""

    user = frappe.session.user
    roles = frappe.get_roles(user)

    if user == "Administrator":
        return

    if (
        "IFSC Code Management" not in roles
        and "System Manager" not in roles
    ):
        frappe.throw(
            "You are not authorized to access IFSC Code Management.",
            frappe.PermissionError
        )


# ---------------------------------------------------------
# DATABASE CONNECTION
# ---------------------------------------------------------

def db_connection():
    """Connect to external PostgreSQL (Finacle) using Finacle Settings."""

    try:
        creds = frappe.get_single("Finacle Settings")

        port = int(creds.port) if creds.port else 5432

        conn = psycopg2.connect(
            host=creds.host,
            port=port,
            user=creds.user,
            password=creds.get_password("password"),
            database=creds.database_name
        )

        return conn

    except Exception as e:

        frappe.log_error(
            frappe.get_traceback(),
            "PostgreSQL Connection Failed"
        )

        frappe.throw(
            _("Database Connection Error: {0}").format(str(e))
        )


# ---------------------------------------------------------
# INPUT VALIDATIONS
# ---------------------------------------------------------

def validate_ifsc(ifsc_code):
    """Validate IFSC format."""

    if not ifsc_code:
        frappe.throw("IFSC Code is mandatory.")

    ifsc_code = str(ifsc_code).strip().upper()

    pattern = r"^[A-Z]{4}0[A-Z0-9]{6}$"

    if not re.fullmatch(pattern, ifsc_code):
        frappe.throw(
            "Invalid IFSC Code. Expected 4 letters, "
            "followed by 0 and 6 alphanumeric characters."
        )

    return ifsc_code


def validate_numeric(value, label):
    """Allow numeric values only."""

    if value is None or not str(value).strip():
        frappe.throw(f"{label} is mandatory.")

    if not str(value).strip().isdigit():
        frappe.throw(
            f"{label} must contain numeric values only."
        )

    return str(value).strip()


# ---------------------------------------------------------
# DATABASE VALUE SERIALIZATION
# ---------------------------------------------------------

def serialize_value(value):
    """Convert PostgreSQL values into JSON-compatible values."""

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, Decimal):
        return float(value)

    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")

    return value


# ---------------------------------------------------------
# EXECUTE SELECT QUERY
# ---------------------------------------------------------

def execute_database_query(query, params):
    """Execute parameterized PostgreSQL SELECT query."""

    connection = None
    cursor = None

    try:
        connection = db_connection()
        cursor = connection.cursor()

        cursor.execute(query, params)

        columns = [
            description[0].lower()
            for description in cursor.description
        ]

        rows = cursor.fetchall()

        data = []

        for row in rows:

            record = {
                column: serialize_value(value)
                for column, value in zip(columns, row)
            }

            data.append(record)

        return {
            "columns": columns,
            "data": data
        }

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()


# ---------------------------------------------------------
# FETCH CACHE KEY
# ---------------------------------------------------------

def get_fetch_cache_key(ifsc_code):

    return (
        f"ifsc_management_fetched:"
        f"{frappe.session.user}:"
        f"{ifsc_code.upper()}"
    )


# ---------------------------------------------------------
# FETCH IFSC DATA
# ---------------------------------------------------------

@frappe.whitelist()
def fetch_ifsc_data(
    query_type,
    ifsc_code=None,
    bank_code=None,
    branch_code=None
):
    """Fetch IFSC-related data from PostgreSQL."""

    check_ifsc_management_access()

    # BCT QUERY
    if query_type == "bct":

        bank_code = validate_numeric(
            bank_code,
            "Bank Code"
        )

        branch_code = validate_numeric(
            branch_code,
            "Branch Code"
        )

        query = """
            SELECT *
            FROM tbaadm.bct
            WHERE bank_code = %(bank_code)s
              AND br_code = %(branch_code)s
        """

        params = {
            "bank_code": bank_code,
            "branch_code": branch_code
        }

    # NDT QUERY
    elif query_type == "ndt":

        ifsc_code = validate_ifsc(ifsc_code)

        bank_code = validate_numeric(
            bank_code,
            "Bank Code"
        )

        branch_code = validate_numeric(
            branch_code,
            "Branch Code"
        )

        query = """
            SELECT *
            FROM tbaadm.ndt
            WHERE unq_bank_identifier = %(ifsc_code)s
              AND dir_bank_code = %(bank_code)s
              AND dir_branch_code = %(branch_code)s
        """

        params = {
            "ifsc_code": ifsc_code,
            "bank_code": bank_code,
            "branch_code": branch_code
        }

    # BRBIC QUERY
    elif query_type == "brbic":

        ifsc_code = validate_ifsc(ifsc_code)

        query = """
            SELECT *
            FROM tbaadm.brbic
            WHERE bank_identifier = %(ifsc_code)s
        """

        params = {
            "ifsc_code": ifsc_code
        }

    else:

        frappe.throw("Invalid query selection.")

    # Execute SELECT query
    result = execute_database_query(
        query,
        params
    )

    # Store fetched BRBIC record permission for current user.
    # This allows deletion only after fetching the record.
    if query_type == "brbic" and result["data"]:

        frappe.cache.set_value(
            get_fetch_cache_key(ifsc_code),
            True,
            expires_in_sec=600
        )

    return result


# ---------------------------------------------------------
# DELETE IFSC RECORD
# ---------------------------------------------------------

@frappe.whitelist()
def delete_ifsc_record(ifsc_code):
    """Delete BRBIC record and create audit log."""

    check_ifsc_management_access()

    ifsc_code = validate_ifsc(ifsc_code)

    # Verify that the current user fetched this IFSC.
    cache_key = get_fetch_cache_key(ifsc_code)

    if not frappe.cache.get_value(cache_key):

        frappe.throw(
            "Please fetch this IFSC record using BRBIC before deleting it."
        )

    connection = None
    cursor = None

    try:

        connection = db_connection()
        cursor = connection.cursor()

        # Fetch actual database values.
        # Never trust values received from frontend.

        cursor.execute(
            """
            SELECT
                bank_identifier,
                bank_code,
                branch_code
            FROM tbaadm.brbic
            WHERE bank_identifier = %(ifsc_code)s
            """,
            {
                "ifsc_code": ifsc_code
            }
        )

        row = cursor.fetchone()

        if not row:

            frappe.throw(
                "IFSC record does not exist in BRBIC."
            )

        bank_identifier = row[0]
        bank_code = row[1]
        branch_code = row[2]

        # -------------------------------------------------
        # PROTECTED RECORD VALIDATION
        # -------------------------------------------------

        if (
            str(bank_code).strip().casefold() == "smsc"
            or
            str(bank_identifier).strip().casefold() == "icic0000104"
        ):

            frappe.throw(
                "Deletion restricted: This IFSC record is protected."
            )

        # -------------------------------------------------
        # DELETE QUERY
        # -------------------------------------------------

        cursor.execute(
            """
            DELETE FROM tbaadm.brbic
            WHERE bank_identifier = %(ifsc_code)s
            """,
            {
                "ifsc_code": ifsc_code
            }
        )

        if cursor.rowcount == 0:

            frappe.throw(
                "No record was deleted."
            )

        # Commit PostgreSQL transaction.
        connection.commit()

    except Exception:

        if connection:
            connection.rollback()

        raise

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()

    # -----------------------------------------------------
    # CREATE AUDIT LOG
    # -----------------------------------------------------

    try:

        log = frappe.get_doc({

            "doctype": "IFSC Code Managment Log",

            "ifsc_code": str(bank_identifier),

            "bank_code": str(bank_code),

            "branch_code": str(branch_code),

            "delete_by_user": frappe.session.user

        })

        log.flags.ignore_permissions = True

        log.insert(ignore_permissions=True)

        log.submit()

        frappe.cache.delete_value(cache_key)

        return {

            "success": True,

            "audit_logged": True,

            "message": (
                f"IFSC Code {ifsc_code} deleted successfully."
            )

        }

    except Exception:

        frappe.log_error(
            frappe.get_traceback(),
            "IFSC Deletion Audit Log Failed"
        )

        frappe.cache.delete_value(cache_key)

        return {

            "success": True,

            "audit_logged": False,

            "message": (
                f"IFSC Code {ifsc_code} was deleted successfully, "
                "but audit log creation failed. "
                "Please contact the administrator."
            )

        }
