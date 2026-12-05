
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
                <div style="font-size:45px;margin-bottom:12px;">🔒</div>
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

                /* =========================================
                   MAIN PAGE LAYOUT
                ========================================= */

                .page-head {
                    display: none;
                }

                .ifsc-wrapper {
                    width: 100%;
                    max-width: 1600px;
                    margin: 0 auto;
                    padding: 30px 20px 24px;
                    display: flex;
                    flex-direction: column;
                    gap: 16px;
                    color: var(--text-color);
                    box-sizing: border-box;
                    overflow: visible;
                }

                .ifsc-wrapper * {
                    box-sizing: border-box;
                }

                /* =========================================
                   HEADER
                ========================================= */

                .ifsc-header {
                    min-height: 76px;
                    padding: 15px 22px;
                    border-radius: 12px;
                    background: var(--card-bg);
                    border: 1px solid var(--border-color);
                    display: flex;
                    align-items: center;
                    justify-content: space-between;
                    gap: 15px;
                }

                .ifsc-brand {
                    display: flex;
                    align-items: center;
                    gap: 14px;
                    min-width: 0;
                }

                .ifsc-brand-icon {
                    width: 46px;
                    height: 46px;
                    flex-shrink: 0;
                    border-radius: 11px;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    font-size: 23px;
                    background: var(--subtle-accent);
                }

                .ifsc-header h2 {
                    font-size: 19px;
                    font-weight: 700;
                    margin: 0 0 5px;
                    letter-spacing: -0.3px;
                }

                .ifsc-header p {
                    margin: 0;
                    font-size: 12px;
                    color: var(--text-muted);
                }

                .ifsc-header-badge {
                    display: inline-flex;
                    align-items: center;
                    gap: 8px;
                    padding: 8px 13px;
                    border-radius: 30px;
                    font-size: 11px;
                    font-weight: 600;
                    background: var(--subtle-accent);
                    white-space: nowrap;
                    flex-shrink: 0;
                }

                .ifsc-online-dot {
                    width: 8px;
                    height: 8px;
                    background: #16a34a;
                    border-radius: 50%;
                }

                /* =========================================
                   SECTIONS
                ========================================= */

                .ifsc-section {
                    background: var(--card-bg);
                    border: 1px solid var(--border-color);
                    border-radius: 12px;
                    padding: 19px 21px;
                    min-width: 0;
                }

                .ifsc-section-heading {
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                    gap: 12px;
                    margin-bottom: 16px;
                }

                .ifsc-section-title {
                    font-size: 14px;
                    font-weight: 700;
                    margin: 0;
                }

                .ifsc-section-subtitle {
                    font-size: 11px;
                    color: var(--text-muted);
                    margin-top: 5px;
                }

                .ifsc-step-number {
                    display: inline-flex;
                    align-items: center;
                    justify-content: center;
                    width: 25px;
                    height: 25px;
                    border-radius: 7px;
                    background: var(--subtle-accent);
                    font-size: 11px;
                    font-weight: 700;
                    margin-right: 8px;
                }

                /* =========================================
                   OPERATION CARDS
                ========================================= */

                .ifsc-query-grid {
                    display: grid;
                    grid-template-columns: repeat(3, minmax(0, 1fr));
                    gap: 15px;
                }

                .ifsc-query-card {
                    position: relative;
                    display: flex;
                    align-items: center;
                    gap: 14px;
                    min-width: 0;
                    min-height: 88px;
                    padding: 17px 18px;
                    border: 1px solid var(--border-color);
                    border-radius: 10px;
                    cursor: pointer;
                    background: var(--card-bg);
                    transition: all 0.2s ease;
                    text-align: left;
                    width: 100%;
                    color: var(--text-color);
                }

                .ifsc-query-card:hover {
                    border-color: var(--primary);
                    transform: translateY(-2px);
                    box-shadow: 0 4px 13px rgba(0,0,0,0.06);
                }

                .ifsc-query-card.active {
                    border: 1.5px solid var(--primary);
                    background: var(--subtle-accent);
                }

                .ifsc-query-icon {
                    width: 43px;
                    height: 43px;
                    flex-shrink: 0;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    border-radius: 10px;
                    font-size: 21px;
                    background: var(--subtle-accent);
                }

                .ifsc-query-card h4 {
                    font-size: 13px;
                    font-weight: 700;
                    margin: 0 0 5px;
                }

                .ifsc-query-card p {
                    font-size: 11px;
                    color: var(--text-muted);
                    line-height: 1.5;
                    margin: 0;
                }

                .ifsc-selected-check {
                    position: absolute;
                    right: 11px;
                    top: 10px;
                    width: 19px;
                    height: 19px;
                    border-radius: 50%;
                    background: var(--primary);
                    color: white;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    font-size: 11px;
                }

                /* =========================================
                   INPUT FORM
                ========================================= */

                .ifsc-form-grid {
                    display: grid;
                    grid-template-columns: repeat(3, minmax(0, 1fr));
                    gap: 18px;
                }

                .ifsc-form-grid.two-fields {
                    grid-template-columns: repeat(2, minmax(0, 1fr));
                }

                .ifsc-field {
                    min-width: 0;
                }

                .ifsc-field label {
                    display: block;
                    font-size: 12px;
                    font-weight: 600;
                    margin-bottom: 8px;
                }

                .ifsc-required {
                    color: var(--red);
                    margin-left: 3px;
                }

                .ifsc-input {
                    width: 100%;
                    height: 40px;
                    padding: 8px 12px;
                    border: 1px solid var(--border-color);
                    border-radius: 7px;
                    background: var(--control-bg);
                    color: var(--text-color);
                    outline: none;
                    font-size: 12px;
                    transition: border 0.2s;
                }

                .ifsc-input:focus {
                    border-color: var(--primary);
                    box-shadow: 0 0 0 3px rgba(59,130,246,0.08);
                }

                .ifsc-input::placeholder {
                    color: var(--text-light);
                }

                .ifsc-help {
                    font-size: 10px;
                    color: var(--text-muted);
                    margin-top: 6px;
                }

                /* =========================================
                   FORM ACTIONS
                ========================================= */

                .ifsc-actions {
                    display: flex;
                    align-items: center;
                    justify-content: space-between;
                    flex-wrap: wrap;
                    gap: 12px;
                    margin-top: 17px;
                    padding-top: 14px;
                    border-top: 1px solid var(--border-color);
                }

                .ifsc-primary-btn {
                    min-height: 39px;
                    padding: 0 20px;
                    border: none;
                    border-radius: 7px;
                    background: var(--primary);
                    color: white;
                    font-size: 12px;
                    font-weight: 600;
                    cursor: pointer;
                    display: inline-flex;
                    align-items: center;
                    justify-content: center;
                    gap: 8px;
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
                    min-height: 38px;
                    padding: 0 15px;
                    border: 1px solid var(--border-color);
                    border-radius: 7px;
                    background: var(--card-bg);
                    color: var(--text-color);
                    font-size: 11px;
                    font-weight: 600;
                    cursor: pointer;
                }

                .ifsc-secondary-btn:hover {
                    background: var(--subtle-accent);
                }

                /* =========================================
                   LOADING SPINNER
                ========================================= */

                .ifsc-spinner {
                    width: 14px;
                    height: 14px;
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

                /* =========================================
                   ALERTS
                ========================================= */

                .ifsc-alert {
                    padding: 11px 15px;
                    border-radius: 8px;
                    display: flex;
                    align-items: flex-start;
                    gap: 10px;
                    font-size: 11px;
                    line-height: 1.5;
                }

                .ifsc-alert-error {
                    background: var(--alert-bg);
                    border: 1px solid var(--red);
                }

                .ifsc-alert-success {
                    background: var(--subtle-accent);
                    border: 1px solid var(--border-color);
                }

                /* =========================================
                   RESULTS SECTION
                ========================================= */

                .ifsc-results-section {
                    display: flex;
                    flex-direction: column;
                    min-width: 0;
                }

                .ifsc-results-header {
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                    flex-wrap: wrap;
                    gap: 12px;
                    margin-bottom: 15px;
                }

                .ifsc-results-title {
                    font-size: 14px;
                    font-weight: 700;
                    margin: 0;
                }

                .ifsc-record-count {
                    display: inline-flex;
                    align-items: center;
                    gap: 6px;
                    padding: 7px 11px;
                    border-radius: 20px;
                    background: var(--subtle-accent);
                    font-size: 11px;
                    font-weight: 700;
                }

                /* =========================================
                   RESULTS TABLE
                ========================================= */

                .ifsc-table-wrapper {
                    width: 100%;
                    max-height: 55vh;
                    overflow: auto;
                    border: 1px solid var(--border-color);
                    border-radius: 8px;
                }

                .ifsc-table {
                    width: 100%;
                    border-collapse: separate;
                    border-spacing: 0;
                    font-size: 11px;
                    white-space: nowrap;
                    margin: 0;
                }

                .ifsc-table th {
                    position: sticky;
                    top: 0;
                    z-index: 2;
                    padding: 12px 14px;
                    background: var(--subtle-accent);
                    color: var(--text-color);
                    font-weight: 700;
                    font-size: 10px;
                    text-transform: uppercase;
                    letter-spacing: 0.3px;
                    border-bottom: 1px solid var(--border-color);
                    text-align: left;
                }

                .ifsc-table td {
                    padding: 11px 14px;
                    border-bottom: 1px solid var(--border-color);
                    color: var(--text-color);
                    max-width: 300px;
                    overflow: hidden;
                    text-overflow: ellipsis;
                }

                .ifsc-table tbody tr:last-child td {
                    border-bottom: none;
                }

                .ifsc-table tbody tr:hover {
                    background: var(--subtle-accent);
                }

                .ifsc-delete-btn {
                    padding: 7px 12px;
                    border-radius: 6px;
                    background: var(--red);
                    color: white;
                    border: none;
                    font-size: 10px;
                    font-weight: 600;
                    cursor: pointer;
                }

                .ifsc-delete-btn:disabled {
                    opacity: 0.5;
                    cursor: not-allowed;
                }

                /* =========================================
                   EMPTY STATE
                ========================================= */

                .ifsc-empty {
                    min-height: 180px;
                    display: flex;
                    flex-direction: column;
                    align-items: center;
                    justify-content: center;
                    text-align: center;
                    padding: 25px 15px;
                    border: 1px dashed var(--border-color);
                    border-radius: 9px;
                }

                .ifsc-empty-icon {
                    font-size: 34px;
                    margin-bottom: 10px;
                }

                .ifsc-empty h4 {
                    font-size: 13px;
                    font-weight: 700;
                    margin: 0 0 6px;
                }

                .ifsc-empty p {
                    color: var(--text-muted);
                    font-size: 11px;
                    margin: 0;
                }

                .ifsc-results-note {
                    font-size: 10px;
                    color: var(--text-muted);
                    margin-top: 10px;
                }

                /* =========================================
                   RESPONSIVE TABLET
                ========================================= */

                @media (max-width: 900px) {

                    .ifsc-wrapper {
                        padding: 12px 14px 20px;
                    }

                    .ifsc-query-grid {
                        grid-template-columns: repeat(2, minmax(0, 1fr));
                    }

                    .ifsc-table-wrapper {
                        max-height: 60vh;
                    }

                }

                /* =========================================
                   RESPONSIVE MOBILE
                ========================================= */

                @media (max-width: 600px) {

                    .ifsc-wrapper {
                        padding: 10px;
                        gap: 12px;
                    }

                    .ifsc-header {
                        padding: 13px;
                        align-items: flex-start;
                    }

                    .ifsc-header h2 {
                        font-size: 16px;
                    }

                    .ifsc-header p {
                        font-size: 10px;
                    }

                    .ifsc-header-badge {
                        display: none;
                    }

                    .ifsc-query-grid {
                        grid-template-columns: 1fr;
                    }

                    .ifsc-form-grid,
                    .ifsc-form-grid.two-fields {
                        grid-template-columns: 1fr;
                    }

                    .ifsc-section {
                        padding: 15px;
                    }

                    .ifsc-actions {
                        align-items: stretch;
                    }

                    .ifsc-actions > div:last-child {
                        width: 100%;
                    }

                    .ifsc-actions button {
                        flex: 1;
                    }

                    .ifsc-results-header {
                        align-items: flex-start;
                    }

                    .ifsc-table-wrapper {
                        max-height: 60vh;
                    }

                }

            </style>


            <!-- =========================================
                 MAIN APPLICATION
            ========================================== -->

            <div id="ifsc-management-app" v-scope>

                <div class="ifsc-wrapper">

                    <!-- HEADER -->

                    <div class="ifsc-header">

                        <div class="ifsc-brand">

                            <div class="ifsc-brand-icon">
                                🏦
                            </div>

                            <div>
                                <h2>IFSC Code Management</h2>

                                <p>
                                    Manage, retrieve and maintain bank IFSC records.
                                </p>
                            </div>

                        </div>

                        <div class="ifsc-header-badge">
                            <span class="ifsc-online-dot"></span>
                            Database Operations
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
                                    Choose the database table you want to access.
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

                                <div>
                                    <h4>BCT Details</h4>
                                    <p>Fetch bank and branch information.</p>
                                </div>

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

                                <div>
                                    <h4>NDT Details</h4>
                                    <p>Fetch bank directory information.</p>
                                </div>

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

                                <div>
                                    <h4>BRBIC Details</h4>
                                    <p>Fetch IFSC records and manage deletion.</p>
                                </div>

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


                        <div
                            class="ifsc-form-grid"
                            :class="{
                                'two-fields': query_type === 'bct'
                            }">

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
                                    IFSC Code is mandatory.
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


                        <!-- ACTION BUTTONS -->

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
                                        Fetching...
                                    </span>

                                    <span v-else>
                                        ↗ Fetch Records
                                    </span>

                                </button>

                            </div>

                        </div>

                    </div>


                    <!-- STEP 3: RESULTS -->

                    <div
                        v-if="show_results"
                        class="ifsc-section ifsc-results-section">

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

                        <div
                            v-if="results.length === 0"
                            class="ifsc-empty">

                            <div class="ifsc-empty-icon">📭</div>

                            <h4>No Records Found</h4>

                            <p>
                                No matching records were returned from the database.
                            </p>

                        </div>


                        <!-- RESULT TABLE -->

                        <div
                            v-if="results.length > 0"
                            class="ifsc-table-wrapper">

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


                                        <!-- DELETE BUTTON -->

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


                        <div
                            v-if="results.length > 0"
                            class="ifsc-results-note">

                            Showing [[ results.length ]] records.

                            <span v-if="query_type === 'brbic'">
                                Delete is available only for fetched BRBIC records.
                            </span>

                        </div>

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

                if (this.query_type === query) {
                    return;
                }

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


                // IFSC: MANDATORY ONLY

                if (
                    this.query_type === 'ndt' ||
                    this.query_type === 'brbic'
                ) {

                    if (
                        !this.ifsc_code ||
                        !this.ifsc_code.trim()
                    ) {

                        this.error_message =
                            'IFSC Code is mandatory.';

                        return false;

                    }

                }


                // BANK CODE AND BRANCH CODE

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

                if (
                    value === null ||
                    value === undefined ||
                    value === ''
                ) {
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
                                font-size:32px;
                                text-align:center;
                                margin-bottom:12px;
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
                                padding:12px;
                                border-radius:8px;
                                background:var(--subtle-accent);
                                text-align:center;
                                margin-top:12px;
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
                                font-size:11px;
                                margin-top:12px;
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
