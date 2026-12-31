
import frappe
import psycopg2

from frappe import _
from psycopg2.extensions import new_type, register_type


# =========================================================
# ACCESS VALIDATION
# =========================================================

def check_ifsc_management_access():
    """Allow only authorized users to access IFSC management."""

    user = frappe.session.user
    roles = frappe.get_roles(user)

    if (
        user == "Administrator"
        or "IFSC Code Management User" in roles
        or "System Manager" in roles
    ):
        return

    frappe.throw(
        _("You are not authorized to access IFSC Code Management."),
        frappe.PermissionError
    )


# =========================================================
# PROTECTED RECORD VALIDATION
# =========================================================

def validate_protected_record(bank_code=None, bank_identifier=None):
    """
    Prevent fetching or deleting protected records.

    Bank Code       : SMSC
    IFSC Code       : ICIC0000104
    """

    bank_code_value = str(bank_code or "").strip().casefold()
    ifsc_value = str(bank_identifier or "").strip().casefold()

    if (
        bank_code_value == "smsc"
        or ifsc_value == "icic0000104"
    ):
        frappe.throw(
            _("Operation restricted: Bank Code SMSC and IFSC ICIC0000104 are protected.")
        )


# =========================================================
# DATABASE CONNECTION
# =========================================================

# def db_connection():
#     """Connect to external PostgreSQL (Finacle) using Finacle Settings."""

#     try:
#         creds = frappe.get_single("Finacle Settings")

#         port = int(creds.port) if creds.port else 5432

#         conn = psycopg2.connect(
#             host=creds.host,
#             port=port,
#             user=creds.user,
#             password=creds.get_password("password"),
#             database=creds.database_name
#         )

#         # Return PostgreSQL DATE values as strings.

#         DATE_AS_STRING = new_type(
#             (1082,),
#             "DATE_AS_STRING",
#             lambda value, cursor: value
#         )

#         # Return PostgreSQL TIMESTAMP values as strings.

#         TIMESTAMP_AS_STRING = new_type(
#             (1114,),
#             "TIMESTAMP_AS_STRING",
#             lambda value, cursor: value
#         )

#         # Return PostgreSQL TIMESTAMPTZ values as strings.

#         TIMESTAMPTZ_AS_STRING = new_type(
#             (1184,),
#             "TIMESTAMPTZ_AS_STRING",
#             lambda value, cursor: value
#         )

#         register_type(DATE_AS_STRING, conn)
#         register_type(TIMESTAMP_AS_STRING, conn)
#         register_type(TIMESTAMPTZ_AS_STRING, conn)

#         return conn

#     except Exception as e:

#         frappe.log_error(
#             frappe.get_traceback(),
#             "PostgreSQL Connection Failed"
#         )

#         frappe.throw(
#             _("Database Connection Error: {0}").format(str(e))
#         )


# =========================================================
# DATABASE CONNECTION
# =========================================================

def db_connection():
    """Connect to the PostgreSQL database selected in Sahayog Settings."""

    try:
        # Get selected database from Sahayog Settings
        settings = frappe.get_single("Sahayog Settings")

        database_name = str(
            settings.ifsc_code_database or ""
        ).strip()

        if not database_name:
            frappe.throw(
                _("Please configure IFSC Code Database in Sahayog Settings.")
            )

        # Find matching Database Configuration
        config_name = frappe.db.get_value(
            "Database Configuration",
            {"database_name": database_name},
            "name"
        )

        if not config_name:
            frappe.throw(
                _("No Database Configuration found for database: {0}").format(
                    database_name
                )
            )

        # Get matching credentials
        creds = frappe.get_doc(
            "Database Configuration",
            config_name
        )

        port = int(creds.port) if creds.port else 5432

        # Connect to PostgreSQL
        conn = psycopg2.connect(
            host=creds.host,
            port=port,
            user=creds.user,
            password=creds.get_password("password"),
            database=creds.database_name
        )

        # Return PostgreSQL DATE values as strings
        date_as_string = new_type(
            (1082,),
            "DATE_AS_STRING",
            lambda value, cursor: value
        )

        # Return PostgreSQL TIMESTAMP values as strings
        timestamp_as_string = new_type(
            (1114,),
            "TIMESTAMP_AS_STRING",
            lambda value, cursor: value
        )

        # Return PostgreSQL TIMESTAMPTZ values as strings
        timestamptz_as_string = new_type(
            (1184,),
            "TIMESTAMPTZ_AS_STRING",
            lambda value, cursor: value
        )

        register_type(date_as_string, conn)
        register_type(timestamp_as_string, conn)
        register_type(timestamptz_as_string, conn)

        return conn

    except Exception as e:

        frappe.log_error(
            frappe.get_traceback(),
            "IFSC PostgreSQL Connection Failed"
        )

        frappe.throw(
            _("Database Connection Error: {0}").format(str(e))
        )


