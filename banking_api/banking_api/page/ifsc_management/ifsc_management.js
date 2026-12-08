
frappe.pages["ifsc-management"].on_page_load = function (wrapper) {
    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: "IFSC Management",
        single_column: true
    });

    frappe.require(
        "/assets/sahayog/js/petite-vue.iife.js",
        function () {
            initialize_ifsc_management(page);
        }
    );
};


function initialize_ifsc_management(page) {
    const roles = frappe.user_roles || [];
    const user = frappe.session.user;

    // --------------------------------------------------
    // Role Validation
    // --------------------------------------------------

    if (
        user !== "Administrator" &&
        !roles.includes("IFSC Code Management User") &&
        !roles.includes("System Manager")
    ) {
        page.main.html(`
            <style>
                .ifsc-access-wrapper {
                    min-height: 65vh;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    padding: 30px 15px;
                }

                .ifsc-access-card {
                    width: 100%;
                    max-width: 480px;
                    padding: 40px 30px;
                    text-align: center;
                    background: var(--card-bg);
                    border: 1px solid var(--border-color);
                    border-radius: 14px;
                    box-shadow: var(--shadow-sm);
                }

                .ifsc-access-icon {
                    width: 76px;
                    height: 76px;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    margin: 0 auto 22px;
                    border-radius: 50%;
                    background: var(--bg-red);
                    color: var(--text-red);
                    font-size: 32px;
                }

                .ifsc-access-card h3 {
                    font-size: 21px;
                    font-weight: 650;
                    color: var(--heading-color);
                    margin: 0 0 12px;
                }

                .ifsc-access-card p {
                    font-size: 13px;
                    line-height: 1.7;
                    color: var(--text-muted);
                    margin: 0 0 22px;
                }

                .ifsc-access-badge {
                    display: inline-flex;
                    align-items: center;
                    gap: 7px;
                    padding: 7px 13px;
                    border-radius: 20px;
                    background: var(--subtle-fg);
                    color: var(--text-color);
                    font-size: 12px;
                    font-weight: 600;
                }

                .ifsc-access-footer {
                    border-top: 1px solid var(--border-color);
                    margin-top: 25px;
                    padding-top: 18px;
                    font-size: 12px;
                    color: var(--text-muted);
                }

                @media (max-width: 600px) {
                    .ifsc-access-card {
                        padding: 30px 20px;
                    }

                    .ifsc-access-card h3 {
                        font-size: 18px;
                    }
                }
            </style>

            <div class="ifsc-access-wrapper">
                <div class="ifsc-access-card">

                    <div class="ifsc-access-icon">
                        <i class="fa fa-lock"></i>
                    </div>

                    <h3>Access Restricted</h3>

                    <p>
                        You don't have permission to access the
                        <strong>IFSC Management</strong> module.
                        Please contact your system administrator
                        to request the required access.
                    </p>

                    <div class="ifsc-access-badge">
                        <i class="fa fa-shield"></i>
                        Authorization Required
                    </div>

                    <div class="ifsc-access-footer">
                        IFSC Management · Restricted Module
                    </div>

                </div>
            </div>
        `);

        return;
    }


    // --------------------------------------------------
    // Database Status in Frappe Page Header
    // --------------------------------------------------

    const status_html = `
        <span
            id="ifsc-database-status"
            class="ifsc-record-count ifsc-status-checking"
            title="Checking IFSC database connection"
        >
            <i class="fa fa-spinner fa-spin"></i>
            Checking Database...
        </span>
    `;

    const page_actions = $(page.wrapper).find(
        ".page-head .page-actions .standard-actions"
    );

    page_actions.append(status_html);


    // --------------------------------------------------
    // Page HTML
    // --------------------------------------------------

    const page_html = `
        <div
            id="ifsc-management-app"
            v-scope="IFSCManagement()"
            @vue:mounted="mounted()"
        >

            <div class="ifsc-wrapper">

                <!-- Input Section -->
                <div class="ifsc-section">

                    <div class="ifsc-section-header">
                        <div>
                            <h4>IFSC Management</h4>
                            <p>
                                Enter Bank Code, Branch Code and IFSC Code
                                to fetch records from all three tables.
                            </p>
                        </div>
                    </div>

                    <div class="ifsc-form-grid">

                        <!-- Bank Code -->
                        <div class="ifsc-form-group">
                            <label>
                                Bank Code
                                <span class="required">*</span>
                            </label>

                            <input
                                type="text"
                                class="form-control"
                                v-model="bank_code"
                                placeholder="Enter Bank Code"
                                autocomplete="off"
                            />
                        </div>

                        <!-- Branch Code -->
                        <div class="ifsc-form-group">
                            <label>
                                Branch Code
                                <span class="required">*</span>
                            </label>

                            <input
                                type="text"
                                class="form-control"
                                v-model="branch_code"
                                placeholder="Enter Branch Code"
                                autocomplete="off"
                            />
                        </div>

                        <!-- IFSC Code -->
                        <div class="ifsc-form-group">
                            <label>
                                IFSC Code
                                <span class="required">*</span>
                            </label>

                            <input
                                type="text"
                                class="form-control"
                                v-model="ifsc_code"
                                @input="ifsc_code = ifsc_code.toUpperCase()"
                                placeholder="Enter IFSC Code"
                                autocomplete="off"
                            />
                        </div>

                    </div>

                    <!-- Buttons -->
                    <div class="ifsc-actions">

                        <button
                            class="btn btn-primary"
                            @click="fetchAllData()"
                            :disabled="loading || deleting"
                        >
                            <span v-if="loading">
                                <i class="fa fa-spinner fa-spin"></i>
                                Fetching...
                            </span>

                            <span v-else>
                                <i class="fa fa-search"></i>
                                Fetch
                            </span>
                        </button>

                        <button
                            class="btn btn-default"
                            @click="clearForm()"
                            :disabled="loading || deleting"
                        >
                            <i class="fa fa-undo"></i>
                            Clear
                        </button>

                    </div>

                </div>


                <!-- Results -->
                <div
                    v-if="hasFetched"
                    class="ifsc-results-wrapper"
                >

                    <!-- ================================== -->
                    <!-- BCT RESULTS -->
                    <!-- ================================== -->

                    <div class="ifsc-section">

                        <div class="ifsc-result-header">

                            <div>
                                <h4>1. BCT Records</h4>
                                <p>
                                    Bank Code and Branch Code matching records
                                </p>
                            </div>

                            <span class="ifsc-record-count">
                                {{ results.bct.data.length }} Records
                            </span>

                        </div>

                        <div
                            v-if="results.bct.data.length"
                            class="ifsc-table-wrapper"
                        >

                            <table class="table table-bordered table-hover ifsc-result-table">

                                <thead>
                                    <tr>
                                        <th
                                            v-for="column in results.bct.columns"
                                            :key="column"
                                        >
                                            {{ formatColumn(column) }}
                                        </th>
                                    </tr>
                                </thead>

                                <tbody>
                                    <tr
                                        v-for="(row, index) in results.bct.data"
                                        :key="index"
                                    >
                                        <td
                                            v-for="column in results.bct.columns"
                                            :key="column"
                                        >
                                            {{ displayValue(row[column]) }}
                                        </td>
                                    </tr>
                                </tbody>

                            </table>

                        </div>

                        <div
                            v-else
                            class="ifsc-no-records"
                        >
                            No BCT records found.
                        </div>

                    </div>


                    <!-- ================================== -->
                    <!-- NDT RESULTS -->
                    <!-- ================================== -->

                    <div class="ifsc-section">

                        <div class="ifsc-result-header">

                            <div>
                                <h4>2. NDT Records</h4>
                                <p>
                                    IFSC Code, Bank Code and Branch Code matching records
                                </p>
                            </div>

                            <span class="ifsc-record-count">
                                {{ results.ndt.data.length }} Records
                            </span>

                        </div>

                        <div
                            v-if="results.ndt.data.length"
                            class="ifsc-table-wrapper"
                        >

                            <table class="table table-bordered table-hover ifsc-result-table">

                                <thead>
                                    <tr>
                                        <th
                                            v-for="column in results.ndt.columns"
                                            :key="column"
                                        >
                                            {{ formatColumn(column) }}
                                        </th>
                                    </tr>
                                </thead>

                                <tbody>
                                    <tr
                                        v-for="(row, index) in results.ndt.data"
                                        :key="index"
                                    >
                                        <td
                                            v-for="column in results.ndt.columns"
                                            :key="column"
                                        >
                                            {{ displayValue(row[column]) }}
                                        </td>
                                    </tr>
                                </tbody>

                            </table>

                        </div>

                        <div
                            v-else
                            class="ifsc-no-records"
                        >
                            No NDT records found.
                        </div>

                    </div>


                    <!-- ================================== -->
                    <!-- BRBIC RESULTS -->
                    <!-- ================================== -->

                    <div class="ifsc-section">

                        <div class="ifsc-result-header">

                            <div>
                                <h4>3. BRBIC Records</h4>
                                <p>
                                    IFSC Code matching records
                                </p>
                            </div>

                            <!-- Delete All + Record Count -->
                            <div class="ifsc-brbic-actions">

                                <button
                                    v-if="results.brbic.data.length"
                                    class="btn btn-danger btn-sm ifsc-delete-all-btn"
                                    @click="deleteAllRecords()"
                                    :disabled="deleting || loading"
                                >
                                    <span v-if="deleting">
                                        <i class="fa fa-spinner fa-spin"></i>
                                        Deleting...
                                    </span>

                                    <span v-else>
                                        <i class="fa fa-trash"></i>
                                        Delete All
                                    </span>
                                </button>

                                <span class="ifsc-record-count">
                                    {{ results.brbic.data.length }} Records
                                </span>

                            </div>

                        </div>

                        <div
                            v-if="results.brbic.data.length"
                            class="ifsc-table-wrapper"
                        >

                            <table class="table table-bordered table-hover ifsc-result-table">

                                <thead>
                                    <tr>
                                        <th
                                            v-for="column in results.brbic.columns"
                                            :key="column"
                                        >
                                            {{ formatColumn(column) }}
                                        </th>
                                    </tr>
                                </thead>

                                <tbody>
                                    <tr
                                        v-for="(row, index) in results.brbic.data"
                                        :key="index"
                                    >
                                        <td
                                            v-for="column in results.brbic.columns"
                                            :key="column"
                                        >
                                            {{ displayValue(row[column]) }}
                                        </td>
                                    </tr>
                                </tbody>

                            </table>

                        </div>

                        <div
                            v-else
                            class="ifsc-no-records"
                        >
                            No BRBIC records found.
                        </div>

                    </div>

                </div>


                <!-- Initial State -->
                <div
                    v-if="!hasFetched"
                    class="ifsc-empty-state"
                >

                    <div class="ifsc-empty-icon">
                        <i class="fa fa-database"></i>
                    </div>

                    <h5>Fetch IFSC Records</h5>

                    <p>
                        Enter all three required details and click Fetch
                        to view BCT, NDT and BRBIC records.
                    </p>

                </div>

            </div>

        </div>
    `;


    // --------------------------------------------------
    // CSS
    // --------------------------------------------------

    const page_css = `
        <style>

            #ifsc-management-app {
                width: 100%;
            }

            .ifsc-wrapper {
                width: 100%;
                max-width: 1600px;
                margin: 0 auto;
                padding: 14px 20px 24px;
                display: flex;
                flex-direction: column;
                gap: 16px;
                color: var(--text-color);
                box-sizing: border-box;
                overflow: visible;
            }

            .ifsc-section {
                background: var(--card-bg);
                border: 1px solid var(--border-color);
                border-radius: 10px;
                padding: 19px 21px;
                min-width: 0;
            }

            .ifsc-section-header,
            .ifsc-result-header {
                display: flex;
                justify-content: space-between;
                align-items: center;
                gap: 12px;
                margin-bottom: 20px;
            }

            .ifsc-section-header h4,
            .ifsc-result-header h4 {
                margin: 0 0 6px;
                font-size: 16px;
                font-weight: 600;
                color: var(--heading-color);
            }

            .ifsc-section-header p,
            .ifsc-result-header p {
                margin: 0;
                font-size: 12px;
                color: var(--text-muted);
            }

            /* Input Fields */

            .ifsc-form-grid {
                display: grid;
                grid-template-columns: repeat(3, minmax(0, 1fr));
                gap: 18px;
            }

            .ifsc-form-group {
                display: flex;
                flex-direction: column;
                gap: 7px;
                min-width: 0;
            }

            .ifsc-form-group label {
                font-size: 13px;
                font-weight: 600;
                color: var(--text-color);
                margin-bottom: 0;
            }

            .ifsc-form-group input {
                height: 38px;
                border-radius: 6px;
                font-size: 13px;
                width: 100%;
            }

            .ifsc-form-group input:focus {
                border-color: var(--primary);
                box-shadow: 0 0 0 2px var(--control-bg);
            }

            .required {
                color: var(--red-500);
                margin-left: 2px;
            }

            /* Form Buttons */

            .ifsc-actions {
                display: flex;
                gap: 10px;
                margin-top: 22px;
                align-items: center;
            }

            .ifsc-actions button {
                min-width: 105px;
                height: 36px;
                border-radius: 6px;
                font-size: 13px;
                font-weight: 500;
            }

            /* Results */

            .ifsc-results-wrapper {
                display: flex;
                flex-direction: column;
                gap: 16px;
                min-width: 0;
            }

            .ifsc-result-header {
                margin-bottom: 15px;
            }

            /* Record Count */

            .ifsc-record-count {
                font-size: 12px;
                font-weight: 600;
                padding: 5px 10px;
                border-radius: 20px;
                background: var(--subtle-fg);
                color: var(--text-color);
                white-space: nowrap;
                display: inline-flex;
                align-items: center;
                gap: 6px;
            }

            /* BRBIC Header Actions */

            .ifsc-brbic-actions {
                display: flex;
                align-items: center;
                justify-content: flex-end;
                gap: 10px;
                flex-shrink: 0;
            }

            .ifsc-delete-all-btn {
                font-size: 12px;
                font-weight: 500;
                border-radius: 6px;
                padding: 5px 12px;
                white-space: nowrap;
            }

            /* Database Status */

            #ifsc-database-status {
                margin-right: 10px;
            }

            .ifsc-status-connected {
                background: var(--bg-green);
                color: var(--text-green);
            }

            .ifsc-status-disconnected {
                background: var(--bg-red);
                color: var(--text-red);
            }

            .ifsc-status-checking {
                background: var(--subtle-fg);
                color: var(--text-muted);
            }

            /* Tables */

            .ifsc-table-wrapper {
                width: 100%;
                max-height: 55vh;
                overflow: auto;
                border: 1px solid var(--border-color);
                border-radius: 7px;
            }

            .ifsc-result-table {
                width: 100%;
                margin-bottom: 0;
                font-size: 12px;
                white-space: nowrap;
                border-collapse: separate;
                border-spacing: 0;
            }

            .ifsc-result-table thead th {
                position: sticky;
                top: 0;
                z-index: 2;
                background: var(--subtle-fg);
                color: var(--heading-color);
                font-weight: 600;
                padding: 11px 12px;
                border-bottom: 1px solid var(--border-color);
            }

            .ifsc-result-table tbody td {
                padding: 9px 12px;
                vertical-align: middle;
                color: var(--text-color);
                background: var(--card-bg);
                max-width: 350px;
                overflow: hidden;
                text-overflow: ellipsis;
            }

            .ifsc-result-table tbody tr:hover td {
                background: var(--control-bg);
            }

            /* No Records */

            .ifsc-no-records {
                padding: 22px;
                text-align: center;
                border: 1px dashed var(--border-color);
                border-radius: 7px;
                color: var(--text-muted);
                font-size: 13px;
                background: var(--control-bg);
            }

            /* Initial State */

            .ifsc-empty-state {
                padding: 45px 20px;
                text-align: center;
                border: 1px dashed var(--border-color);
                border-radius: 10px;
                background: var(--card-bg);
            }

            .ifsc-empty-icon {
                font-size: 30px;
                color: var(--text-muted);
                margin-bottom: 12px;
            }

            .ifsc-empty-state h5 {
                font-size: 15px;
                font-weight: 600;
                margin: 0 0 8px;
                color: var(--heading-color);
            }

            .ifsc-empty-state p {
                font-size: 12px;
                color: var(--text-muted);
                margin: 0;
            }

            /* Responsive */

            @media (max-width: 900px) {
                .ifsc-form-grid {
                    grid-template-columns: repeat(2, minmax(0, 1fr));
                }

                .ifsc-wrapper {
                    padding: 12px;
                }
            }

            @media (max-width: 600px) {
                .ifsc-form-grid {
                    grid-template-columns: 1fr;
                    gap: 14px;
                }

                .ifsc-section {
                    padding: 15px;
                }

                .ifsc-section-header,
                .ifsc-result-header {
                    align-items: flex-start;
                }

                .ifsc-actions {
                    width: 100%;
                }

                .ifsc-actions button {
                    flex: 1;
                }

                .ifsc-table-wrapper {
                    max-height: 60vh;
                }

                .ifsc-brbic-actions {
                    flex-wrap: wrap;
                    gap: 6px;
                }

                #ifsc-database-status {
                    font-size: 10px;
                    padding: 4px 7px;
                    margin-right: 4px;
                }
            }

        </style>
    `;


    // --------------------------------------------------
    // Render Page
    // --------------------------------------------------

    page.main.html(page_css + page_html);


    // --------------------------------------------------
    // Petite-Vue Application
    // --------------------------------------------------

    const IFSCManagement = function () {
        return {

            bank_code: "",
            branch_code: "",
            ifsc_code: "",

            loading: false,
            deleting: false,
            hasFetched: false,

            results: {
                bct: {
                    columns: [],
                    data: []
                },

                ndt: {
                    columns: [],
                    data: []
                },

                brbic: {
                    columns: [],
                    data: []
                }
            },


            // ------------------------------------------
            // Mounted
            // ------------------------------------------

            mounted() {
                console.log("IFSC Management initialized");

                this.checkDatabaseConnection();
            },


            // ------------------------------------------
            // Database Connection Status
            // ------------------------------------------

            checkDatabaseConnection() {
                const status_element = $("#ifsc-database-status");

                status_element
                    .removeClass(
                        "ifsc-status-connected ifsc-status-disconnected"
                    )
                    .addClass("ifsc-status-checking")
                    .html(`
                        <i class="fa fa-spinner fa-spin"></i>
                        Checking Database...
                    `)
                    .attr(
                        "title",
                        "Checking IFSC database connection"
                    );

                frappe.call({
                    method: "banking_api.banking_api.page.ifsc_management.ifsc_management.check_ifsc_database_connection",

                    callback: (r) => {
                        const result = r.message || {};

                        if (result.status === "success") {

                            status_element
                                .removeClass(
                                    "ifsc-status-checking ifsc-status-disconnected"
                                )
                                .addClass("ifsc-status-connected")
                                .html(`
                                    <i class="fa fa-check-circle"></i>
                                    Database Connected
                                `)
                                .attr(
                                    "title",
                                    `Connected to ${result.database || "IFSC Database"}`
                                );

                        } else {

                            status_element
                                .removeClass(
                                    "ifsc-status-checking ifsc-status-connected"
                                )
                                .addClass("ifsc-status-disconnected")
                                .html(`
                                    <i class="fa fa-times-circle"></i>
                                    Database Not Connected
                                `)
                                .attr(
                                    "title",
                                    result.message || "Database connection failed."
                                );

                        }
                    },

                    error: () => {
                        status_element
                            .removeClass(
                                "ifsc-status-checking ifsc-status-connected"
                            )
                            .addClass("ifsc-status-disconnected")
                            .html(`
                                <i class="fa fa-times-circle"></i>
                                Database Not Connected
                            `)
                            .attr(
                                "title",
                                "Unable to check database connection."
                            );
                    }
                });
            },


            // ------------------------------------------
            // Empty Results
            // ------------------------------------------

            emptyResults() {
                return {
                    bct: {
                        columns: [],
                        data: []
                    },

                    ndt: {
                        columns: [],
                        data: []
                    },

                    brbic: {
                        columns: [],
                        data: []
                    }
                };
            },


            // ------------------------------------------
            // Clear Form
            // ------------------------------------------

            clearForm() {
                this.bank_code = "";
                this.branch_code = "";
                this.ifsc_code = "";

                this.results = this.emptyResults();

                this.hasFetched = false;
            },


            // ------------------------------------------
            // Format Column Names
            // ------------------------------------------

            formatColumn(column) {
                if (!column) {
                    return "";
                }

                return String(column)
                    .replace(/_/g, " ")
                    .replace(/\b\w/g, function (character) {
                        return character.toUpperCase();
                    });
            },


            // ------------------------------------------
            // Display Values
            // ------------------------------------------

            displayValue(value) {
                if (
                    value === null ||
                    value === undefined ||
                    value === ""
                ) {
                    return "-";
                }

                return String(value);
            },


            // ------------------------------------------
            // Validate Inputs
            // ------------------------------------------

            validateInputs() {
                this.bank_code = String(
                    this.bank_code || ""
                ).trim();

                this.branch_code = String(
                    this.branch_code || ""
                ).trim();

                // Always convert IFSC to uppercase
                this.ifsc_code = String(
                    this.ifsc_code || ""
                ).trim().toUpperCase();


                if (!this.bank_code) {
                    frappe.msgprint({
                        title: "Missing Bank Code",
                        indicator: "red",
                        message: "Please enter Bank Code."
                    });

                    return false;
                }


                if (!this.branch_code) {
                    frappe.msgprint({
                        title: "Missing Branch Code",
                        indicator: "red",
                        message: "Please enter Branch Code."
                    });

                    return false;
                }


                if (!this.ifsc_code) {
                    frappe.msgprint({
                        title: "Missing IFSC Code",
                        indicator: "red",
                        message: "Please enter IFSC Code."
                    });

                    return false;
                }


                // Existing protected-record validation
                if (
                    this.bank_code.toLowerCase() === "smsc"
                ) {
                    frappe.msgprint({
                        title: "Operation Restricted",
                        indicator: "red",
                        message: "Bank Code SMSC is protected and cannot be fetched."
                    });

                    return false;
                }


                if (
                    this.ifsc_code.toLowerCase() === "icic0000104"
                ) {
                    frappe.msgprint({
                        title: "Operation Restricted",
                        indicator: "red",
                        message: "IFSC Code ICIC0000104 is protected and cannot be fetched."
                    });

                    return false;
                }

                return true;
            },


            // ------------------------------------------
            // Fetch All Three Tables
            // ------------------------------------------

            fetchAllData() {
                if (this.loading || this.deleting) {
                    return;
                }

                if (!this.validateInputs()) {
                    return;
                }

                this.loading = true;
                this.hasFetched = false;
                this.results = this.emptyResults();

                frappe.call({
                    method: "banking_api.banking_api.page.ifsc_management.ifsc_management.fetch_all_ifsc_data",

                    args: {
                        bank_code: this.bank_code,
                        branch_code: this.branch_code,
                        ifsc_code: this.ifsc_code
                    },

                    callback: (r) => {
                        this.loading = false;

                        if (
                            r.message &&
                            r.message.success &&
                            r.message.results
                        ) {
                            const response = r.message.results;

                            this.results = {
                                bct: response.bct || {
                                    columns: [],
                                    data: []
                                },

                                ndt: response.ndt || {
                                    columns: [],
                                    data: []
                                },

                                brbic: response.brbic || {
                                    columns: [],
                                    data: []
                                }
                            };

                            this.hasFetched = true;

                            const totalRecords =
                                this.results.bct.data.length +
                                this.results.ndt.data.length +
                                this.results.brbic.data.length;

                            frappe.show_alert({
                                message: `${totalRecords} record(s) fetched successfully.`,
                                indicator: "green"
                            });

                        } else {

                            this.results = this.emptyResults();
                            this.hasFetched = true;

                            frappe.msgprint({
                                title: "Fetch Failed",
                                indicator: "red",
                                message: "Unable to fetch IFSC records."
                            });

                        }
                    },

                    error: (error) => {
                        this.loading = false;

                        console.error(
                            "IFSC Fetch Error:",
                            error
                        );

                        frappe.msgprint({
                            title: "Fetch Failed",
                            indicator: "red",
                            message: "An error occurred while fetching IFSC records. Please check the Error Log."
                        });
                    }
                });
            },


            // ------------------------------------------
            // Delete All BRBIC Records
            // ------------------------------------------

            deleteAllRecords() {
                if (this.deleting || this.loading) {
                    return;
                }

                const records = this.results.brbic.data;

                if (!records.length) {
                    frappe.msgprint({
                        title: "No Records",
                        indicator: "orange",
                        message: "There are no BRBIC records available to delete."
                    });

                    return;
                }

                // Get IFSC from fetched BRBIC records
                const ifsc = String(
                    records[0].bank_identifier || this.ifsc_code || ""
                ).trim().toUpperCase();


                if (!ifsc) {
                    frappe.msgprint({
                        title: "Missing IFSC Code",
                        indicator: "red",
                        message: "Unable to identify the BRBIC record."
                    });

                    return;
                }


                // Existing protected-record validation
                if (ifsc.toLowerCase() === "icic0000104") {
                    frappe.msgprint({
                        title: "Operation Restricted",
                        indicator: "red",
                        message: "IFSC Code ICIC0000104 is protected and cannot be deleted."
                    });

                    return;
                }


                const record_count = records.length;

                frappe.confirm(
                    `Are you sure you want to delete all ${record_count} BRBIC record(s) for IFSC Code <b>${frappe.utils.escape_html(ifsc)}</b>?`,

                    () => {
                        this.performDelete(ifsc);
                    }
                );
            },


            // ------------------------------------------
            // Perform BRBIC Deletion
            // ------------------------------------------

            performDelete(ifsc) {
                this.deleting = true;

                frappe.call({
                    method: "banking_api.banking_api.page.ifsc_management.ifsc_management.delete_ifsc_record",

                    args: {
                        ifsc_code: ifsc
                    },

                    callback: (r) => {
                        this.deleting = false;

                        if (
                            r.message &&
                            r.message.success
                        ) {

                            // Remove all deleted BRBIC records from UI
                            this.results.brbic.data =
                                this.results.brbic.data.filter(
                                    row =>
                                        String(
                                            row.bank_identifier || ""
                                        )
                                            .trim()
                                            .toUpperCase() !== ifsc
                                );


                            if (r.message.audit_logged) {

                                frappe.msgprint({
                                    title: "Deletion Successful",
                                    indicator: "green",
                                    message: r.message.message ||
                                        "BRBIC records deleted successfully and audit log created."
                                });

                            } else {

                                frappe.msgprint({
                                    title: "Deletion Successful",
                                    indicator: "orange",
                                    message: r.message.message ||
                                        "BRBIC records deleted successfully, but audit logging failed. Please check Error Log."
                                });

                            }

                        } else {

                            frappe.msgprint({
                                title: "Deletion Failed",
                                indicator: "red",
                                message: (
                                    r.message &&
                                    r.message.message
                                ) || "Unable to delete BRBIC records."
                            });

                        }
                    },

                    error: (error) => {
                        this.deleting = false;

                        console.error(
                            "BRBIC Delete Error:",
                            error
                        );

                        frappe.msgprint({
                            title: "Deletion Failed",
                            indicator: "red",
                            message: "An error occurred while deleting BRBIC records. Please check the Error Log."
                        });
                    }
                });
            }

        };
    };


    // --------------------------------------------------
    // Mount Petite-Vue
    // --------------------------------------------------

    const app = PetiteVue.createApp({
        IFSCManagement
    });

    app.mount("#ifsc-management-app");
}
