
import frappe
import psycopg2
import time

from tqdm import tqdm


# =========================================================
# CONFIGURATION
# =========================================================

FETCH_BATCH_SIZE = 5000
UPDATE_BATCH_SIZE = 2000

# First execute with True to test without updating records.
# Change to False for actual production updates.
DRY_RUN = False

LOG_PREFIX = "Share Application CIF Details Sync"

# Persistent checkpoint is stored in Frappe's tabSingles table.
CHECKPOINT_DOCTYPE = "Share Application CIF Sync State"
CHECKPOINT_FIELD = "last_cif_id"
COMPLETED_FIELD = "is_complete"

# Retry PostgreSQL batch reads if the connection is interrupted.
MAX_PG_RETRIES = 5
RETRY_DELAY_SECONDS = 5

# Set True only when you intentionally want to restart from the first CIF.
RESET_CHECKPOINT = False


# =========================================================
# POSTGRESQL CONNECTION
# =========================================================

def db_connection():
    """
    Connect to external PostgreSQL using Finacle DB Credentials.
    """

    try:
        creds = frappe.get_single("Finacle DB Credentials")

        port = int(creds.db_port) if creds.db_port else 5432

        conn = psycopg2.connect(
            host=creds.db_host,
            port=port,
            user=creds.db_user,
            password=creds.get_password("db_password"),
            database=creds.db_name,
            connect_timeout=30
        )

        return conn

    except Exception as e:

        frappe.log_error(
            frappe.get_traceback(),
            f"{LOG_PREFIX} - PostgreSQL Connection Failed"
        )

        raise


# =========================================================
# ORIGINAL POSTGRESQL QUERY
# =========================================================

CIF_QUERY = """
WITH caste_master AS (

    SELECT
        TRIM(c.value) AS caste_code,
        MAX(TRIM(cl.localetext)) AS caste_name

    FROM crmuser.categories c

    JOIN crmuser.category_lang cl
        ON c.categoryid = cl.categoryid

    WHERE c.categorytype = 'CASTECODE'
      AND c.value IS NOT NULL

    GROUP BY TRIM(c.value)

),

acct_sol AS (

    SELECT
        cif_id,
        MIN(sol_id) AS fallback_sol_id

    FROM tbaadm.general_acct_mast_table

    WHERE del_flg = 'N'
      AND cif_id IS NOT NULL

    GROUP BY cif_id

),

all_cifs AS (

    -- 1. Retail CIFs (crmuser.accounts)

    SELECT

        a.orgkey AS cif_id,

        -- a.name AS customer_name,

        'Retail'::varchar AS entity_type,

        COALESCE(
            NULLIF(TRIM(a.cust_type), ''),
            NULLIF(TRIM(a.cust_type_code), ''),
            NULLIF(TRIM(a.persontype), '')
        ) AS cust_sub_type,

        a.gender,

        COALESCE(
            NULLIF(NULLIF(TRIM(d.custcaste), ''), '.'),
            NULLIF(NULLIF(TRIM(a.cust_community), ''), '.')
        ) AS raw_caste_code

    -- NULLIF(TRIM(a.primary_sol_id), '') AS primary_sol_id

    FROM crmuser.accounts a

    LEFT JOIN crmuser.demographic d
        ON a.accountid = d.accountid

    WHERE COALESCE(a.entity_cre_flag, 'Y') = 'Y'
      AND COALESCE(a.recordstatus, 'A') = 'A'

    UNION ALL

    -- 2. Corporate CIFs (crmuser.corporate)

    SELECT

        corp.corp_key AS cif_id,

        -- corp.corporate_name AS customer_name,

        COALESCE(
            NULLIF(TRIM(corp.entity_type), ''),
            'Corporate'
        ) AS entity_type,

        COALESCE(
            NULLIF(TRIM(corp.legalentity_type), ''),
            NULLIF(TRIM(corp.cust_type_desc), ''),
            NULLIF(TRIM(corp.cust_type_code), '')
        ) AS cust_sub_type,

        NULL::varchar AS gender,

        NULL::varchar AS raw_caste_code

    -- NULLIF(TRIM(corp.primary_service_center), '') AS primary_sol_id

    FROM crmuser.corporate corp

    WHERE COALESCE(corp.entity_create_flg, 'Y') = 'Y'
      AND COALESCE(corp.record_status, 'A') = 'A'

      AND NOT EXISTS (

          SELECT 1
          FROM crmuser.accounts ax
          WHERE ax.orgkey = corp.corp_key

      )

)

SELECT

    b.cif_id,

    -- b.customer_name AS "Customer Name",

    b.entity_type AS "Entity Type",

    b.cust_sub_type AS "Customer Sub-Type",

    b.gender AS "Gender",

    CASE

        WHEN cm.caste_name IS NOT NULL
            THEN cm.caste_name

        WHEN UPPER(b.raw_caste_code) IN ('GENERAL', 'GEN')
            THEN 'GENERAL'

        WHEN UPPER(b.raw_caste_code) IN ('OBC', 'ST', 'SC', 'SC/ST')
            THEN UPPER(b.raw_caste_code)

        WHEN UPPER(b.raw_caste_code) IN ('OTH', 'OTHER')
            THEN 'OTHER'

        WHEN b.raw_caste_code IS NOT NULL
            THEN 'Unmapped Code (' || b.raw_caste_code || ')'

        ELSE NULL

    END AS "Caste",

    b.raw_caste_code AS "Caste Code"

    -- COALESCE(b.primary_sol_id, g.fallback_sol_id) AS sol_id

FROM all_cifs b

LEFT JOIN caste_master cm
    ON b.raw_caste_code = cm.caste_code

LEFT JOIN acct_sol g
    ON b.cif_id = g.cif_id

ORDER BY b.cif_id;
"""