# =========================================================
# INPUT VALIDATION
# =========================================================

def validate_ifsc(ifsc_code):
    """IFSC Code is mandatory. No format validation."""

    if ifsc_code is None or not str(ifsc_code).strip():
        frappe.throw(_("IFSC Code is mandatory."))

    return str(ifsc_code).strip()


def validate_required_value(value, label):
    """Validate mandatory values without restricting characters."""

    if value is None or not str(value).strip():
        frappe.throw(_("{0} is mandatory.").format(label))

    return str(value).strip()


# =========================================================
# VALUE SERIALIZATION
# =========================================================

def serialize_value(value):
    """Convert database values into JSON-compatible values."""

    if value is None:
        return None

    if hasattr(value, "isoformat"):
        return value.isoformat()

    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")

    return value


# =========================================================
# FETCH CACHE
# =========================================================

def get_fetch_cache_key(ifsc_code):
    """Generate a user-specific BRBIC fetch cache key."""

    return (
        f"ifsc_management_fetched:"
        f"{frappe.session.user}:"
        f"{str(ifsc_code).strip().upper()}"
    )


# =========================================================
# EXECUTE SELECT QUERY
# =========================================================

def execute_database_query(query, params):
    """Execute a parameterized SELECT query and return rows."""

    conn = None
    cursor = None

    try:
        conn = db_connection()
        cursor = conn.cursor()

        cursor.execute(query, params)

        columns = [
            description[0].lower()
            for description in cursor.description
        ]

        rows = cursor.fetchall()

        data = []

        for row in rows:

            record = {}

            for index, column in enumerate(columns):
                record[column] = serialize_value(row[index])

            data.append(record)

        return {
            "columns": columns,
            "data": data
        }

    finally:

        if cursor:
            cursor.close()

        if conn:
            conn.close()


# =========================================================
# FETCH IFSC DATA
# =========================================================

