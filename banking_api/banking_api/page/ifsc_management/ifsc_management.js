
frappe.pages['ifsc-management'].on_page_load = function (wrapper) {

	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: 'IFSC Code Management',
		single_column: true
	});

	// Client-side access check.
	const roles = frappe.user_roles || [];
	const user = frappe.session.user;

	if (
		user !== "Administrator" &&
		!roles.includes("IFSC Code Management") &&
		!roles.includes("System Manager")
	) {
		page.main.html(`
            <div class="text-center" style="padding:60px;">
                <h3>Access Denied</h3>
                <p>You are not authorized to access this page.</p>
            </div>
        `);
		return;
	}

	frappe.require('/assets/sahayog/js/petite-vue.iife.js', () => {

		page.main.html(`
            <div id="ifsc-management-app" v-scope>

                <div style="max-width:1100px; margin:30px auto;">

                    <div class="card"
                        style="padding:25px; border-radius:10px;">

                        <h3 style="margin-top:0;">
                            IFSC Code Management
                        </h3>

                        <p class="text-muted">
                            Fetch and manage IFSC records from Oracle.
                        </p>

                        <hr>

                        <!-- Query Selection -->

                        <div class="form-group">
                            <label><b>Select Operation</b></label>

                            <select
                                class="form-control"
                                v-model="query_type"
                                @change="resetForm()">

                                <option value="">
                                    Select Operation
                                </option>

                                <option value="bct">
                                    Fetch BCT Details
                                </option>

                                <option value="ndt">
                                    Fetch NDT Details
                                </option>

                                <option value="brbic">
                                    Fetch BRBIC Details
                                </option>

                            </select>
                        </div>

                        <!-- IFSC Code -->

                        <div v-if="query_type === 'ndt' || query_type === 'brbic'"
                            class="form-group">

                            <label><b>IFSC Code</b></label>

                            <input
                                type="text"
                                class="form-control"
                                placeholder="Enter IFSC Code"
                                maxlength="11"
                                v-model="ifsc_code"
                                @input="ifsc_code = ifsc_code.toUpperCase()">

                            <small class="text-muted">
                                Format: 4 letters + 0 + 6 alphanumeric characters
                            </small>

                        </div>

                        <!-- Bank Code -->

                        <div v-if="query_type === 'bct' || query_type === 'ndt'"
                            class="form-group">

                            <label><b>Bank Code</b></label>

                            <input
                                type="text"
                                class="form-control"
                                placeholder="Enter Bank Code"
                                v-model="bank_code"
                                @input="bank_code = bank_code.replace(/[^0-9]/g, '')">

                        </div>

                        <!-- Branch Code -->

                        <div v-if="query_type === 'bct' || query_type === 'ndt'"
                            class="form-group">

                            <label><b>Branch Code</b></label>

                            <input
                                type="text"
                                class="form-control"
                                placeholder="Enter Branch Code"
                                v-model="branch_code"
                                @input="branch_code = branch_code.replace(/[^0-9]/g, '')">

                        </div>

                        <!-- Fetch Button -->

                        <div v-if="query_type"
                            style="margin-top:20px;">

                            <button
                                class="btn btn-primary"
                                @click="fetchData()"
                                :disabled="loading">

                                <span v-if="loading">
                                    Fetching...
                                </span>

                                <span v-else>
                                    Fetch
                                </span>

                            </button>

                        </div>

                    </div>

                    <!-- Error Message -->

                    <div v-if="error_message"
                        class="alert alert-danger"
                        style="margin-top:20px;">

                        [[ error_message ]]

                    </div>

                    <!-- Success Message -->

                    <div v-if="success_message"
                        class="alert alert-success"
                        style="margin-top:20px;">

                        [[ success_message ]]

                    </div>

                    <!-- Results -->

                    <div v-if="show_results"
                        class="card"
                        style="margin-top:25px; padding:20px;">

                        <div style="display:flex;
                            justify-content:space-between;
                            align-items:center;
                            margin-bottom:15px;">

                            <h4 style="margin:0;">
                                Fetch Results
                            </h4>

                            <span class="text-muted">
                                Total Records: [[ results.length ]]
                            </span>

                        </div>

                        <!-- No Records -->

                        <div v-if="results.length === 0"
                            class="alert alert-warning">

                            No response / No records found.

                        </div>

                        <!-- Result Table -->

                        <div v-if="results.length > 0"
                            style="overflow-x:auto;">

                            <table class="table table-bordered table-hover">

                                <thead>
                                    <tr>
                                        <th v-for="column in columns">
                                            [[ column ]]
                                        </th>

                                        <th v-if="query_type === 'brbic'">
                                            Action
                                        </th>
                                    </tr>
                                </thead>

                                <tbody>

                                    <tr v-for="(row, index) in results">

                                        <td v-for="column in columns">
                                            [[ row[column] === null
                                                ? '-'
                                                : row[column] ]]
                                        </td>

                                        <!-- Delete only for BRBIC -->

                                        <td v-if="query_type === 'brbic'">

                                            <button
                                                class="btn btn-danger btn-sm"
                                                @click="deleteRecord(row)"
                                                :disabled="deleting">

                                                Delete

                                            </button>

                                        </td>

                                    </tr>

                                </tbody>

                            </table>

                        </div>

                    </div>

                </div>

            </div>
        `);

		PetiteVue.createApp({

			$delimiters: ['[[', ']]'],

			query_type: '',
			ifsc_code: '',
			bank_code: '',
			branch_code: '',

			columns: [],
			results: [],

			loading: false,
			deleting: false,

			show_results: false,

			error_message: '',
			success_message: '',

			resetForm() {

				this.ifsc_code = '';
				this.bank_code = '';
				this.branch_code = '';

				this.columns = [];
				this.results = [];

				this.show_results = false;

				this.error_message = '';
				this.success_message = '';

			},

			validateForm() {

				this.error_message = '';

				if (!this.query_type) {
					this.error_message = 'Please select an operation.';
					return false;
				}

				if (
					this.query_type === 'ndt' ||
					this.query_type === 'brbic'
				) {

					const ifscPattern = /^[A-Z]{4}0[A-Z0-9]{6}$/;

					if (!ifscPattern.test(this.ifsc_code.trim())) {

						this.error_message =
							'Invalid IFSC Code. Expected 4 letters, 0, and 6 alphanumeric characters.';

						return false;
					}

				}

				if (
					this.query_type === 'bct' ||
					this.query_type === 'ndt'
				) {

					if (!this.bank_code || !/^\d+$/.test(this.bank_code)) {

						this.error_message =
							'Bank Code is mandatory and must contain only numbers.';

						return false;
					}

					if (!this.branch_code || !/^\d+$/.test(this.branch_code)) {

						this.error_message =
							'Branch Code is mandatory and must contain only numbers.';

						return false;
					}

				}

				return true;

			},

			fetchData() {

				if (!this.validateForm()) {
					return;
				}

				this.loading = true;

				this.error_message = '';
				this.success_message = '';

				this.results = [];
				this.columns = [];
				this.show_results = false;

				frappe.call({

					method: 'banking_api.banking_api.page.ifsc_management.ifsc_management.fetch_ifsc_data',

					args: {
						query_type: this.query_type,
						ifsc_code: this.ifsc_code,
						bank_code: this.bank_code,
						branch_code: this.branch_code
					}

				}).then(r => {

					const response = r.message || {};

					this.results = response.data || [];
					this.columns = response.columns || [];

					this.show_results = true;

					if (this.results.length === 0) {

						this.success_message = '';

					}

				}).catch(error => {

					this.error_message =
						error?.message || 'Unable to fetch records.';

				}).finally(() => {

					this.loading = false;

				});

			},

			deleteRecord(row) {

				const ifsc = row.bank_identifier;

				if (!ifsc) {

					frappe.msgprint(
						'Bank Identifier not found in the selected record.'
					);

					return;
				}

				frappe.confirm(

					`Are you sure you want to delete IFSC Code <b>${frappe.utils.escape_html(ifsc)}</b>?`,

					() => {

						this.deleting = true;

						this.error_message = '';
						this.success_message = '';

						frappe.call({

							method: 'banking_api.banking_api.page.ifsc_management.ifsc_management.delete_ifsc_record',

							args: {
								ifsc_code: ifsc
							}

						}).then(r => {

							const response = r.message || {};

							if (response.success) {

								this.success_message = response.message;

								// Remove the deleted record from frontend.
								this.results = this.results.filter(
									item =>
										item.bank_identifier !== ifsc
								);

								if (!response.audit_logged) {

									frappe.msgprint({
										title: 'Audit Warning',
										indicator: 'orange',
										message: response.message
									});

								}

							}

						}).catch(error => {

							this.error_message =
								error?.message || 'Unable to delete IFSC record.';

						}).finally(() => {

							this.deleting = false;

						});

					}

				);

			}

		}).mount(page.main[0]);

	});

};