# =========================================================
# VALUE CONVERSION
# =========================================================

def clean_value(value):
    """
    Convert NULL and empty values to literal text 'Null'.
    """

    if value is None:
        return "Null"

    if isinstance(value, str):

        value = value.strip()

        if not value:
            return "Null"

    return str(value)


def normalize_gender(value):
    """
    Convert PostgreSQL gender values.
    """

    value = clean_value(value)

    if value == "Null":
        return "Null"

    value = value.upper()

    if value == "M":
        return "Male"

    if value == "F":
        return "Female"

    return value


# =========================================================
# BRANCH CACHE
# =========================================================

def get_branch_cache():
    """
    Fetch all Sahayog Branch records once.

    Dictionary structure:

    {
        '1001': {
            'district': 'Ahmedabad',
            'state': 'Gujarat'
        }
    }
    """

    branches = frappe.get_all(
        "Sahayog Branch",
        fields=[
            "sol_id",
            "district",
            "state"
        ],
        limit_page_length=0
    )

    branch_cache = {}

    for branch in branches:

        sol_id = clean_value(branch.get("sol_id"))

        if sol_id == "Null":
            continue

        branch_cache[sol_id] = {
            "district": clean_value(branch.get("district")),
            "state": clean_value(branch.get("state"))
        }

    frappe.logger("share_application_sync").info(
        f"Branch cache loaded: {len(branch_cache)} records"
    )

    return branch_cache


# =========================================================
# FETCH EXISTING SHARE APPLICATION RECORDS
# =========================================================

def get_application_sol_cache(cif_ids):
    """
    Fetch matching Share Application documents in one query.

    Important:
    We fetch document name and existing SOL ID.

    One CIF can have multiple Share Application documents.
    Therefore, retain every matching document separately.
    """

    if not cif_ids:
        return []

    placeholders = ", ".join(
        ["%s"] * len(cif_ids)
    )

    query = f"""
        SELECT
            name,
            cif,
            sol_id,
            entity_type,
            gender,
            caste,
            caste_code,
            customer_sub_type,
            district,
            state
        FROM `tabShare Application`
        WHERE cif IN ({placeholders})
    """

    records = frappe.db.sql(
        query,
        tuple(cif_ids),
        as_dict=True
    )

    return records