@frappe.whitelist()
def fetch_ifsc_data(
    query_type,
    ifsc_code=None,
    bank_code=None,
    branch_code=None
):
    """Fetch BCT, NDT or BRBIC records from selected PostgreSQL DB."""

    check_ifsc_management_access()

    query_type = str(query_type or "").strip().casefold()

    # -----------------------------------------------------
    # BCT QUERY
    # -----------------------------------------------------

    if query_type == "bct":

        bank_code = validate_required_value(
            bank_code,
            "Bank Code"
        )

        branch_code = validate_required_value(
            branch_code,
            "Branch Code"
        )

        # Check protected Bank Code BEFORE executing SELECT
        validate_protected_record(
            bank_code=bank_code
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

        return execute_database_query(query, params)

    # -----------------------------------------------------
    # NDT QUERY
    # -----------------------------------------------------

    elif query_type == "ndt":

        ifsc_code = validate_ifsc(ifsc_code)

        bank_code = validate_required_value(
            bank_code,
            "Bank Code"
        )

        branch_code = validate_required_value(
            branch_code,
            "Branch Code"
        )

        # Check protected Bank Code and IFSC BEFORE SELECT
        validate_protected_record(
            bank_code=bank_code,
            bank_identifier=ifsc_code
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

        return execute_database_query(query, params)

    # -----------------------------------------------------
    # BRBIC QUERY
    # -----------------------------------------------------

    elif query_type == "brbic":

        ifsc_code = validate_ifsc(ifsc_code)

        # Check protected IFSC BEFORE executing SELECT
        validate_protected_record(
            bank_identifier=ifsc_code
        )

        query = """
            SELECT *
            FROM tbaadm.brbic
            WHERE bank_identifier = %(ifsc_code)s
        """

        params = {
            "ifsc_code": ifsc_code
        }

        result = execute_database_query(query, params)

        # Store fetch authorization only when records exist
        if result["data"]:

            frappe.cache().set_value(
                get_fetch_cache_key(ifsc_code),
                True,
                expires_in_sec=600
            )

        return result

    else:

        frappe.throw(
            _("Invalid query type selected.")
        )


# =========================================================
# DELETE BRBIC RECORD
# =========================================================

# @frappe.whitelist()
# def delete_ifsc_record(ifsc_code):
#     """Delete a fetched BRBIC record and create an audit log."""

#     check_ifsc_management_access()

#     ifsc_code = validate_ifsc(ifsc_code)

#     # Verify that this user previously fetched this IFSC
#     cache_key = get_fetch_cache_key(ifsc_code)

#     if not frappe.cache().get_value(cache_key):
#         frappe.throw(
#             _("Please fetch this BRBIC record before deleting it.")
#         )

#     conn = None
#     cursor = None

#     try:

#         conn = db_connection()
#         cursor = conn.cursor()

#         # Fetch actual values from PostgreSQL.
#         # Do not trust values supplied by the frontend.

#         cursor.execute(
#             """
#             SELECT
#                 bank_identifier,
#                 bank_code,
#                 branch_code
#             FROM tbaadm.brbic
#             WHERE bank_identifier = %(ifsc_code)s
#             """,
#             {
#                 "ifsc_code": ifsc_code
#             }
#         )

#         record = cursor.fetchone()

#         if not record:
#             frappe.throw(
#                 _("IFSC record does not exist in BRBIC.")
#             )

#         bank_identifier, bank_code, branch_code = record

#         # Existing deletion protection
#         validate_protected_record(
#             bank_code=bank_code,
#             bank_identifier=bank_identifier
#         )

#         # Delete the BRBIC record
#         cursor.execute(
#             """
#             DELETE FROM tbaadm.brbic
#             WHERE bank_identifier = %(ifsc_code)s
#             """,
#             {
#                 "ifsc_code": ifsc_code
#             }
#         )

#         deleted_count = cursor.rowcount

#         if deleted_count == 0:
#             frappe.throw(
#                 _("No BRBIC record was deleted.")
#             )

#         conn.commit()

#     except Exception:

#         if conn:
#             conn.rollback()

#         raise

#     finally:

#         if cursor:
#             cursor.close()

#         if conn:
#             conn.close()

#     # -----------------------------------------------------
#     # CREATE AUDIT LOG AFTER SUCCESSFUL DELETE
#     # -----------------------------------------------------

#     audit_logged = True

#     try:

#         log = frappe.get_doc({
#             "doctype": "IFSC Code Managment Log",
#             "ifsc_code": str(bank_identifier),
#             "bank_code": str(bank_code),
#             "branch_code": str(branch_code),
#             "delete_by_user": frappe.session.user
#         })

#         log.flags.ignore_permissions = True

#         log.insert(ignore_permissions=True)
#         log.submit()

#     except Exception:

#         audit_logged = False

#         frappe.log_error(
#             frappe.get_traceback(),
#             "IFSC Deletion Audit Log Failed"
#         )

#     # Clear fetch cache
#     frappe.cache().delete_value(cache_key)

#     return {
#         "success": True,
#         "audit_logged": audit_logged,
#         "message": (
#             "IFSC record deleted successfully."
#             if audit_logged
#             else (
#                 "IFSC record deleted successfully, "
#                 "but audit log creation failed. Please check Error Log."
#             )
#         )
#     }


@frappe.whitelist()
def delete_ifsc_record(ifsc_code):
    """Delete a fetched BRBIC record and create an audit log."""

    check_ifsc_management_access()

    ifsc_code = validate_ifsc(ifsc_code)

    # Verify that this user previously fetched this IFSC
    cache_key = get_fetch_cache_key(ifsc_code)

    if not frappe.cache().get_value(cache_key):
        frappe.throw(
            _("Please fetch this BRBIC record before deleting it.")
        )

    conn = None
    cursor = None

    try:

        conn = db_connection()
        cursor = conn.cursor()

        # Fetch actual values from PostgreSQL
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

        record = cursor.fetchone()

        if not record:
            frappe.throw(
                _("IFSC record does not exist in BRBIC.")
            )

        bank_identifier, bank_code, branch_code = record

        # Existing deletion protection
        validate_protected_record(
            bank_code=bank_code,
            bank_identifier=bank_identifier
        )

        # Delete the BRBIC record
        cursor.execute(
            """
            DELETE FROM tbaadm.brbic
            WHERE bank_identifier = %(ifsc_code)s
            """,
            {
                "ifsc_code": ifsc_code
            }
        )

        deleted_count = cursor.rowcount

        if deleted_count == 0:
            frappe.throw(
                _("No BRBIC record was deleted.")
            )

        conn.commit()

    except Exception:

        if conn:
            conn.rollback()

        raise

    finally:

        if cursor:
            cursor.close()

        if conn:
            conn.close()

    # -----------------------------------------------------
    # GET LOGGED-IN USER DETAILS
    # -----------------------------------------------------

    delete_by_user = frappe.session.user

    deleted_by_user_name = frappe.db.get_value(
        "User",
        {"name": delete_by_user},
        "full_name"
    )

    # -----------------------------------------------------
    # CREATE AUDIT LOG AFTER SUCCESSFUL DELETE
    # -----------------------------------------------------

    audit_logged = True

    try:

        log = frappe.get_doc({
            "doctype": "IFSC Code Managment Log",
            "ifsc_code": str(bank_identifier),
            "bank_code": str(bank_code),
            "branch_code": str(branch_code),
            "delete_by_user": delete_by_user,
            "deleted_by_user_name": deleted_by_user_name or delete_by_user,
            "delete_from_table": "tbaadm.brbic"
        })

        log.flags.ignore_permissions = True

        log.insert(ignore_permissions=True)
        log.submit()

    except Exception:

        audit_logged = False

        frappe.log_error(
            frappe.get_traceback(),
            "IFSC Deletion Audit Log Failed"
        )

    # Clear fetch cache
    frappe.cache().delete_value(cache_key)

    return {
        "success": True,
        "audit_logged": audit_logged,
        "message": (
            "IFSC record deleted successfully."
            if audit_logged
            else (
                "IFSC record deleted successfully, "
                "but audit log creation failed. Please check Error Log."
            )
        )
    }


@frappe.whitelist()
def fetch_all_ifsc_data(bank_code, branch_code, ifsc_code):
    check_ifsc_management_access()

    # Keep existing mandatory validations
    bank_code = validate_required_value(bank_code, "Bank Code")
    branch_code = validate_required_value(branch_code, "Branch Code")
    ifsc_code = validate_ifsc(ifsc_code)

    # Keep existing protected-record validations.
    # Perform these checks BEFORE executing any SELECT query.
    validate_protected_record(
        bank_code=bank_code,
        bank_identifier=ifsc_code
    )

    queries = {
        "bct": """
            SELECT *
            FROM tbaadm.bct
            WHERE bank_code = %(bank_code)s
              AND br_code = %(branch_code)s
        """,

        "ndt": """
            SELECT *
            FROM tbaadm.ndt
            WHERE unq_bank_identifier = %(ifsc_code)s
              AND dir_bank_code = %(bank_code)s
              AND dir_branch_code = %(branch_code)s
        """,

        "brbic": """
            SELECT *
            FROM tbaadm.brbic
            WHERE bank_identifier = %(ifsc_code)s
        """
    }

    params = {
        "bank_code": bank_code,
        "branch_code": branch_code,
        "ifsc_code": ifsc_code
    }

    conn = None
    cursor = None

    try:
        conn = db_connection()
        cursor = conn.cursor()

        results = {}

        for section, query in queries.items():
            cursor.execute(query, params)

            columns = [
                description[0].lower()
                for description in cursor.description
            ]

            rows = cursor.fetchall()

            data = []

            for row in rows:
                record = {}

                for index, column in enumerate(columns):
                    record[column] = serialize_value(row[index])

                data.append(record)

            results[section] = {
                "columns": columns,
                "data": data
            }

        # Preserve existing BRBIC fetch authorization for deletion.
        if results["brbic"]["data"]:
            frappe.cache().set_value(
                get_fetch_cache_key(ifsc_code),
                True,
                expires_in_sec=600
            )

        return {
            "success": True,
            "results": results
        }

    except Exception:
        frappe.log_error(
            frappe.get_traceback(),
            "IFSC Management Fetch All Failed"
        )
        raise

    finally:
        if cursor:
            cursor.close()

        if conn:
            conn.close()


@frappe.whitelist()
def check_ifsc_database_connection():
    """Check the currently selected IFSC PostgreSQL database connection."""

    check_ifsc_management_access()

    try:
        settings = frappe.get_single("Sahayog Settings")

        database_name = str(
            settings.ifsc_code_database or ""
        ).strip()

        if not database_name:
            return {
                "status": "failed",
                "message": "IFSC Code Database is not configured in Sahayog Settings."
            }

        config_name = frappe.db.get_value(
            "Database Configuration",
            {"database_name": database_name},
            "name"
        )

        if not config_name:
            return {
                "status": "failed",
                "message": (
                    f"No Database Configuration found for {database_name}."
                )
            }

        # Use the existing database connection test method
        from banking_api.banking_api.doctype.database_configuration.database_configuration import (
            test_connection_for_doc
        )

        result = test_connection_for_doc(config_name)

        return {
            "status": result.get("status", "failed"),
            "message": result.get("message", "Unable to verify database connection."),
            "database": database_name
        }

    except Exception:
        frappe.log_error(
            frappe.get_traceback(),
            "IFSC Database Connection Status Check Failed"
        )

        return {
            "status": "failed",
            "message": "Unable to connect to the configured IFSC database."
        }
