(() => {
    console.log("Starting Value Dated TTUM Maker...");

    const ALLOWED_EXTENSIONS = ["xlsx", "xls", "xlsb", "csv", "ods"];

    const FIELD_LAYOUT = {
        foracid: 16,
        tran_crncy_code: 3,
        sol_id: 8,
        part_tran_type: 1,
        tran_amt: 17,
        tran_particular: 30,
        empty_middle_fields: 103,
        value_date: 10,
        gl_date: 10
    };

    const REQUIRED_HEADERS = {
        "account number": "foracid",
        "tran currency code": "tran_crncy_code",
        "sol id": "sol_id",
        "part tran type": "part_tran_type",
        "transaction amount": "tran_amt",
        "transaction particular": "tran_particular",
        "value date": "value_date"
    };

    const fileInput = document.getElementById("excelFile");
    const processBtn = document.getElementById("processBtn");
    const statusBox = document.getElementById("statusBox");
    const fileUploadInfo = document.getElementById("fileUploadInfo");

    if (fileInput && fileUploadInfo) {
        fileInput.addEventListener("change", () => {
            const file = fileInput.files && fileInput.files[0];
            if (file) {
                fileUploadInfo.textContent = file.name;
            } else {
                fileUploadInfo.textContent = "No file chosen";
            }
        });
    }

    function setStatus(message, isError = false) {
        if (!statusBox) return;

        statusBox.textContent = message;
        statusBox.style.color = isError ? "#b42318" : "#222";
        statusBox.style.background = isError ? "#fef3f2" : "#f1f5f9";
        statusBox.style.borderColor = isError ? "#fecdca" : "#e5e7eb";
    }

    function getFileExtension(filename) {
        const parts = String(filename || "").split(".");
        return parts.length > 1 ? parts.pop().toLowerCase() : "";
    }

    function validateFile(file) {
        if (!file) {
            throw new Error("Please select an Excel file.");
        }

        const extension = getFileExtension(file.name);

        if (!ALLOWED_EXTENSIONS.includes(extension)) {
            throw new Error(
                "Only Excel files are allowed: .xlsx, .xls, .xlsb, .csv, .ods"
            );
        }
    }

    function parseWorkbook(file) {
        return new Promise((resolve, reject) => {
            const reader = new FileReader();

            reader.onload = function (event) {
                try {
                    const workbook = XLSX.read(event.target.result, {
                        type: "array",
                        cellDates: true
                    });

                    resolve(workbook);
                } catch (error) {
                    reject(error);
                }
            };

            reader.onerror = function () {
                reject(new Error("Unable to read the selected file."));
            };

            reader.readAsArrayBuffer(file);
        });
    }

    function normalizeHeader(value) {
        return String(value || "")
            .trim()
            .replace(/\s+/g, " ")
            .toLowerCase();
    }

    function normalizeForacid(value) {
        let account = String(value ?? "").trim();

        if (!account) {
            return "";
        }

        if (/^\d+\.0+$/.test(account)) {
            account = account.replace(/\.0+$/, "");
        }

        return account;
    }

    // function normalizeExcelDate(value) {
    //     if (value instanceof Date && !Number.isNaN(value.getTime())) {
    //         const day = String(value.getDate()).padStart(2, "0");
    //         const month = String(value.getMonth() + 1).padStart(2, "0");
    //         const year = String(value.getFullYear());
    //
    //         return `${day}${month}${year}`;
    //     }
    //
    //     return String(value || "").trim();
    // }

    function normalizeExcelDate(value) {
        // Case 1: Excel date object (Date instance)
        if (value instanceof Date && !Number.isNaN(value.getTime())) {
            const day = String(value.getDate()).padStart(2, "0");
            const month = String(value.getMonth() + 1).padStart(2, "0");
            const year = String(value.getFullYear());

            return `${day}-${month}-${year}`; // DD-MM-YYYY
        }

        // Case 2: String value from Excel
        const raw = String(value ?? "").trim();

        if (!raw) {
            return "";
        }

        // Accept both '-' and '/' as separators
        const parts = raw.split(/[-/]/);

        if (parts.length !== 3) {
            // If not in expected format, return as-is (validation will catch it later)
            return raw;
        }

        let [dayStr, monthStr, yearStr] = parts;

        // Remove any leading/trailing spaces just in case
        dayStr = String(dayStr).trim();
        monthStr = String(monthStr).trim();
        yearStr = String(yearStr).trim();

        // Pad day and month to 2 digits if they are numeric
        if (/^\d+$/.test(dayStr)) {
            dayStr = dayStr.padStart(2, "0");
        }

        if (/^\d+$/.test(monthStr)) {
            monthStr = monthStr.padStart(2, "0");
        }

        // Final format: DD-MM-YYYY
        return `${dayStr}-${monthStr}-${yearStr}`;
    }

    function padRight(value, length) {
        const finalValue = String(value ?? "");

        if (finalValue.length > length) {
            return finalValue.substring(0, length);
        }

        return finalValue.padEnd(length, " ");
    }

    function formatAmount(value) {
        const cleaned = String(value ?? "")
            .replace(/,/g, "")
            .trim();

        const amount = Number(cleaned);

        if (!Number.isFinite(amount) || amount <= 0) {
            throw new Error(`Invalid Transaction Amount: ${value}`);
        }

        const formatted = amount.toFixed(2);

        if (formatted.length > FIELD_LAYOUT.tran_amt) {
            throw new Error(
                `Transaction Amount exceeds ${FIELD_LAYOUT.tran_amt} characters: ${formatted}`
            );
        }

        return formatted.padStart(FIELD_LAYOUT.tran_amt, " ");
    }

    function getHeaderMap(sheet) {
        const matrix = XLSX.utils.sheet_to_json(sheet, {
            header: 1,
            defval: "",
            raw: true
        });

        if (!matrix.length || !matrix[0].length) {
            throw new Error("The uploaded Excel file is empty.");
        }

        const headerRow = matrix[0];
        const headerMap = {};

        headerRow.forEach((header, index) => {
            const normalized = normalizeHeader(header);

            if (normalized) {
                headerMap[normalized] = index;
            }
        });

        const missingHeaders = Object.keys(REQUIRED_HEADERS).filter(
            (header) => headerMap[header] === undefined
        );

        if (missingHeaders.length) {
            throw new Error(
                `Missing required Excel header(s): ${missingHeaders.join(", ")}`
            );
        }

        return {
            matrix,
            headerMap
        };
    }

    function getCellValue(row, headerMap, headerName) {
        const columnIndex = headerMap[headerName];

        if (columnIndex === undefined) {
            return "";
        }

        return row[columnIndex];
    }

    function extractRows(workbook) {
        const firstSheetName = workbook.SheetNames[0];

        if (!firstSheetName) {
            throw new Error("No sheet found in the uploaded workbook.");
        }

        const sheet = workbook.Sheets[firstSheetName];
        const { matrix, headerMap } = getHeaderMap(sheet);
        const rows = [];

        for (let index = 1; index < matrix.length; index++) {
            const excelRow = matrix[index];

            const isEmptyRow = excelRow.every((cell) => {
                return String(cell ?? "").trim() === "";
            });

            if (isEmptyRow) {
                continue;
            }

            const rowNumber = index + 1;

            const foracid = normalizeForacid(
                getCellValue(excelRow, headerMap, "account number")
            );

            const tranCrncyCode = String(
                getCellValue(excelRow, headerMap, "tran currency code") ?? ""
            ).trim();

            const solId = String(
                getCellValue(excelRow, headerMap, "sol id") ?? ""
            ).trim();

            const partTranType = String(
                getCellValue(excelRow, headerMap, "part tran type") ?? ""
            ).trim();

            const tranAmt = getCellValue(
                excelRow,
                headerMap,
                "transaction amount"
            );

            const tranParticular = String(
                getCellValue(excelRow, headerMap, "transaction particular") ?? ""
            ).trim();

            const valueDate = normalizeExcelDate(
                getCellValue(excelRow, headerMap, "value date")
            );

            if (!foracid) {
                throw new Error(`Missing Account Number in row ${rowNumber}.`);
            }

            if (!/^\d+$/.test(foracid)) {
                throw new Error(
                    `Invalid Account Number in row ${rowNumber}. Only digits are allowed.`
                );
            }

            if (!tranCrncyCode) {
                throw new Error(
                    `Missing Tran Currency Code in row ${rowNumber}.`
                );
            }

            if (tranCrncyCode.length > FIELD_LAYOUT.tran_crncy_code) {
                throw new Error(
                    `Tran Currency Code in row ${rowNumber} exceeds ${FIELD_LAYOUT.tran_crncy_code} characters.`
                );
            }

            if (!solId) {
                throw new Error(`Missing Sol ID in row ${rowNumber}.`);
            }

            if (solId.length > FIELD_LAYOUT.sol_id) {
                throw new Error(
                    `Sol ID in row ${rowNumber} exceeds ${FIELD_LAYOUT.sol_id} characters.`
                );
            }

            if (!partTranType) {
                throw new Error(
                    `Missing Part Tran Type in row ${rowNumber}.`
                );
            }

            if (partTranType.length !== 1) {
                throw new Error(
                    `Part Tran Type in row ${rowNumber} must contain exactly 1 character.`
                );
            }

            if (tranAmt === "" || tranAmt === null || tranAmt === undefined) {
                throw new Error(
                    `Missing Transaction Amount in row ${rowNumber}.`
                );
            }

            if (!tranParticular) {
                throw new Error(
                    `Missing Transaction Particular in row ${rowNumber}.`
                );
            }

            if (!valueDate) {
                throw new Error(`Missing Value Date in row ${rowNumber}.`);
            }

            if (valueDate.length > FIELD_LAYOUT.value_date) {
                throw new Error(
                    `Value Date in row ${rowNumber} exceeds ${FIELD_LAYOUT.value_date} characters.`
                );
            }

            rows.push({
                foracid,
                tran_crncy_code: tranCrncyCode,
                sol_id: solId,
                part_tran_type: partTranType,
                tran_amt: tranAmt,
                tran_particular: tranParticular,
                value_date: valueDate
            });
        }

        if (!rows.length) {
            throw new Error("No data rows found in the uploaded Excel file.");
        }

        return rows;
    }

    function buildTTUMLine(row) {
        const foracid = padRight(
            row.foracid,
            FIELD_LAYOUT.foracid
        );

        const tranCrncyCode = padRight(
            row.tran_crncy_code,
            FIELD_LAYOUT.tran_crncy_code
        );

        const solId = padRight(
            row.sol_id,
            FIELD_LAYOUT.sol_id
        );

        const partTranType = padRight(
            row.part_tran_type,
            FIELD_LAYOUT.part_tran_type
        );

        const tranAmt = formatAmount(row.tran_amt);

        const tranParticular = padRight(
            row.tran_particular,
            FIELD_LAYOUT.tran_particular
        );

        const emptyMiddleFields = " ".repeat(
            FIELD_LAYOUT.empty_middle_fields
        );

        const valueDate = padRight(
            row.value_date,
            FIELD_LAYOUT.value_date
        );

        const glDate = " ".repeat(FIELD_LAYOUT.gl_date);

        const line =
            foracid +
            tranCrncyCode +
            solId +
            partTranType +
            tranAmt +
            tranParticular +
            emptyMiddleFields +
            valueDate +
            glDate;

        const expectedLength = 198;

        if (line.length !== expectedLength) {
            throw new Error(
                `TTUM line length validation failed. Expected ${expectedLength}, received ${line.length}.`
            );
        }

        return line;
    }

    function generateTTUMFiles(rows) {
        const lines = rows.map(buildTTUMLine);

        return [
            {
                filename: `VALUE_DATED_TTUM.txt`,
                content: lines.join("\n"),
                record_count: rows.length
            }
        ];
    }

    function downloadBlob(filename, blob) {
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement("a");

        anchor.href = url;
        anchor.download = filename;

        document.body.appendChild(anchor);
        anchor.click();
        document.body.removeChild(anchor);

        setTimeout(() => URL.revokeObjectURL(url), 1000);
    }

    async function downloadZipFile(files) {
        if (typeof JSZip === "undefined") {
            throw new Error(
                "JSZip library was not loaded. Please ensure the JSZip CDN is available."
            );
        }

        const zip = new JSZip();
        const folder = zip.folder("value_dated_ttum_files");

        files.forEach((file) => {
            folder.file(file.filename, file.content);
        });

        const timestamp = new Date()
            .toISOString()
            .slice(0, 19)
            .replace(/[:T]/g, "-");

        const zipFilename = `VALUE_DATED_TTUM_${timestamp}.zip`;

        setStatus(`Creating ZIP file with ${files.length} TTUM file(s)...`);

        const zipBlob = await zip.generateAsync({
            type: "blob",
            compression: "DEFLATE",
            compressionOptions: {
                level: 6
            }
        });

        downloadBlob(zipFilename, zipBlob);

        return zipFilename;
    }

    if (!processBtn) {
        console.error("Process button not found.");
        return;
    }

    processBtn.addEventListener("click", async () => {
        try {
            setStatus("Processing...");

            const file = fileInput ? fileInput.files[0] : null;

            validateFile(file);

            const workbook = await parseWorkbook(file);
            const rows = extractRows(workbook);

            setStatus(
                `Excel parsed successfully. Total rows: ${rows.length}. Generating TTUM files...`
            );

            const txtFiles = generateTTUMFiles(rows);
            const zipFilename = await downloadZipFile(txtFiles);

            const summary = txtFiles
                .map((file, index) => {
                    return `File ${index + 1}: ${file.record_count} record(s)`;
                })
                .join("\n");

            setStatus(
                `Success.\nRows processed: ${rows.length}\nFiles generated: ${txtFiles.length}\nDownloaded: ${zipFilename}\n\n${summary}`
            );
        } catch (error) {
            console.error(error);
            setStatus(error.message || "Something went wrong.", true);
        }
    });
})();