# =========================================================
# BULK UPDATE SHARE APPLICATION RECORDS
# =========================================================

def update_share_application_batch(rows):
    """
    Update Share Application documents directly in MariaDB.

    Updates using document name instead of CIF.

    This supports duplicate CIFs having different SOL IDs.

    No Frappe document loading or validation hooks.
    """

    if not rows:
        return 0

    columns = [
        "entity_type",
        "gender",
        "caste",
        "caste_code",
        "customer_sub_type",
        "district",
        "state"
    ]

    params = []
    set_parts = []

    for column in columns:

        case_parts = []

        for row in rows:

            case_parts.append("WHEN %s THEN %s")

            params.extend([
                row["name"],
                clean_value(row.get(column))
            ])

        set_parts.append(
            f"`{column}` = CASE `name` "
            + " ".join(case_parts)
            + f" ELSE `{column}` END"
        )

    document_names = [
        row["name"]
        for row in rows
    ]

    name_placeholders = ", ".join(
        ["%s"] * len(document_names)
    )

    params.extend(document_names)

    update_query = f"""
        UPDATE `tabShare Application`

        SET {", ".join(set_parts)}

        WHERE `name` IN ({name_placeholders})
    """

    if DRY_RUN:
        return 0

    frappe.db.sql(
        update_query,
        tuple(params)
    )

    return frappe.db._cursor.rowcount


# =========================================================
# PROCESS POSTGRESQL BATCH
# =========================================================

def process_batch(pg_rows, branch_cache, stats):
    """
    Process one PostgreSQL batch.

    1. Extract CIFs.
    2. Fetch matching Share Application documents.
    3. Resolve each document's SOL ID.
    4. Resolve district/state using branch cache.
    5. Prepare and execute smaller update batches.
    """

    if not pg_rows:
        return

    # -----------------------------------------------------
    # STEP 1: Extract unique CIFs
    # -----------------------------------------------------

    cif_ids = list({
        str(row[0]).strip()
        for row in pg_rows
        if row[0] is not None and str(row[0]).strip()
    })

    stats["missing_source_cif"] += sum(
        1 for row in pg_rows
        if row[0] is None or not str(row[0]).strip()
    )

    if not cif_ids:
        return

    # -----------------------------------------------------
    # STEP 2: Fetch existing Share Application documents
    # -----------------------------------------------------

    applications = get_application_sol_cache(cif_ids)

    if not applications:
        return

    # -----------------------------------------------------
    # STEP 3: Create PostgreSQL CIF lookup dictionary
    # -----------------------------------------------------

    pg_data = {}

    for row in pg_rows:

        cif_id = row[0]

        if cif_id is None:
            continue

        cif_id = str(cif_id).strip()

        if not cif_id:
            continue

        (
            _,
            entity_type,
            customer_sub_type,
            gender,
            caste,
            caste_code
        ) = row

        pg_data[cif_id] = {
            "entity_type": clean_value(entity_type),

            "gender": normalize_gender(gender),

            "caste": clean_value(caste),

            "caste_code": clean_value(caste_code),

            "customer_sub_type": clean_value(
                customer_sub_type
            )
        }

    # -----------------------------------------------------
    # STEP 4: Prepare document updates
    # -----------------------------------------------------

    update_rows = []

    for application in applications:

        cif_id = str(application.get("cif") or "").strip()

        source = pg_data.get(cif_id)

        if not source:
            continue

        # Existing SOL ID from Share Application.
        sol_id = clean_value(
            application.get("sol_id")
        )

        # Branch mapping from cached dictionary.
        branch = branch_cache.get(sol_id)

        if branch:

            district = branch["district"]
            state = branch["state"]

        else:

            # No matching branch: set literal Null.
            district = "Null"
            state = "Null"

            stats["missing_branch"] += 1

        target_values = {
            "entity_type": source["entity_type"],
            "gender": source["gender"],
            "caste": source["caste"],
            "caste_code": source["caste_code"],
            "customer_sub_type": source["customer_sub_type"],
            "district": district,
            "state": state
        }

        stats["matched_documents"] += 1

        # Skip documents that already contain all target values.
        # This makes reruns safe and avoids rewriting completed records.
        if all(
            clean_value(application.get(field)) == clean_value(value)
            for field, value in target_values.items()
        ):
            stats["already_current"] += 1
            continue

        update_rows.append({
            "name": application["name"],
            **target_values
        })

    # -----------------------------------------------------
    # STEP 5: Update documents in smaller batches
    # -----------------------------------------------------

    for start in range(
        0,
        len(update_rows),
        UPDATE_BATCH_SIZE
    ):

        update_batch = update_rows[
            start:start + UPDATE_BATCH_SIZE
        ]

        if DRY_RUN:
            stats["dry_run_documents"] += len(update_batch)
            continue

        affected = update_share_application_batch(
            update_batch
        )

        stats["updated_documents"] += affected

        # Commit after every update batch.
        frappe.db.commit()


