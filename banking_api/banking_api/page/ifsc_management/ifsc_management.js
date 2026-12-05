
frappe.pages['ifsc-management'].on_page_load = function (wrapper) {

    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: 'IFSC Code Management',
        single_column: true
    });

    // =====================================================
    // ACCESS VALIDATION
    // =====================================================

    const roles = frappe.user_roles || [];
    const user = frappe.session.user;

    if (
        user !== "Administrator" &&
        !roles.includes("IFSC Code Management") &&
        !roles.includes("System Manager")
    ) {
        page.main.html(`
            <div style="padding:80px 20px;text-align:center;">
                <div style="font-size:50px;margin-bottom:15px;">🔒</div>
                <h3>Access Restricted</h3>
                <p class="text-muted">
                    You are not authorized to access IFSC Code Management.
                </p>
            </div>
        `);
        return;
    }

    // =====================================================
    // LOAD PETITE-VUE
    // =====================================================

    frappe.require('/assets/sahayog/js/petite-vue.iife.js', () => {

        page.main.html(`

            <style>
                .page-head {
                    display: none;
                }

                .ifsc-wrapper {
                    max-width: 1250px;
                    margin: 25px auto;
                    padding: 0 20px 40px;
                    color: var(--text-color);
                }

                .ifsc-header {
                    padding: 30px;
                    border-radius: 14px;
                    background: var(--card-bg);
                    border: 1px solid var(--border-color);
                    margin-bottom: 25px;
                }

                .ifsc-header-content {
                    display: flex;
                    align-items: center;
                    justify-content: space-between;
                    gap: 20px;
                }

                .ifsc-brand {
                    display: flex;
                    align-items: center;
                    gap: 17px;
                }

                .ifsc-brand-icon {
                    width: 58px;
                    height: 58px;
                    border-radius: 14px;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    font-size: 27px;
                    background: var(--subtle-accent);
                    flex-shrink: 0;
                }

                .ifsc-header h2 {
                    font-size: 23px;
                    font-weight: 700;
                    margin: 0 0 7px;
                }

                .ifsc-header p {
                    margin: 0;
                    font-size: 13px;
                    color: var(--text-muted);
                }

                .ifsc-header-badge {
                    display: inline-flex;
                    align-items: center;
                    gap: 7px;
                    padding: 8px 13px;
                    border-radius: 30px;
                    font-size: 12px;
                    font-weight: 600;
                    background: var(--subtle-accent);
                    white-space: nowrap;
                }

                .ifsc-online-dot {
                    width: 8px;
                    height: 8px;
                    background: #16a34a;
                    border-radius: 50%;
                }

                .ifsc-section {
                    background: var(--card-bg);
                    border: 1px solid var(--border-color);
                    border-radius: 14px;
                    padding: 25px;
                    margin-bottom: 22px;
                }

                .ifsc-section-heading {
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                    gap: 10px;
                    margin-bottom: 20px;
                }

                .ifsc-section-title {
                    font-size: 16px;
                    font-weight: 700;
                    margin: 0;
                }

                .ifsc-section-subtitle {
                    font-size: 12px;
                    color: var(--text-muted);
                    margin-top: 5px;
                }

                .ifsc-step-number {
                    display: inline-flex;
                    align-items: center;
                    justify-content: center;
                    width: 27px;
                    height: 27px;
                    border-radius: 8px;
                    background: var(--subtle-accent);
                    font-size: 12px;
                    font-weight: 700;
                    margin-right: 9px;
                }

                .ifsc-query-grid {
                    display: grid;
                    grid-template-columns: repeat(3, 1fr);
                    gap: 15px;
                }

                .ifsc-query-card {
                    position: relative;
                    padding: 20px;
                    border: 1px solid var(--border-color);
                    border-radius: 12px;
                    cursor: pointer;
                    background: var(--card-bg);
                    transition: all 0.2s ease;
                    text-align: left;
                    width: 100%;
                }

                .ifsc-query-card:hover {
                    border-color: var(--primary);
                    transform: translateY(-2px);
                    box-shadow: 0 5px 18px rgba(0,0,0,0.06);
                }

                .ifsc-query-card.active {
                    border: 1.5px solid var(--primary);
                    background: var(--subtle-accent);
                    box-shadow: 0 0 0 2px rgba(59,130,246,0.08);
                }

                .ifsc-query-icon {
                    width: 43px;
                    height: 43px;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    border-radius: 11px;
                    font-size: 21px;
                    margin-bottom: 15px;
                    background: var(--subtle-accent);
                }

                .ifsc-query-card h4 {
                    font-size: 14px;
                    font-weight: 700;
                    margin: 0 0 7px;
                }

                .ifsc-query-card p {
                    font-size: 12px;
                    color: var(--text-muted);
                    line-height: 1.6;
                    margin: 0;
                }

                .ifsc-selected-check {
                    position: absolute;
                    right: 15px;
                    top: 15px;
                    width: 21px;
                    height: 21px;
                    border-radius: 50%;
                    background: var(--primary);
                    color: white;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    font-size: 12px;
                }

                .ifsc-form-grid {
                    display: grid;
                    grid-template-columns: repeat(2, 1fr);
                    gap: 20px;
                }

                .ifsc-field {
                    min-width: 0;
                }

                .ifsc-field label {
                    display: block;
                    font-size: 13px;
                    font-weight: 600;
                    margin-bottom: 8px;
                }

                .ifsc-required {
                    color: var(--red);
                    margin-left: 3px;
                }

                .ifsc-input {
                    width: 100%;
                    height: 43px;
                    padding: 9px 13px;
                    border: 1px solid var(--border-color);
                    border-radius: 8px;
                    background: var(--control-bg);
                    color: var(--text-color);
                    outline: none;
                    font-size: 13px;
                    transition: border 0.2s;
                }

                .ifsc-input:focus {
                    border-color: var(--primary);
                    box-shadow: 0 0 0 3px rgba(59,130,246,0.10);
                }

                .ifsc-input::placeholder {
                    color: var(--text-light);
                }

                .ifsc-help {
                    font-size: 11px;
                    color: var(--text-muted);
                    margin-top: 7px;
                    line-height: 1.5;
                }

                .ifsc-actions {
                    display: flex;
                    align-items: center;
                    justify-content: space-between;
                    flex-wrap: wrap;
                    gap: 12px;
                    margin-top: 25px;
                    padding-top: 20px;
                    border-top: 1px solid var(--border-color);
                }

                .ifsc-primary-btn {
                    height: 43px;
                    padding: 0 23px;
                    border: none;
                    border-radius: 8px;
                    background: var(--primary);
                    color: white;
                    font-size: 13px;
                    font-weight: 600;
                    cursor: pointer;
                    display: inline-flex;
                    align-items: center;
                    justify-content: center;
                    gap: 9px;
                    transition: all 0.2s;
                }

                .ifsc-primary-btn:hover:not(:disabled) {
                    filter: brightness(0.93);
                    transform: translateY(-1px);
                }

                .ifsc-primary-btn:disabled {
                    opacity: 0.6;
                    cursor: not-allowed;
                }

                .ifsc-secondary-btn {
                    height: 40px;
                    padding: 0 16px;
                    border: 1px solid var(--border-color);
                    border-radius: 8px;
                    background: var(--card-bg);
                    color: var(--text-color);
                    font-size: 12px;
                    font-weight: 600;
                    cursor: pointer;
                }

                .ifsc-delete-btn {
                    padding: 7px 13px;
                    border-radius: 7px;
                    background: var(--red);
                    color: white;
                    border: none;
                    font-size: 11px;
                    font-weight: 600;
                    cursor: pointer;
                }

                .ifsc-delete-btn:disabled {
                    opacity: 0.5;
                    cursor: not-allowed;
                }

                .ifsc-spinner {
                    width: 15px;
                    height: 15px;
                    border: 2px solid rgba(255,255,255,0.35);
                    border-top-color: white;
                    border-radius: 50%;
                    animation: ifsc-spin 0.7s linear infinite;
                }

                @keyframes ifsc-spin {
                    to {
                        transform: rotate(360deg);
                    }
                }

                .ifsc-alert {
                    padding: 13px 16px;
                    border-radius: 9px;
                    margin-bottom: 18px;
                    display: flex;
                    align-items: flex-start;
                    gap: 11px;
                    font-size: 13px;
                    line-height: 1.6;
                }

                .ifsc-alert-error {
                    background: var(--alert-bg);
                    border: 1px solid var(--red);
                }

                .ifsc-alert-success {
                    background: var(--subtle-accent);
                    border: 1px solid var(--border-color);
                }

                .ifsc-results-header {
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                    flex-wrap: wrap;
                    gap: 12px;
                    margin-bottom: 20px;
                }

                .ifsc-results-title {
                    font-size: 16px;
                    font-weight: 700;
                    margin: 0;
                }

                .ifsc-record-count {
                    display: inline-flex;
                    align-items: center;
                    gap: 6px;
                    padding: 7px 12px;
                    border-radius: 20px;
                    background: var(--subtle-accent);
                    font-size: 11px;
                    font-weight: 700;
                }

                .ifsc-table-wrapper {
                    width: 100%;
                    overflow-x: auto;
                    border: 1px solid var(--border-color);
                    border-radius: 9px;
                }

                .ifsc-table {
                    width: 100%;
                    border-collapse: collapse;
                    font-size: 12px;
                    white-space: nowrap;
                    margin: 0;
                }

                .ifsc-table th {
                    padding: 13px 15px;
                    background: var(--subtle-accent);
                    color: var(--text-color);
                    font-weight: 700;
                    font-size: 11px;
                    text-transform: uppercase;
                    letter-spacing: 0.3px;
                    border-bottom: 1px solid var(--border-color);
                    text-align: left;
                }

                .ifsc-table td {
                    padding: 12px 15px;
                    border-bottom: 1px solid var(--border-color);
                    color: var(--text-color);
                    max-width: 280px;
                    overflow: hidden;
                    text-overflow: ellipsis;
                }

                .ifsc-table tbody tr:last-child td {
                    border-bottom: none;
                }

                .ifsc-table tbody tr:hover {
                    background: var(--subtle-accent);
                }

                .ifsc-empty {
                    text-align: center;
                    padding: 55px 20px;
                }

                .ifsc-empty-icon {
                    font-size: 42px;
                    margin-bottom: 12px;
                }

                .ifsc-empty h4 {
                    font-size: 15px;
                    font-weight: 700;
                    margin-bottom: 7px;
                }

                .ifsc-empty p {
                    color: var(--text-muted);
                    font-size: 12px;
                    margin: 0;
                }

                .ifsc-results-note {
                    font-size: 11px;
                    color: var(--text-muted);
                    margin-top: 13px;
                }

                @media(max-width: 768px) {

                    .ifsc-wrapper {
                        padding: 0 12px 30px;
                    }

                    .ifsc-header {
                        padding: 20px;
                    }

                    .ifsc-header-content {
                        align-items: flex-start;
                        flex-direction: column;
                    }

                    .ifsc-query-grid {
                        grid-template-columns: 1fr;
                    }

                    .ifsc-form-grid {
                        grid-template-columns: 1fr;
                        gap: 15px;
                    }

                    .ifsc-section {
                        padding: 18px;
                    }

                    .ifsc-header h2 {
                        font-size: 19px;
                    }

                }

            </style>


            <div id="ifsc-management-app" v-scope>

                <div class="ifsc-wrapper">

                    <!-- HEADER -->

                    <div class="ifsc-header">

                        <div class="ifsc-header-content">

                            <div class="ifsc-brand">

                                <div class="ifsc-brand-icon">
                                    🏦
                                </div>

                                <div>
                                    <h2>IFSC Code Management</h2>

                                    <p>
                                        Manage, retrieve and maintain bank
                                        IFSC records from Finacle database.
                                    </p>
                                </div>

                            </div>

                            <div class="ifsc-header-badge">
                                <span class="ifsc-online-dot"></span>
                                Database Operations
                            </div>

                        </div>

                    </div>


                    <!-- ERROR MESSAGE -->

                    <div v-if="error_message"
                        class="ifsc-alert ifsc-alert-error">

                        <span>⚠️</span>

                        <div>
                            <strong>Operation Failed</strong>
                            <div>[[ error_message ]]</div>
                        </div>

                    </div>


                    <!-- SUCCESS MESSAGE -->

                    <div v-if="success_message"
                        class="ifsc-alert ifsc-alert-success">

                        <span>✓</span>

                        <div>
                            <strong>Success</strong>
                            <div>[[ success_message ]]</div>
                        </div>

                    </div>


                    <!-- STEP 1: QUERY SELECTION -->

                    <div class="ifsc-section">

                        <div class="ifsc-section-heading">

                            <div>
                                <h3 class="ifsc-section-title">
                                    <span class="ifsc-step-number">01</span>
                                    Select Operation
                                </h3>

                                <div class="ifsc-section-subtitle">
                                    Choose which database table you want to access.
                                </div>
                            </div>

                        </div>


                        <div class="ifsc-query-grid">

                            <!-- BCT -->

                            <button
                                type="button"
                                class="ifsc-query-card"
                                :class="{active: query_type === 'bct'}"
                                @click="selectQuery('bct')">

                                <span
                                    v-if="query_type === 'bct'"
                                    class="ifsc-selected-check">
                                    ✓
                                </span>

                                <div class="ifsc-query-icon">🏛️</div>

                                <h4>BCT Details</h4>

                                <p>
                                    Fetch bank and branch information
                                    using Bank Code and Branch Code.
                                </p>

                            </button>


                            <!-- NDT -->

                            <button
                                type="button"
                                class="ifsc-query-card"
                                :class="{active: query_type === 'ndt'}"
                                @click="selectQuery('ndt')">

                                <span
                                    v-if="query_type === 'ndt'"
                                    class="ifsc-selected-check">
                                    ✓
                                </span>

                                <div class="ifsc-query-icon">📋</div>

                                <h4>NDT Details</h4>

                                <p>
                                    Fetch bank directory information
                                    using IFSC, Bank Code and Branch Code.
                                </p>

                            </button>


                            <!-- BRBIC -->

                            <button
                                type="button"
                                class="ifsc-query-card"
                                :class="{active: query_type === 'brbic'}"
                                @click="selectQuery('brbic')">

                                <span
                                    v-if="query_type === 'brbic'"
                                    class="ifsc-selected-check">
                                    ✓
                                </span>

                                <div class="ifsc-query-icon">🔍</div>

                                <h4>BRBIC Details</h4>

                                <p>
                                    Fetch IFSC records using Bank Identifier.
                                    Supports record deletion.
                                </p>

                            </button>

                        </div>

                    </div>


                    <!-- STEP 2: INPUT FORM -->

                    <div v-if="query_type"
                        class="ifsc-section">

                        <div class="ifsc-section-heading">

                            <div>

                                <h3 class="ifsc-section-title">
                                    <span class="ifsc-step-number">02</span>
                                    Enter Search Details
                                </h3>

                                <div class="ifsc-section-subtitle">
                                    Enter the required information to fetch records.
                                </div>

                            </div>

                        </div>


                        <div class="ifsc-form-grid">

                            <!-- IFSC CODE -->

                            <div
                                v-if="query_type === 'ndt' || query_type === 'brbic'"
                                class="ifsc-field">

                                <label>
                                    IFSC Code
                                    <span class="ifsc-required">*</span>
                                </label>

                                <input
                                    type="text"
                                    class="ifsc-input"
                                    placeholder="Enter IFSC Code"
                                    v-model="ifsc_code"
                                    @keyup.enter="fetchData()">

                                <div class="ifsc-help">
                                    Enter the IFSC Code to search for the bank record.
                                </div>

                            </div>


                            <!-- BANK CODE -->

                            <div
                                v-if="query_type === 'bct' || query_type === 'ndt'"
                                class="ifsc-field">

                                <label>
                                    Bank Code
                                    <span class="ifsc-required">*</span>
                                </label>

                                <input
                                    type="text"
                                    class="ifsc-input"
                                    placeholder="Enter numeric Bank Code"
                                    v-model="bank_code"
                                    @input="bank_code = bank_code.replace(/[^0-9]/g, '')"
                                    @keyup.enter="fetchData()">

                                <div class="ifsc-help">
                                    Only numeric values are accepted.
                                </div>

                            </div>


                            <!-- BRANCH CODE -->

                            <div
                                v-if="query_type === 'bct' || query_type === 'ndt'"
                                class="ifsc-field">

                                <label>
                                    Branch Code
                                    <span class="ifsc-required">*</span>
                                </label>

                                <input
                                    type="text"
                                    class="ifsc-input"
                                    placeholder="Enter numeric Branch Code"
                                    v-model="branch_code"
                                    @input="branch_code = branch_code.replace(/[^0-9]/g, '')"
                                    @keyup.enter="fetchData()">

                                <div class="ifsc-help">
                                    Only numeric values are accepted.
                                </div>

                            </div>

                        </div>


                        <!-- ACTIONS -->

                        <div class="ifsc-actions">

                            <div class="text-muted"
                                style="font-size:11px;">

                                <span class="ifsc-required">*</span>
                                Required fields

                            </div>


                            <div style="display:flex;gap:10px;">

                                <button
                                    type="button"
                                    class="ifsc-secondary-btn"
                                    @click="clearForm()">

                                    Clear

                                </button>


                                <button
                                    type="button"
                                    class="ifsc-primary-btn"
                                    @click="fetchData()"
                                    :disabled="loading">

                                    <span v-if="loading"
                                        class="ifsc-spinner">
                                    </span>

                                    <span v-if="loading">
                                        Fetching Records...
                                    </span>

                                    <span v-else>
                                        ↗ Fetch Records
                                    </span>

                                </button>

                            </div>

                        </div>

                    </div>


                    <!-- STEP 3: RESULTS -->

                    <div v-if="show_results"
                        class="ifsc-section">

                        <div class="ifsc-results-header">

                            <div>

                                <h3 class="ifsc-results-title">
                                    <span class="ifsc-step-number">03</span>
                                    Query Results
                                </h3>

                                <div class="ifsc-section-subtitle">
                                    Database response for your selected operation.
                                </div>

                            </div>

                            <div class="ifsc-record-count">
                                📄 [[ results.length ]] Records Found
                            </div>

                        </div>


                        <!-- EMPTY STATE -->

                        <div v-if="results.length === 0"
                            class="ifsc-empty">

                            <div class="ifsc-empty-icon">📭</div>

                            <h4>No Records Found</h4>

                            <p>
                                No matching records were returned from the database.
                                Please verify your search details and try again.
                            </p>

                        </div>


                        <!-- DATA TABLE -->

                        <div v-if="results.length > 0">

                            <div class="ifsc-table-wrapper">

                                <table class="ifsc-table">

                                    <thead>

                                        <tr>

                                            <th
                                                v-for="column in columns"
                                                :key="column">

                                                [[ formatColumn(column) ]]

                                            </th>

                                            <th v-if="query_type === 'brbic'">
                                                ACTION
                                            </th>

                                        </tr>

                                    </thead>


                                    <tbody>

                                        <tr
                                            v-for="(row, index) in results"
                                            :key="index">

                                            <td
                                                v-for="column in columns"
                                                :key="column"
                                                :title="formatValue(row[column])">

                                                [[ formatValue(row[column]) ]]

                                            </td>


                                            <td v-if="query_type === 'brbic'">

                                                <button
                                                    type="button"
                                                    class="ifsc-delete-btn"
                                                    @click="deleteRecord(row)"
                                                    :disabled="!!deleting_ifsc">

                                                    <span v-if="deleting_ifsc === row.bank_identifier">
                                                        Deleting...
                                                    </span>

                                                    <span v-else>
                                                        🗑 Delete
                                                    </span>

                                                </button>

                                            </td>

                                        </tr>

                                    </tbody>

                                </table>

                            </div>


                            <div class="ifsc-results-note">

                                Showing [[ results.length ]] records returned by the database.

                                <span v-if="query_type === 'brbic'">
                                    Delete is available only for fetched BRBIC records.
                                </span>

                            </div>

                        </div>

                    </div>


                    <!-- FOOTER -->

                    <div style="
                        text-align:center;
                        padding:15px;
                        color:var(--text-muted);
                        font-size:11px;
                    ">

                        IFSC Code Management
                        <span style="margin:0 6px;">•</span>
                        Banking Operations

                    </div>

                </div>

            </div>

        `);


        // =================================================
        // PETITE-VUE APPLICATION
        // =================================================

        PetiteVue.createApp({

            $delimiters: ['[[', ']]'],

            // FORM STATE

            query_type: '',

            ifsc_code: '',
            bank_code: '',
            branch_code: '',

            // RESULT STATE

            columns: [],
            results: [],

            show_results: false,

            // LOADING STATE

            loading: false,
            deleting_ifsc: '',

            request_id: 0,

            // MESSAGE STATE

            error_message: '',
            success_message: '',


            // =============================================
            // SELECT QUERY
            // =============================================

            selectQuery(query) {

                this.query_type = query;

                this.resetForm();

            },


            // =============================================
            // RESET FORM
            // =============================================

            resetForm() {

                this.request_id++;

                this.loading = false;
                this.deleting_ifsc = '';

                this.ifsc_code = '';
                this.bank_code = '';
                this.branch_code = '';

                this.columns = [];
                this.results = [];

                this.show_results = false;

                this.error_message = '';
                this.success_message = '';

            },


            // =============================================
            // CLEAR FORM
            // =============================================

            clearForm() {

                this.resetForm();

            },


            // =============================================
            // VALIDATE FORM
            // =============================================

            validateForm() {

                this.error_message = '';

                if (!this.query_type) {

                    this.error_message =
                        'Please select an operation first.';

                    return false;

                }


                // IFSC CODE: MANDATORY ONLY
                // No format, length or pattern validation.

                if (
                    this.query_type === 'ndt' ||
                    this.query_type === 'brbic'
                ) {

                    if (!this.ifsc_code || !this.ifsc_code.trim()) {

                        this.error_message =
                            'IFSC Code is mandatory.';

                        return false;

                    }

                }


                // BANK CODE AND BRANCH CODE: NUMERIC ONLY

                if (
                    this.query_type === 'bct' ||
                    this.query_type === 'ndt'
                ) {

                    if (
                        !this.bank_code ||
                        !/^\d+$/.test(this.bank_code)
                    ) {

                        this.error_message =
                            'Bank Code is mandatory and must contain only numeric values.';

                        return false;

                    }


                    if (
                        !this.branch_code ||
                        !/^\d+$/.test(this.branch_code)
                    ) {

                        this.error_message =
                            'Branch Code is mandatory and must contain only numeric values.';

                        return false;

                    }

                }

                return true;

            },


            // =============================================
            // FETCH DATA
            // =============================================

            async fetchData() {

                if (this.loading) {
                    return;
                }

                if (!this.validateForm()) {
                    return;
                }

                const currentRequest = ++this.request_id;

                const requestData = {

                    query_type: this.query_type,

                    ifsc_code: this.ifsc_code.trim(),

                    bank_code: this.bank_code.trim(),

                    branch_code: this.branch_code.trim()

                };


                this.loading = true;

                this.error_message = '';
                this.success_message = '';

                this.results = [];
                this.columns = [];

                this.show_results = false;


                try {

                    const response = await frappe.call({

                        method: 'banking_api.banking_api.page.ifsc_management.ifsc_management.fetch_ifsc_data',

                        args: requestData

                    });


                    if (currentRequest !== this.request_id) {
                        return;
                    }


                    const data = response.message || {};

                    this.columns = data.columns || [];
                    this.results = data.data || [];

                    this.show_results = true;


                    if (this.results.length === 0) {

                        this.success_message =
                            'Query executed successfully. No matching records found.';

                    } else {

                        this.success_message =
                            `${this.results.length} record(s) fetched successfully.`;

                    }


                } catch (error) {

                    if (currentRequest !== this.request_id) {
                        return;
                    }

                    this.error_message =
                        error?.message ||
                        'Unable to fetch records. Please try again.';


                } finally {

                    if (currentRequest === this.request_id) {

                        this.loading = false;

                    }

                }

            },


            // =============================================
            // FORMAT COLUMN NAME
            // =============================================

            formatColumn(column) {

                if (!column) {
                    return '';
                }

                return column
                    .replace(/_/g, ' ')
                    .replace(/\b\w/g, char => char.toUpperCase());

            },


            // =============================================
            // FORMAT RESULT VALUE
            // =============================================

            formatValue(value) {

                if (value === null || value === undefined || value === '') {
                    return '-';
                }

                if (typeof value === 'object') {
                    return JSON.stringify(value);
                }

                return String(value);

            },


            // =============================================
            // DELETE BRBIC RECORD
            // =============================================

            deleteRecord(row) {

                if (this.deleting_ifsc) {
                    return;
                }

                const ifsc = row.bank_identifier;

                if (!ifsc) {

                    frappe.msgprint({
                        title: 'Missing Information',
                        indicator: 'red',
                        message: 'Bank Identifier not found in the selected record.'
                    });

                    return;

                }


                const safeIFSC = frappe.utils.escape_html(ifsc);

                frappe.confirm(

                    `
                        <div style="padding:5px 0;">

                            <div style="
                                font-size:35px;
                                text-align:center;
                                margin-bottom:15px;
                            ">
                                ⚠️
                            </div>

                            <h4 style="text-align:center;">
                                Confirm IFSC Deletion
                            </h4>

                            <p style="text-align:center;color:var(--text-muted);">
                                Are you sure you want to delete this IFSC record?
                            </p>

                            <div style="
                                padding:13px;
                                border-radius:8px;
                                background:var(--subtle-accent);
                                text-align:center;
                                margin-top:15px;
                            ">

                                <strong>IFSC Code</strong>

                                <div style="
                                    font-size:16px;
                                    font-weight:700;
                                    margin-top:5px;
                                ">
                                    ${safeIFSC}
                                </div>

                            </div>

                            <p style="
                                color:var(--red);
                                font-size:12px;
                                margin-top:15px;
                                text-align:center;
                            ">
                                This action cannot be undone.
                            </p>

                        </div>
                    `,

                    async () => {

                        this.deleting_ifsc = ifsc;

                        this.error_message = '';
                        this.success_message = '';


                        try {

                            const response = await frappe.call({

                                method: 'banking_api.banking_api.page.ifsc_management.ifsc_management.delete_ifsc_record',

                                args: {
                                    ifsc_code: ifsc
                                }

                            });


                            const data = response.message || {};


                            if (data.success) {

                                this.results = this.results.filter(
                                    item =>
                                        item.bank_identifier !== ifsc
                                );

                                this.success_message = data.message;


                                if (!data.audit_logged) {

                                    frappe.msgprint({

                                        title: 'Audit Log Warning',

                                        indicator: 'orange',

                                        message: data.message

                                    });

                                } else {

                                    frappe.show_alert({

                                        message: 'IFSC record deleted successfully.',

                                        indicator: 'green'

                                    }, 5);

                                }

                            } else {

                                this.error_message =
                                    data.message || 'Unable to delete record.';

                            }


                        } catch (error) {

                            this.error_message =
                                error?.message ||
                                'Unable to delete IFSC record.';


                        } finally {

                            this.deleting_ifsc = '';

                        }

                    }

                );

            }

        }).mount('#ifsc-management-app');

    });

};