// -----------------------------------------------------------------------------
// Vendor Invoice TTUM - independent implementation. Existing Value Dated TTUM
// methods above are intentionally kept separate and unchanged.
// -----------------------------------------------------------------------------

(() => {
    const ALLOWED_EXTENSIONS = ["xlsx", "xls", "xlsb", "csv", "ods"];

    const FIELD_LENGTHS = {
        foracid: 16,
        tran_crncy_code: 3,
        sol_id: 8,
        part_tran_type: 1,
        tran_amt: 17,
        tran_particular: 30,
        rpt_code: 5,
        ref_num: 20,
        instrmnt_type: 5,
        instrmnt_date: 10,
        instrmnt_alpha: 6,
        instrmnt_num: 16,
        navigation_flg: 1,
        ref_amt: 17,
        ref_crncy_code: 3,
        rate_code: 5,
        rate: 15,
        value_date: 10,
        gl_date: 10,
        category_code: 5,
        to_from_bank_code: 6,
        to_from_br_code: 6,
        advc_to_from_extn_cntr_code: 2,
        bar_advc_gen_ind: 1,
        bar_or_advc_num: 12,
        bar_or_advc_date: 10,
        bill_num: 20,
        hdr_text_code: 5,
        hdr_free_text: 30,
        particulars_1: 40,
        particulars_2: 40,
        particulars_3: 40,
        particulars_4: 40,
        particulars_5: 40,
        amt_line_1: 17,
        amt_line_2: 17,
        amt_line_3: 17,
        amt_line_4: 17,
        amt_line_5: 17,
        remarks: 30,
        payee_acct: 16,
        rcvd_bar_or_advc_num: 12,
        rcvd_bar_or_advc_date: 10,
        original_tran_date: 10,
        original_tran_id: 9,
        original_part_tran_srl_num: 4,
        freeText: 256,
        entity_id: 16,
        entity_type: 5,
        flow_id: 5,
        tran_particular_code: 5,
        tran_particulars2: 50,
        particular_code: 5,
        tran_particular2: 50,
        user_part_tran_code: 10
    };

    const TOTAL_LENGTH = 1019;

    const HEADER_MAP = {
        "account no": "foracid",
        "currency code": "tran_crncy_code",
        "service outlet": "sol_id",
        "part tran type": "part_tran_type",
        "tran amount": "tran_amt",
        "tran particulars": "tran_particular",
        "remarks 1": "remarks",
        "remarks 2": "tran_particulars2",
        "ref no": "ref_num",
        "entity id": "entity_id",
        "entity type": "entity_type"
    };

    const REQUIRED_HEADERS = [
        "account no",
        "currency code",
        "service outlet",
        "part tran type",
        "tran amount"
    ];

    const fileInput = document.getElementById("vendorInvoiceExcelFile");
    const processBtn = document.getElementById("vendorInvoiceProcessBtn");
    const statusBox = document.getElementById("vendorInvoiceStatusBox");
    const fileUploadInfo = document.getElementById(
        "vendorInvoiceFileUploadInfo"
    );

    if (!fileInput || !processBtn || !statusBox) return;

    fileInput.addEventListener("change", () => {
        const file = fileInput.files && fileInput.files[0];
        fileUploadInfo.textContent = file ? file.name : "No file chosen";
    });

    function setVendorStatus(message, isError = false) {
        statusBox.textContent = message;
        statusBox.style.color = isError ? "#b42318" : "#222";
        statusBox.style.background = isError ? "#fef3f2" : "#f1f5f9";
        statusBox.style.borderColor = isError ? "#fecdca" : "#e2e8f0";
    }

    function normalizeHeader(value) {
        return String(value ?? "")
            .trim()
            .replace(/\s+/g, " ")
            .replace(/\s*\*$/, "")
            .toLowerCase();
    }

    function normalizeAccount(value) {
        let account = String(value ?? "").trim();

        if (/^\d+\.0+$/.test(account)) {
            account = account.replace(/\.0+$/, "");
        }

        return account;
    }

    function padRight(value, length) {
        const text = String(value ?? "");

        if (text.length > length) {
            throw new Error(
                `Value exceeds ${length} characters: ${text}`
            );
        }

        return text.padEnd(length, " ");
    }

    function formatAmount(value) {
        const cleaned = String(value ?? "")
            .replace(/,/g, "")
            .trim();

        const amount = Number(cleaned);

        if (!Number.isFinite(amount) || amount <= 0) {
            throw new Error(`Invalid Tran Amount: ${value}`);
        }

        const formatted = amount.toFixed(2);

        if (formatted.length > FIELD_LENGTHS.tran_amt) {
            throw new Error(
                `Tran Amount exceeds ${FIELD_LENGTHS.tran_amt} characters: ${formatted}`
            );
        }

        return formatted.padStart(FIELD_LENGTHS.tran_amt, " ");
    }

    function parseWorkbook(file) {
        return new Promise((resolve, reject) => {
            const reader = new FileReader();

            reader.onload = event => {
                try {
                    resolve(
                        XLSX.read(event.target.result, {
                            type: "array",
                            cellDates: true
                        })
                    );
                } catch (error) {
                    reject(error);
                }
            };

            reader.onerror = () => {
                reject(
                    new Error("Unable to read the selected file.")
                );
            };

            reader.readAsArrayBuffer(file);
        });
    }

    function extractVendorRows(workbook) {
        const sheetName = workbook.SheetNames[0];

        if (!sheetName) {
            throw new Error(
                "No sheet found in the uploaded workbook."
            );
        }

        const matrix = XLSX.utils.sheet_to_json(
            workbook.Sheets[sheetName],
            {
                header: 1,
                defval: "",
                raw: true
            }
        );

        if (!matrix.length || !matrix[0].length) {
            throw new Error(
                "The uploaded Excel file is empty."
            );
        }

        const headerMap = {};

        matrix[0].forEach((header, index) => {
            const normalized = normalizeHeader(header);

            if (normalized) {
                headerMap[normalized] = index;
            }
        });

        const missing = REQUIRED_HEADERS.filter(
            header => headerMap[header] === undefined
        );

        if (missing.length) {
            throw new Error(
                `Missing required Excel header(s): ${missing.join(", ")}`
            );
        }

        const rows = [];

        for (let i = 1; i < matrix.length; i++) {
            const excelRow = matrix[i];

            if (
                excelRow.every(
                    cell => String(cell ?? "").trim() === ""
                )
            ) {
                continue;
            }

            const row = {};

            Object.entries(HEADER_MAP).forEach(
                ([header, field]) => {
                    row[field] =
                        headerMap[header] === undefined
                            ? ""
                            : excelRow[headerMap[header]];
                }
            );

            row.foracid = normalizeAccount(row.foracid);

            row.tran_crncy_code = String(
                row.tran_crncy_code ?? ""
            ).trim();

            row.sol_id = String(
                row.sol_id ?? ""
            ).trim();

            row.part_tran_type = String(
                row.part_tran_type ?? ""
            ).trim();

            row.tran_particular = String(
                row.tran_particular ?? ""
            ).trim();

            row.remarks = String(
                row.remarks ?? ""
            ).trim();

            row.tran_particulars2 = String(
                row.tran_particulars2 ?? ""
            ).trim();

            row.ref_num = String(
                row.ref_num ?? ""
            ).trim();

            row.entity_id = String(
                row.entity_id ?? ""
            ).trim();

            row.entity_type = String(
                row.entity_type ?? ""
            ).trim().toUpperCase();

            const rowNumber = i + 1;

            // Account No: mandatory, numeric only, exactly 15 digits.
            if (!row.foracid) {
                throw new Error(
                    `Account No is required in Excel row ${rowNumber}.`
                );
            }

            if (!/^\d{15}$/.test(row.foracid)) {
                throw new Error(
                    `Invalid Account No in Excel row ${rowNumber}: ${row.foracid}. Account No must contain exactly 15 digits.`
                );
            }

            // Currency code must be exactly uppercase INR.
            if (row.tran_crncy_code !== "INR") {
                throw new Error(
                    `Invalid Currency code in Excel row ${rowNumber}: ${row.tran_crncy_code}. Only exactly INR is allowed.`
                );
            }

            // Service Outlet must contain exactly 4 numeric digits.
            if (!/^\d{4}$/.test(row.sol_id)) {
                throw new Error(
                    `Invalid Service Outlet in Excel row ${rowNumber}: ${row.sol_id}. It must contain exactly 4 numeric digits.`
                );
            }

            // Part Tran Type must be uppercase D or C only.
            if (!["D", "C"].includes(row.part_tran_type)) {
                throw new Error(
                    `Invalid Part Tran Type in Excel row ${rowNumber}: ${row.part_tran_type}. Only D or C is allowed.`
                );
            }

            if (
                row.tran_amt === "" ||
                row.tran_amt === null ||
                row.tran_amt === undefined
            ) {
                throw new Error(
                    `Missing Tran Amount in row ${rowNumber}.`
                );
            }

            const amountValue = Number(
                String(row.tran_amt).replace(/,/g, "").trim()
            );

            if (!Number.isFinite(amountValue) || amountValue <= 0) {
                throw new Error(
                    `Invalid Tran Amount in Excel row ${rowNumber}: ${row.tran_amt}. Amount must be a valid positive number.`
                );
            }

            if (row.entity_id.length > FIELD_LENGTHS.entity_id) {
                throw new Error(
                    `Entity Id in row ${rowNumber} exceeds 16 characters.`
                );
            }

            if (
                row.entity_type.length >
                FIELD_LENGTHS.entity_type
            ) {
                throw new Error(
                    `Entity type in row ${rowNumber} exceeds 5 characters.`
                );
            }

            if (row.ref_num.length > FIELD_LENGTHS.ref_num) {
                throw new Error(
                    `Ref No in row ${rowNumber} exceeds 20 characters.`
                );
            }

            if (row.remarks.length > FIELD_LENGTHS.remarks) {
                throw new Error(
                    `Remarks 1 in row ${rowNumber} exceeds 30 characters.`
                );
            }

            if (
                row.tran_particulars2.length >
                FIELD_LENGTHS.tran_particulars2
            ) {
                throw new Error(
                    `Remarks 2 in row ${rowNumber} exceeds 50 characters.`
                );
            }

            if (
                row.tran_particular.length >
                FIELD_LENGTHS.tran_particular
            ) {
                throw new Error(
                    `Tran Particulars in row ${rowNumber} exceeds 30 characters.`
                );
            }

            rows.push(row);
        }

        if (!rows.length) {
            throw new Error(
                "No data rows found in the uploaded Excel file."
            );
        }

        return rows;
    }

    // Validate that total Debit (D) and Credit (C) amounts are equal.
    // Convert amounts to paise to avoid floating-point comparison issues.
    function validateDebitCreditTotal(rows) {
        let totalDebitPaise = 0;
        let totalCreditPaise = 0;

        rows.forEach((row, index) => {
            const amount = Number(
                String(row.tran_amt).replace(/,/g, "").trim()
            );

            if (!Number.isFinite(amount) || amount <= 0) {
                throw new Error(
                    `Invalid Tran Amount in Excel row ${index + 2}: ${row.tran_amt}.`
                );
            }

            const amountPaise = Math.round(amount * 100);

            if (row.part_tran_type === "D") {
                totalDebitPaise += amountPaise;
            } else if (row.part_tran_type === "C") {
                totalCreditPaise += amountPaise;
            }
        });

        if (totalDebitPaise === 0) {
            throw new Error(
                "No Debit (D) transactions found in the Excel file."
            );
        }

        if (totalCreditPaise === 0) {
            throw new Error(
                "No Credit (C) transactions found in the Excel file."
            );
        }

        if (totalDebitPaise !== totalCreditPaise) {
            const debit = (totalDebitPaise / 100).toFixed(2);
            const credit = (totalCreditPaise / 100).toFixed(2);
            const difference = (
                Math.abs(totalDebitPaise - totalCreditPaise) / 100
            ).toFixed(2);

            throw new Error(
                `Debit and Credit totals do not match.\n\n` +
                `Total Debit (D): ${debit}\n` +
                `Total Credit (C): ${credit}\n` +
                `Difference: ${difference}\n\n` +
                `Please correct the Excel data before generating TTUM.`
            );
        }

        return {
            totalDebit: (totalDebitPaise / 100).toFixed(2),
            totalCredit: (totalCreditPaise / 100).toFixed(2)
        };
    }

    // Position-based placement uses the supplied 1-based Finacle start positions.
    // All unspecified fields remain spaces; the final record is exactly 1019 chars.
    function buildVendorTTUMLine(row) {
        const chars = new Array(TOTAL_LENGTH).fill(" ");

        function put(startAt, length, value, rightAlign = false) {
            let text = String(value ?? "");

            if (text.length > length) {
                throw new Error(
                    `Field at position ${startAt} exceeds ${length} characters: ${text}`
                );
            }

            text = rightAlign
                ? text.padStart(length, " ")
                : text.padEnd(length, " ");

            for (let i = 0; i < length; i++) {
                chars[startAt - 1 + i] = text[i];
            }
        }

        put(1, 16, row.foracid);
        put(17, 3, row.tran_crncy_code);
        put(20, 8, row.sol_id);
        put(28, 1, row.part_tran_type);
        put(29, 17, formatAmount(row.tran_amt), true);
        put(46, 30, row.tran_particular);
        put(81, 20, row.ref_num);
        put(581, 30, row.remarks);
        put(928, 16, row.entity_id);
        put(944, 5, row.entity_type);
        put(959, 50, row.tran_particulars2);

        const line = chars.join("");

        if (line.length !== TOTAL_LENGTH) {
            throw new Error(
                `Vendor Invoice TTUM line length validation failed. Expected ${TOTAL_LENGTH}, received ${line.length}.`
            );
        }

        return line;
    }

    async function downloadVendorZip(rows) {
        if (typeof JSZip === "undefined") {
            throw new Error(
                "JSZip library was not loaded. Please ensure the JSZip CDN is available."
            );
        }

        const content = rows
            .map(buildVendorTTUMLine)
            .join("\n");

        const zip = new JSZip();

        zip.folder("vendor_invoice_ttum_files").file(
            "VENDOR_INVOICE_TTUM.txt",
            content
        );

        const timestamp = new Date()
            .toISOString()
            .slice(0, 19)
            .replace(/[:T]/g, "-");

        const filename =
            `VENDOR_INVOICE_TTUM_${timestamp}.zip`;

        setVendorStatus(
            `Creating ZIP file with ${rows.length} TTUM record(s)...`
        );

        const blob = await zip.generateAsync({
            type: "blob",
            compression: "DEFLATE",
            compressionOptions: {
                level: 6
            }
        });

        const url = URL.createObjectURL(blob);
        const anchor = document.createElement("a");

        anchor.href = url;
        anchor.download = filename;

        document.body.appendChild(anchor);
        anchor.click();
        document.body.removeChild(anchor);

        setTimeout(
            () => URL.revokeObjectURL(url),
            1000
        );

        return filename;
    }

    processBtn.addEventListener("click", async () => {
        try {
            setVendorStatus(
                "Processing Vendor Invoice TTUM..."
            );

            const file =
                fileInput.files && fileInput.files[0];

            if (!file) {
                throw new Error(
                    "Please select an Excel file."
                );
            }

            const extension = String(file.name)
                .split(".")
                .pop()
                .toLowerCase();

            if (!ALLOWED_EXTENSIONS.includes(extension)) {
                throw new Error(
                    "Only Excel files are allowed: .xlsx, .xls, .xlsb, .csv, .ods"
                );
            }

            const workbook = await parseWorkbook(file);
            const rows = extractVendorRows(workbook);

            // Validate total Debit and Credit before generating any TTUM file.
            const totals = validateDebitCreditTotal(rows);

            setVendorStatus(
                `All validations passed.\n` +
                `Total Records: ${rows.length}\n` +
                `Total Debit: ${totals.totalDebit}\n` +
                `Total Credit: ${totals.totalCredit}\n\n` +
                `Generating Vendor Invoice TTUM...`
            );

            const filename = await downloadVendorZip(rows);

            setVendorStatus(
                `Success.\n` +
                `Rows processed: ${rows.length}\n` +
                `Total Debit: ${totals.totalDebit}\n` +
                `Total Credit: ${totals.totalCredit}\n` +
                `Debit/Credit: Matched\n` +
                `TTUM record length: ${TOTAL_LENGTH} characters\n` +
                `Downloaded: ${filename}`
            );

        } catch (error) {
            console.error(
                "Vendor Invoice TTUM error:",
                error
            );

            setVendorStatus(
                error.message || "Something went wrong.",
                true
            );
        }
    });
})();