# =========================================================
# CHECKPOINT MANAGEMENT
# =========================================================

def get_checkpoint():
    """Return the last processed CIF and completion status."""
    rows = frappe.db.sql(
        """
        SELECT field, value
        FROM `tabSingles`
        WHERE doctype = %s
          AND field IN (%s, %s)
        """,
        (CHECKPOINT_DOCTYPE, CHECKPOINT_FIELD, COMPLETED_FIELD),
        as_dict=True
    )

    values = {row.field: row.value for row in rows}
    last_cif_id = values.get(CHECKPOINT_FIELD) or None
    is_complete = str(values.get(COMPLETED_FIELD) or "0").lower() in (
        "1", "true", "yes"
    )

    return last_cif_id, is_complete


def save_checkpoint(last_cif_id, is_complete=False):
    """Persist the checkpoint after the corresponding MariaDB updates commit."""
    frappe.db.sql(
        """
        INSERT INTO `tabSingles` (`doctype`, `field`, `value`)
        VALUES (%s, %s, %s)
        ON DUPLICATE KEY UPDATE `value` = VALUES(`value`)
        """,
        (CHECKPOINT_DOCTYPE, CHECKPOINT_FIELD, str(last_cif_id))
    )

    frappe.db.sql(
        """
        INSERT INTO `tabSingles` (`doctype`, `field`, `value`)
        VALUES (%s, %s, %s)
        ON DUPLICATE KEY UPDATE `value` = VALUES(`value`)
        """,
        (CHECKPOINT_DOCTYPE, COMPLETED_FIELD, "1" if is_complete else "0")
    )

    frappe.db.commit()


def reset_checkpoint():
    """Delete the stored checkpoint so the next run starts from the beginning."""
    frappe.db.sql(
        """
        DELETE FROM `tabSingles`
        WHERE doctype = %s
          AND field IN (%s, %s)
        """,
        (CHECKPOINT_DOCTYPE, CHECKPOINT_FIELD, COMPLETED_FIELD)
    )
    frappe.db.commit()


# =========================================================
# PAGINATED POSTGRESQL FETCH
# =========================================================

def build_paginated_query():
    """
    Build a keyset-paginated version of the original query.

    CIF_QUERY itself remains unchanged. Pagination is added to its final SELECT.
    DISTINCT ON ensures one source row per CIF, matching the existing
    pg_data dictionary behavior that keeps one source record per CIF.
    """
    query = CIF_QUERY.strip().rstrip(";")

    # Remove only the final ORDER BY from the original query.
    order_marker = "ORDER BY b.cif_id"
    if order_marker not in query:
        raise ValueError("Could not find the final ORDER BY in CIF_QUERY.")

    query = query.rsplit(order_marker, 1)[0].rstrip()

    # Add DISTINCT ON to the final SELECT, not to any CTE.
    final_select = "SELECT\n\n    b.cif_id,"
    paginated_select = (
        "SELECT DISTINCT ON (b.cif_id::text)\n\n    b.cif_id,"
    )

    if final_select not in query:
        raise ValueError("Could not find the final CIF SELECT in CIF_QUERY.")

    query = query.replace(final_select, paginated_select, 1)

    return query + """
        WHERE b.cif_id IS NOT NULL
          AND (%s::text IS NULL OR b.cif_id::text > %s)
        ORDER BY b.cif_id::text
        LIMIT %s
    """


PAGINATED_CIF_QUERY = build_paginated_query()


def close_pg_connection(pg_conn):
    if pg_conn is not None:
        try:
            pg_conn.close()
        except Exception:
            pass


def fetch_pg_batch(pg_conn, last_cif_id):
    """
    Fetch one independent page from PostgreSQL.

    On connection loss, reconnect and retry the same page. The checkpoint is
    not advanced until the page has been processed and committed in MariaDB.
    """
    last_error = None

    for attempt in range(1, MAX_PG_RETRIES + 1):
        cursor = None

        try:
            if pg_conn is None or pg_conn.closed:
                pg_conn = db_connection()

            cursor = pg_conn.cursor()
            cursor.execute(
                PAGINATED_CIF_QUERY,
                (last_cif_id, last_cif_id, FETCH_BATCH_SIZE)
            )
            rows = cursor.fetchall()

            cursor.close()
            return rows, pg_conn

        except (psycopg2.OperationalError, psycopg2.InterfaceError) as exc:
            last_error = exc

            if cursor is not None:
                try:
                    cursor.close()
                except Exception:
                    pass

            close_pg_connection(pg_conn)
            pg_conn = None

            if attempt >= MAX_PG_RETRIES:
                raise

            print(
                f"\nPostgreSQL connection lost while fetching a batch "
                f"(attempt {attempt}/{MAX_PG_RETRIES}). "
                f"Retrying the same CIF page in {RETRY_DELAY_SECONDS}s..."
            )
            frappe.logger("share_application_sync").warning(
                f"PostgreSQL connection lost; retry {attempt}/"
                f"{MAX_PG_RETRIES}: {exc}"
            )
            time.sleep(RETRY_DELAY_SECONDS)

    raise last_error


# =========================================================
# MAIN EXECUTION
# =========================================================

def execute():

    print("\n" + "=" * 65)
    print(" SHARE APPLICATION CIF DETAILS SYNCHRONIZATION")
    print("=" * 65)

    print(f"Mode: {'DRY RUN' if DRY_RUN else 'LIVE UPDATE'}")
    print(f"PostgreSQL Fetch Batch: {FETCH_BATCH_SIZE}")
    print(f"MariaDB Update Batch: {UPDATE_BATCH_SIZE}")
    print("Checkpointing: Enabled")
    print(f"PostgreSQL Retry Attempts: {MAX_PG_RETRIES}")

    pg_conn = None
    progress = None

    stats = {
        "fetched_records": 0,
        "matched_documents": 0,
        "updated_documents": 0,
        "dry_run_documents": 0,
        "missing_source_cif": 0,
        "missing_branch": 0,
        "already_current": 0,
        "retries": 0
    }

    try:

        # -------------------------------------------------
        # STEP 1: Load branch cache
        # -------------------------------------------------

        print("\n[1/4] Loading Sahayog Branch cache...")

        branch_cache = get_branch_cache()

        print(f"      Cached branches: {len(branch_cache)}")

        # -------------------------------------------------
        # STEP 2: Load or reset checkpoint
        # -------------------------------------------------

        print("\n[2/4] Loading synchronization checkpoint...")

        if RESET_CHECKPOINT:
            reset_checkpoint()
            print("      Existing checkpoint reset.")

        last_cif_id, is_complete = get_checkpoint()

        if DRY_RUN:
            # A dry run must not change or advance the live checkpoint.
            last_cif_id = None
            is_complete = False

        if is_complete and not DRY_RUN:
            print("      Synchronization is already marked complete.")
            print(
                "      Set RESET_CHECKPOINT = True if you intentionally "
                "want to run it again from the beginning."
            )
            return

        if last_cif_id:
            print(f"      Resuming after CIF: {last_cif_id}")
        else:
            print("      Starting from the first CIF.")

        # -------------------------------------------------
        # STEP 3: Connect PostgreSQL
        # -------------------------------------------------

        print("\n[3/4] Connecting to PostgreSQL...")

        pg_conn = db_connection()

        print("      PostgreSQL connected successfully.")

        # -------------------------------------------------
        # STEP 4: Fetch and process independent pages
        # -------------------------------------------------

        print("\n[4/4] Processing Share Application records...\n")

        progress = tqdm(
            desc="CIF Synchronization",
            unit="records",
            dynamic_ncols=True
        )

        while True:

            pg_rows, pg_conn = fetch_pg_batch(pg_conn, last_cif_id)

            if not pg_rows:
                if not DRY_RUN:
                    save_checkpoint(last_cif_id or "", is_complete=True)
                break

            stats["fetched_records"] += len(pg_rows)

            process_batch(
                pg_rows,
                branch_cache,
                stats
            )

            # All updates for this page have committed before this checkpoint.
            new_last_cif_id = str(pg_rows[-1][0]).strip()

            if not DRY_RUN:
                save_checkpoint(new_last_cif_id, is_complete=False)

            last_cif_id = new_last_cif_id

            progress.update(len(pg_rows))
            progress.set_postfix({
                "matched": stats["matched_documents"],
                "updated": (
                    stats["updated_documents"]
                    if not DRY_RUN
                    else stats["dry_run_documents"]
                ),
                "last_cif": last_cif_id
            })

        # -------------------------------------------------
        # FINAL SUMMARY
        # -------------------------------------------------

        print("\n\n" + "=" * 65)
        print(" SYNCHRONIZATION SUMMARY")
        print("=" * 65)

        print(
            f"Execution Mode          : "
            f"{'DRY RUN' if DRY_RUN else 'LIVE UPDATE'}"
        )

        print(f"PostgreSQL Records      : {stats['fetched_records']:,}")
        print(f"Matched Documents       : {stats['matched_documents']:,}")

        if DRY_RUN:
            print(f"Documents Ready         : {stats['dry_run_documents']:,}")
            print("Database Updates        : 0")
        else:
            print(f"Documents Updated       : {stats['updated_documents']:,}")

        print(f"Missing Source CIF      : {stats['missing_source_cif']:,}")
        print(f"Missing Branch Mapping  : {stats['missing_branch']:,}")
        print(f"Already Up To Date      : {stats['already_current']:,}")
        print(f"Branches Cached         : {len(branch_cache):,}")
        print(f"Last Processed CIF      : {last_cif_id or 'None'}")
        print("=" * 65)

        frappe.logger("share_application_sync").info(
            f"Synchronization completed: {stats}; "
            f"last_cif_id={last_cif_id}"
        )

    except Exception:

        # Roll back only the current uncommitted MariaDB transaction.
        # Earlier committed batches and their checkpoint remain saved.
        frappe.db.rollback()

        frappe.log_error(
            frappe.get_traceback(),
            f"{LOG_PREFIX} - Execution Failed"
        )

        raise

    finally:

        if progress is not None:
            progress.close()

        close_pg_connection(pg_conn)


# =========================================================
# BENCH EXECUTE ENTRY POINT
# =========================================================

def run():
    execute()
