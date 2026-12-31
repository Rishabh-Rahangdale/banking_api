import uuid
# # Copyright (c) 2026, Talib Sheikh and contributors
# # For license information, please see license.txt

# import frappe
# from frappe import _
# from frappe.model.document import Document
# from frappe.utils import flt


# class CommissionPayment(Document):
#     def validate(self):
#         self.validate_payment_reference()
#         self.calculate_final_netpay()

#     def validate_payment_reference(self):
#         if self.payment_type not in ("Normal", "Deferred"):
#             frappe.throw(
#                 _("Payment Type must be Normal or Deferred")
#             )

#         if not self.agent_code:
#             frappe.throw(
#                 _("Agent Code is required")
#             )

#         if not self.agent_operative_account:
#             frappe.throw(
#                 _("Agent Operative Account is required")
#             )

#         if not self.payment_year or self.payment_year <= 0:
#             frappe.throw(
#                 _("Payment Year must be greater than zero")
#             )

#         if not self.due_date:
#             frappe.throw(
#                 _("Due Date is required")
#             )

#         # Deferred payment must point to one exact Commission record
#         # and one exact source child schedule row.
#         if self.payment_type == "Deferred":
#             if not self.commission:
#                 frappe.throw(
#                     _("Commission is required for Deferred payment")
#                 )

#             if not self.source_deferred_detail:
#                 frappe.throw(
#                     _("Source Deferred Detail is required for Deferred payment")
#                 )

#             existing_payment = frappe.db.exists(
#                 "Commission Payment",
#                 {
#                     "commission": self.commission,
#                     "payment_type": "Deferred",
#                     "payment_year": self.payment_year,
#                     "docstatus": ("<", 2),
#                 },
#             )

#             if existing_payment and existing_payment != self.name:
#                 frappe.throw(
#                     _(
#                         "Deferred Commission Payment already exists for "
#                         "Commission {0}, Payment Year {1}"
#                     ).format(
#                         self.commission,
#                         self.payment_year,
#                     )
#                 )

#         # Normal payment is consolidated agent-wise.
#         # It may intentionally have no single Commission Link.
#         elif self.payment_type == "Normal":
#             existing_payment = frappe.db.exists(
#                 "Commission Payment",
#                 {
#                     "agent_code": self.agent_code,
#                     "payment_type": "Normal",
#                     "due_date": self.due_date,
#                     "docstatus": ("<", 2),
#                 },
#             )

#             if existing_payment and existing_payment != self.name:
#                 frappe.throw(
#                     _(
#                         "Normal Commission Payment already exists for "
#                         "Agent {0} and Due Date {1}"
#                     ).format(
#                         self.agent_code,
#                         self.due_date,
#                     )
#                 )

#     def calculate_final_netpay(self):
#         gross_commission = flt(self.gross_commission)
#         tds_amount = flt(self.tds_amount)
#         security_deposit_amount = flt(self.security_deposit_amount)
#         deduction_amount = flt(self.deduction_amount)

#         calculated_netpay = (
#             gross_commission
#             - tds_amount
#             - security_deposit_amount
#         )

#         # Preserve the source value when it has been supplied.
#         # Otherwise calculate it from Gross - TDS - Security Deposit.
#         if self.netpay_amount in (None, ""):
#             self.netpay_amount = calculated_netpay

#         self.final_netpay = (
#             flt(self.netpay_amount)
#             - deduction_amount
#         )

#         if flt(self.final_netpay) < 0:
#             frappe.throw(
#                 _("Final Net Pay cannot be negative")
#             )

############################################################################################################################


# Copyright (c) 2026, Talib Sheikh and contributors
# For license information, please see license.txt
#
import random
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from xml.sax.saxutils import escape as xml_escape

import frappe
import requests
import xmltodict
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, now, now_datetime
from requests.exceptions import ConnectionError, ReadTimeout, Timeout


class CommissionPayment(Document):
    def validate(self):
        self.validate_required_payment_fields()
        self.calculate_final_netpay()

    def before_submit(self):
        if self.payment_status != "Paid":
            frappe.throw(
                _(
                    "Commission Payment {0} cannot be submitted unless Payment Status is 'Paid'."
                ).format(self.name)
            )

        missing_fields = [
            label
            for field, label in (
                ("transaction_id", "Transaction ID"),
                ("payment_initiated_on", "Payment Initiated On"),
                ("paid_on", "Paid On"),
            )
            if not self.get(field)
        ]
        if missing_fields:
            frappe.throw(
                _("Commission Payment {0} cannot be submitted without: {1}.").format(
                    self.name, ", ".join(missing_fields)
                )
            )

    def validate_required_payment_fields(self):
        if self.payment_type not in ("Normal", "Deferred"):
            frappe.throw(
                _("Payment Type must be Normal or Deferred")
            )

        if not self.agent_code:
            frappe.throw(
                _("Agent Code is required")
            )

        if not self.agent_operative_account:
            frappe.throw(
                _("Agent Operative Account is required")
            )
        if not self.agent_saving_account:
            frappe.throw(
                _("Agent Saving Account is required")
            )

        if not self.payment_year or cint(self.payment_year) <= 0:
            frappe.throw(
                _("Payment Year must be greater than zero")
            )

        if not self.due_date:
            frappe.throw(
                _("Due Date is required")
            )

        if self.payment_type == "Deferred":
            self.validate_deferred_payment()

        elif self.payment_type == "Normal":
            self.validate_normal_payment()

    def validate_deferred_payment(self):
        if not self.commission:
            frappe.throw(
                _("Commission is required for Deferred payment")
            )

        if not self.source_deferred_detail:
            frappe.throw(
                _("Source Deferred Detail is required for Deferred payment")
            )

        existing_payment = frappe.db.exists(
            "Commission Payment",
            {
                "commission": self.commission,
                "payment_type": "Deferred",
                "payment_year": self.payment_year,
                "docstatus": ("<", 2),
            },
        )

        if existing_payment and existing_payment != self.name:
            frappe.throw(
                _(
                    "Deferred Commission Payment already exists for "
                    "Commission {0}, Payment Year {1}"
                ).format(
                    self.commission,
                    self.payment_year,
                )
            )

    def validate_normal_payment(self):
        existing_payment = frappe.db.exists(
            "Commission Payment",
            {
                "agent_code": self.agent_code,
                "payment_type": "Normal",
                "due_date": self.due_date,
                "docstatus": ("<", 2),
            },
        )

        if existing_payment and existing_payment != self.name:
            frappe.throw(
                _(
                    "Normal Commission Payment already exists for "
                    "Agent {0}, Due Date {1}"
                ).format(
                    self.agent_code,
                    self.due_date,
                )
            )

    def calculate_final_netpay(self):
        gross_commission = flt(self.gross_commission)
        tds_amount = flt(self.tds_amount)
        security_deposit_amount = flt(
            self.security_deposit_amount
        )
        deduction_amount = flt(self.deduction_amount)

        calculated_netpay = (
            gross_commission
            - tds_amount
            - security_deposit_amount
        )

        if self.netpay_amount in (None, ""):
            self.netpay_amount = calculated_netpay

        self.final_netpay = (
            flt(self.netpay_amount)
            - deduction_amount
        )

        if flt(self.final_netpay) < 0:
            frappe.throw(
                _("Final Net Pay cannot be negative")
            )


def _get_commission_settings():
    """
    Required fields in Commission Settings:
    - enable_commission_payment
    - finacle_api_url
    - debit_account_number
    """
    settings = frappe.get_single("Commission Settings")

    if not getattr(settings, "enable_commission_payment", 0):
        return settings, {
            "allowed": False,
            "message": _(
                "Commission payment is disabled in Commission Settings."
            ),
        }

    if not getattr(settings, "finacle_api_url", None):
        frappe.throw(
            _(
                "Finacle API URL is mandatory in Commission Settings."
            )
        )

    if not getattr(settings, "debit_account_number", None):
        frappe.throw(
            _(
                "Debit Account Number is mandatory in Commission Settings."
            )
        )

    return settings, {
        "allowed": True,
        "message": "",
    }


def _money(amount):
    """
    Convert a Frappe numeric value into a decimal value with two places.
    """
    return Decimal(str(flt(amount))).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


def _update_payment_failure(
    payment_doc,
    failure_reason,
    payment_status="Failed",
    increase_retry=True,
    failure_request=None,
):
    """
    Store full failure details in failure_reason.

    IMPORTANT:
    failure_reason must be a Long Text field if it stores complete XML.
    """
    payment_doc = frappe.get_doc(
        "Commission Payment",
        payment_doc.name,
    )

    payment_doc.payment_status = payment_status
    payment_doc.failure_reason = str(failure_reason or "")
    if failure_request is not None:
        payment_doc.failure_request = str(failure_request or "")

    if increase_retry:
        payment_doc.retry_count = cint(
            payment_doc.retry_count
        ) + 1

    payment_doc.save(ignore_permissions=True)
    frappe.db.commit()


# def _build_finacle_xml(
#     debit_account,
#     credit_account,
#     amount,
#     settings,
#     payment_doc,
# ):
#     """
#     Build Finacle XferTrnAdd XML.

#     Debit account:
#         Commission Settings.debit_account_number

#     Credit account:
#         Commission Payment.agent_operative_account

#     Amount:
#         Commission Payment.final_netpay
#     """
#     current_date = datetime.now().strftime(
#         "%Y-%m-%dT%H:%M:%S.%f"
#     )[:-3]

#     request_uuid = random.randint(
#         1000000000,
#         9999999999,
#     )

#     transaction_type = (
#         getattr(settings, "transaction_type", None)
#         or "T"
#     )

#     transaction_sub_type = (
#         getattr(settings, "transaction_sub_type", None)
#         or "CI"
#     )

#     bank_id = (
#         getattr(settings, "bank_id", None)
#         or "01"
#     )

#     channel_id = (
#         getattr(settings, "channel_id", None)
#         or "COR"
#     )

#     debit_particulars = (
#         getattr(settings, "debit_particulars", None)
#         or "Commission Payment Debited"
#     )

#     credit_particulars = (
#         getattr(settings, "credit_particulars", None)
#         or "Agent Commission Credited"
#     )

#     payment_reference = (
#         f"Commission Payment {payment_doc.name} "
#         f"Agent {payment_doc.agent_code}"
#     )

#     debit_account = xml_escape(
#         str(debit_account or "").strip()
#     )

#     credit_account = xml_escape(
#         str(credit_account or "").strip()
#     )

#     transaction_type = xml_escape(
#         str(transaction_type or "").strip()
#     )

#     transaction_sub_type = xml_escape(
#         str(transaction_sub_type or "").strip()
#     )

#     bank_id = xml_escape(
#         str(bank_id or "").strip()
#     )

#     channel_id = xml_escape(
#         str(channel_id or "").strip()
#     )

#     debit_particulars = xml_escape(
#         str(debit_particulars or "").strip()
#     )

#     credit_particulars = xml_escape(
#         str(credit_particulars or "").strip()
#     )

#     payment_reference = xml_escape(
#         str(payment_reference or "").strip()
#     )

#     amount = _money(amount)

#     return f"""<?xml version="1.0" encoding="UTF-8"?>
# <FIXML xsi:schemaLocation="http://www.finacle.com/fixml XferTrnAdd.xsd"
#        xmlns="http://www.finacle.com/fixml"
#        xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
#     <Header>
#         <RequestHeader>
#             <MessageKey>
#                 <RequestUUID>{request_uuid}</RequestUUID>
#                 <ServiceRequestId>XferTrnAdd</ServiceRequestId>
#                 <ServiceRequestVersion>10.2</ServiceRequestVersion>
#                 <ChannelId>{channel_id}</ChannelId>
#                 <LanguageId></LanguageId>
#             </MessageKey>
#             <RequestMessageInfo>
#                 <BankId>{bank_id}</BankId>
#                 <TimeZone></TimeZone>
#                 <EntityId></EntityId>
#                 <EntityType></EntityType>
#                 <ArmCorrelationId>{payment_doc.name}</ArmCorrelationId>
#                 <MessageDateTime>{current_date}</MessageDateTime>
#             </RequestMessageInfo>
#             <Security>
#                 <Token>
#                     <PasswordToken>
#                         <UserId></UserId>
#                         <Password></Password>
#                     </PasswordToken>
#                 </Token>
#             </Security>
#         </RequestHeader>
#     </Header>
#     <Body>
#         <XferTrnAddRequest>
#             <XferTrnAddRq>
#                 <XferTrnHdr>
#                     <TrnType>{transaction_type}</TrnType>
#                     <TrnSubType>{transaction_sub_type}</TrnSubType>
#                 </XferTrnHdr>
#                 <XferTrnDetail>
#                     <PartTrnRec>
#                         <AcctId>
#                             <AcctId>{debit_account}</AcctId>
#                         </AcctId>
#                         <CreditDebitFlg>D</CreditDebitFlg>
#                         <TrnAmt>
#                             <amountValue>{amount:.2f}</amountValue>
#                             <currencyCode>INR</currencyCode>
#                         </TrnAmt>
#                         <TrnParticulars>{debit_particulars}</TrnParticulars>
#                         <PartTrnRmks>{payment_reference}</PartTrnRmks>
#                         <ValueDt>{current_date}</ValueDt>
#                     </PartTrnRec>
#                     <PartTrnRec>
#                         <AcctId>
#                             <AcctId>{credit_account}</AcctId>
#                         </AcctId>
#                         <CreditDebitFlg>C</CreditDebitFlg>
#                         <TrnAmt>
#                             <amountValue>{amount:.2f}</amountValue>
#                             <currencyCode>INR</currencyCode>
#                         </TrnAmt>
#                         <TrnParticulars>{credit_particulars}</TrnParticulars>
#                         <PartTrnRmks>{payment_reference}</PartTrnRmks>
#                         <ValueDt>{current_date}</ValueDt>
#                     </PartTrnRec>
#                 </XferTrnDetail>
#             </XferTrnAddRq>
#         </XferTrnAddRequest>
#     </Body>
# </FIXML>"""


def _build_finacle_xml(
    debit_account,
    credit_account,
    amount,
    settings,
    payment_doc,
):
    # current_date = datetime.now().strftime(
    #     "%Y-%m-%dT%H:%M:%S.%f"
    # )[:-3]
    current_date = "2026-05-19T10:00:00.000"

    request_uuid = str(uuid.uuid4())

    debit_particulars = (
        getattr(settings, "debit_particulars", None)
        or "Commission Fund Debited"
    )

    credit_particulars = (
        getattr(settings, "credit_particulars", None)
        or "COMMISSION PAYMENT"
    )

    amount = _money(amount)

    debit_account = xml_escape(
        str(debit_account).strip()
    )

    credit_account = xml_escape(
        str(credit_account).strip()
    )

    debit_particulars = xml_escape(
        str(debit_particulars).strip()
    )

    credit_particulars = xml_escape(
        str(credit_particulars).strip()
    )

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<FIXML xsi:schemaLocation="http://www.finacle.com/fixml XferTrnAdd.xsd" xmlns="http://www.finacle.com/fixml" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
    <Header>
        <RequestHeader>
            <MessageKey>
                <RequestUUID>{request_uuid}</RequestUUID>
                <ServiceRequestId>XferTrnAdd</ServiceRequestId>
                <ServiceRequestVersion>10.2</ServiceRequestVersion>
                <ChannelId>COR</ChannelId>
            </MessageKey>
            <RequestMessageInfo>
                <BankId>01</BankId>
                <MessageDateTime>{current_date}</MessageDateTime>
            </RequestMessageInfo>
            <Security>
                <Token>
                    <PasswordToken>
                        <UserId></UserId>
                        <Password></Password>
                    </PasswordToken>
                </Token>
            </Security>
        </RequestHeader>
    </Header>
    <Body>
        <XferTrnAddRequest>
            <XferTrnAddRq>
                <XferTrnHdr>
                    <TrnType>T</TrnType>
                    <TrnSubType>CI</TrnSubType>
                </XferTrnHdr>
                <XferTrnDetail>
                    <PartTrnRec>
                        <AcctId>
                            <AcctId>{debit_account}</AcctId>
                        </AcctId>
                        <CreditDebitFlg>D</CreditDebitFlg>
                        <TrnAmt>
                            <amountValue>{amount:.2f}</amountValue>
                            <currencyCode>INR</currencyCode>
                        </TrnAmt>
                        <TrnParticulars>{debit_particulars}</TrnParticulars>
                        <ValueDt>{current_date}</ValueDt>
                    </PartTrnRec>

                    <PartTrnRec>
                        <AcctId>
                            <AcctId>{credit_account}</AcctId>
                        </AcctId>
                        <CreditDebitFlg>C</CreditDebitFlg>
                        <TrnAmt>
                            <amountValue>{amount:.2f}</amountValue>
                            <currencyCode>INR</currencyCode>
                        </TrnAmt>
                        <TrnParticulars>{credit_particulars}</TrnParticulars>
                        <ValueDt>{current_date}</ValueDt>
                    </PartTrnRec>
                </XferTrnDetail>
            </XferTrnAddRq>
        </XferTrnAddRequest>
    </Body>
</FIXML>"""


def _parse_finacle_response(response_text):
    """
    Extract important values from a Finacle XferTrnAdd XML response.

    The complete raw XML is still stored in failure_reason separately.
    """
    try:
        response_dict = xmltodict.parse(response_text)
    except Exception as e:
        return {
            "success": False,
            "transaction_id": "",
            "status": "ERROR",
            "error_code": "",
            "error_description": "",
            "ubus_transaction_id": "",
            "host_transaction_id": "",
            "request_uuid": "",
            "message": (
                "Unable to parse Finacle XML response: "
                f"{str(e)}"
            ),
        }

    fixml = response_dict.get("FIXML", {}) or {}

    header = fixml.get("Header", {}) or {}
    response_header = header.get("ResponseHeader", {}) or {}

    request_message_key = (
        response_header.get("RequestMessageKey", {}) or {}
    )

    host_transaction = (
        response_header.get("HostTransaction", {}) or {}
    )

    ubus_transaction = (
        response_header.get("UBUSTransaction", {}) or {}
    )

    body = fixml.get("Body", {}) or {}

    transfer_response = (
        body.get("XferTrnAddResponse", {}) or {}
    )

    transfer_result = (
        transfer_response.get("XferTrnAddRs", {}) or {}
    )

    transaction_identifier = (
        transfer_result.get("TrnIdentifier", {}) or {}
    )

    error = body.get("Error", {}) or {}

    fi_system_exception = (
        error.get("FISystemException", {}) or {}
    )

    error_detail = (
        fi_system_exception.get("ErrorDetail", {}) or {}
    )

    status = str(
        host_transaction.get("Status") or ""
    ).strip().upper()

    transaction_id = str(
        transaction_identifier.get("TrnId") or ""
    ).strip()

    error_code = str(
        error_detail.get("ErrorCode") or ""
    ).strip()

    error_description = str(
        error_detail.get("ErrorDesc") or ""
    ).strip()

    ubus_transaction_id = str(
        ubus_transaction.get("Id") or ""
    ).strip()

    host_transaction_id = str(
        host_transaction.get("Id") or ""
    ).strip()

    request_uuid = str(
        request_message_key.get("RequestUUID") or ""
    ).strip()

    if status == "SUCCESS" and transaction_id:
        return {
            "success": True,
            "transaction_id": transaction_id,
            "status": status,
            "error_code": "",
            "error_description": "",
            "ubus_transaction_id": ubus_transaction_id,
            "host_transaction_id": host_transaction_id,
            "request_uuid": request_uuid,
            "message": "Finacle transaction completed successfully.",
        }

    message_parts = []

    if error_code:
        message_parts.append(
            f"Finacle Error Code: {error_code}"
        )

    if error_description:
        message_parts.append(error_description)

    if status:
        message_parts.append(
            f"Host Transaction Status: {status}"
        )

    if host_transaction_id:
        message_parts.append(
            f"Host Transaction ID: {host_transaction_id}"
        )

    if ubus_transaction_id:
        message_parts.append(
            f"UBUS Transaction ID: {ubus_transaction_id}"
        )

    if request_uuid:
        message_parts.append(
            f"Request UUID: {request_uuid}"
        )

    return {
        "success": False,
        "transaction_id": transaction_id,
        "status": status or "FAILED",
        "error_code": error_code,
        "error_description": error_description,
        "ubus_transaction_id": ubus_transaction_id,
        "host_transaction_id": host_transaction_id,
        "request_uuid": request_uuid,
        "message": (
            " | ".join(message_parts)
            or "Finacle did not return a success status."
        ),
    }


def _build_failure_reason(
    http_status_code,
    parsed_response,
    raw_finacle_response,
):
    """
    Build the exact content written into failure_reason.

    First part:
        Short readable summary.

    Second part:
        Full raw Finacle XML response.
    """
    summary = (
        f"Finacle HTTP Status: {http_status_code}\n"
        f"Finacle Status: {parsed_response.get('status', '')}\n"
        f"Finacle Error Code: {parsed_response.get('error_code', '')}\n"
        f"Finacle Error Description: "
        f"{parsed_response.get('error_description', '')}\n"
        f"Host Transaction ID: "
        f"{parsed_response.get('host_transaction_id', '')}\n"
        f"UBUS Transaction ID: "
        f"{parsed_response.get('ubus_transaction_id', '')}\n"
        f"Request UUID: "
        f"{parsed_response.get('request_uuid', '')}\n\n"
        f"========== RAW FINACLE RESPONSE ==========\n"
        f"{raw_finacle_response or ''}"
    )

    return summary


@frappe.whitelist()
def pay_now_commission_payment(payment_name):
    """
    Process one Commission Payment through Finacle XferTrnAdd.

    Debit:
        Commission Settings.debit_account_number

    Credit:
        # Commission Payment.agent_operative_account
        Commission Payment.agent_saving_account

    Amount:
        Commission Payment.final_netpay
    """
    if not payment_name:
        frappe.throw(
            _("Commission Payment document name is required.")
        )

    payment_doc = frappe.get_doc(
        "Commission Payment",
        payment_name,
    )

    lock_name = (
        f"commission_payment_pay_now::{payment_doc.name}"
    )

    if payment_doc.docstatus == 2:
        frappe.throw(
            _("Cancelled Commission Payment cannot be processed.")
        )

    if payment_doc.payment_status == "Paid":
        return {
            "status": "warning",
            "message": _(
                "This Commission Payment is already paid."
            ),
            "transaction_id": payment_doc.transaction_id,
        }

    if payment_doc.payment_status == "Processing":
        return {
            "status": "warning",
            "message": _(
                "This Commission Payment is already Processing. "
                "Verify Finacle status before retrying."
            ),
        }

    if payment_doc.payment_status not in (
        "Pending",
        "Due",
        "Failed",
    ):
        return {
            "status": "warning",
            "message": _(
                "Payment cannot be processed with status: {0}"
            ).format(
                payment_doc.payment_status
            ),
        }

    if not payment_doc.agent_operative_account:
        frappe.throw(
            _("Agent Operative Account is required.")
        )
    if not payment_doc.agent_saving_account:
        frappe.throw(
            _("Agent Saving Account is required.")
        )

    payment_amount = _money(
        payment_doc.final_netpay
    )

    if payment_amount <= 0:
        frappe.throw(
            _("Final Net Pay must be greater than zero.")
        )

    settings, control = _get_commission_settings()

    if not control["allowed"]:
        return {
            "status": "skipped",
            "message": control["message"],
        }

    try:
        if frappe.cache().get_value(lock_name):
            frappe.throw(
                _(
                    "A payment is already in progress for this "
                    "Commission Payment."
                )
            )

        frappe.cache().set_value(
            lock_name,
            frappe.session.user,
            expires_in_sec=180,
        )

    except frappe.ValidationError:
        raise

    except Exception:
        pass

    try:
        debit_account = str(
            settings.debit_account_number
        ).strip()

        # credit_account = str(
        #     payment_doc.agent_operative_account
        # ).strip()
        credit_account = str(
            payment_doc.agent_saving_account
        ).strip()

        if not debit_account:
            frappe.throw(
                _(
                    "Debit Account Number is missing in "
                    "Commission Settings."
                )
            )

        if not credit_account:
            frappe.throw(
                _(
                    "Agent Operative Account is missing in "
                    "Commission Payment."
                )
            )

        payment_doc.payment_status = "Processing"
        payment_doc.payment_initiated_on = now_datetime()
        payment_doc.failure_reason = ""

        payment_doc.save(ignore_permissions=True)
        frappe.db.commit()

        xml_data = _build_finacle_xml(
            debit_account=debit_account,
            credit_account=credit_account,
            amount=payment_amount,
            settings=settings,
            payment_doc=payment_doc,
        )

        connect_timeout = cint(
            getattr(
                settings,
                "connection_timeout",
                None,
            )
            or 10
        )

        read_timeout = cint(
            getattr(
                settings,
                "read_timeout",
                None,
            )
            or 30
        )

        ssl_verify = cint(
            getattr(
                settings,
                "ssl_verify",
                0,
            )
        )

        try:
            frappe.log_error(
                title=f"Commission XML - {payment_doc.name}",
                message=xml_data,
            )
            response = requests.post(
                settings.finacle_api_url,
                data=xml_data.encode("utf-8"),
                headers={
                    "Content-Type": "application/xml",
                },
                verify=bool(ssl_verify),
                timeout=(
                    connect_timeout,
                    read_timeout,
                ),
            )

        except (Timeout, ReadTimeout):
            error_message = (
                "Finacle API timeout occurred. Transaction status is "
                "unknown. Verify in Finacle before retrying."
            )

            _update_payment_failure(
                payment_doc=payment_doc,
                failure_reason=error_message,
                payment_status="Processing",
                increase_retry=False,
            )

            return {
                "status": "warning",
                "message": error_message,
            }

        except ConnectionError:
            error_message = (
                "Unable to confirm Finacle API response. Transaction status "
                "is unknown. Verify in Finacle before retrying."
            )

            _update_payment_failure(
                payment_doc=payment_doc,
                failure_reason=error_message,
                payment_status="Processing",
                increase_retry=False,
            )

            return {
                "status": "warning",
                "message": error_message,
            }

        response_text = response.text or ""

        parsed_response = _parse_finacle_response(
            response_text
        )

        if response.status_code >= 400:
            failure_reason = _build_failure_reason(
                http_status_code=response.status_code,
                parsed_response=parsed_response,
                raw_finacle_response=response_text,
            )

            _update_payment_failure(
                payment_doc=payment_doc,
                failure_reason=failure_reason,
                payment_status="Failed",
                increase_retry=True,
                failure_request=xml_data,
            )

            return {
                "status": "error",
                "message": _(
                    "Finacle rejected the commission payment. "
                    "Full Finacle XML response is saved in Failure Reason."
                ),
                "transaction_id": parsed_response.get(
                    "transaction_id",
                    "",
                ),
                "http_status_code": response.status_code,
                "finacle_error_code": parsed_response.get(
                    "error_code",
                    "",
                ),
                "ubus_transaction_id": parsed_response.get(
                    "ubus_transaction_id",
                    "",
                ),
                "host_transaction_id": parsed_response.get(
                    "host_transaction_id",
                    "",
                ),
            }

        if parsed_response["success"]:
            payment_doc = frappe.get_doc(
                "Commission Payment",
                payment_doc.name,
            )

            payment_doc.payment_status = "Paid"
            payment_doc.transaction_id = parsed_response[
                "transaction_id"
            ]

            payment_doc.payment_initiated_on = (
                payment_doc.payment_initiated_on
                or now_datetime()
            )

            payment_doc.paid_on = now_datetime()
            payment_doc.failure_reason = ""

            payment_doc.save(ignore_permissions=True)

            frappe.db.sql(
                """
                UPDATE `tabCommission Item`
                SET status = 'Paid', paid_on = %(paid_on)s
                WHERE payment_reference = %(payment_name)s
                """,
                {
                    "paid_on": payment_doc.paid_on or now_datetime(),
                    "payment_name": payment_doc.name,
                },
            )

            frappe.db.set_single_value(
                "Commission Settings",
                "last_payment_run",
                now(),
            )

            frappe.db.commit()

            return {
                "status": "success",
                "message": _(
                    "Commission payment completed successfully. "
                    "Transaction ID: {0}"
                ).format(
                    parsed_response["transaction_id"]
                ),
                "transaction_id": parsed_response[
                    "transaction_id"
                ],
                "payment_name": payment_doc.name,
                "amount": float(payment_amount),
            }

        failure_reason = _build_failure_reason(
            http_status_code=response.status_code,
            parsed_response=parsed_response,
            raw_finacle_response=response_text,
        )

        _update_payment_failure(
            payment_doc=payment_doc,
            failure_reason=failure_reason,
            payment_status="Failed",
            increase_retry=True,
            failure_request=xml_data,
        )

        return {
            "status": "error",
            "message": _(
                "Commission payment failed. "
                "Full Finacle XML response is saved in Failure Reason."
            ),
            "transaction_id": parsed_response.get(
                "transaction_id",
                "",
            ),
            "http_status_code": response.status_code,
            "finacle_error_code": parsed_response.get(
                "error_code",
                "",
            ),
            "ubus_transaction_id": parsed_response.get(
                "ubus_transaction_id",
                "",
            ),
            "host_transaction_id": parsed_response.get(
                "host_transaction_id",
                "",
            ),
        }

    except Exception:
        error_message = frappe.get_traceback()

        frappe.log_error(
            error_message,
            (
                "Commission Payment API Error - "
                f"{payment_doc.name}"
            ),
        )

        try:
            _update_payment_failure(
                payment_doc=payment_doc,
                failure_reason=error_message,
                payment_status="Failed",
                increase_retry=True,
            )
        except Exception:
            frappe.db.rollback()

        return {
            "status": "error",
            "message": _(
                "Commission payment failed. Check Error Log and Failure Reason."
            ),
        }

    finally:
        try:
            frappe.cache().delete_value(lock_name)
        except Exception:
            pass


@frappe.whitelist()
def run_bulk_commission_payment(payment_names=None):
    """
    Process selected Commission Payment records one at a time.

    Each record calls pay_now_commission_payment(), which means every
    payment receives an independent Finacle request, response, status,
    transaction ID, failure reason, and retry count.
    """
    frappe.only_for(("System Manager",))

    payment_names = (
        frappe.parse_json(payment_names)
        if isinstance(payment_names, str)
        else (payment_names or [])
    )

    if not payment_names:
        frappe.throw(
            _("Select at least one Commission Payment record.")
        )

    payment_names = list(
        dict.fromkeys(payment_names)
    )

    processed_count = 0
    success_count = 0
    failed_count = 0
    skipped_count = 0
    results = []

    for payment_name in payment_names:
        processed_count += 1

        try:
            result = pay_now_commission_payment(
                payment_name
            )

            result_status = str(
                result.get("status") or "error"
            ).lower()

            if result_status == "success":
                success_count += 1

            elif result_status in (
                "warning",
                "skipped",
            ):
                skipped_count += 1

            else:
                failed_count += 1

            results.append({
                "payment_name": payment_name,
                "status": result_status,
                "message": result.get(
                    "message",
                    "",
                ),
                "transaction_id": result.get(
                    "transaction_id",
                    "",
                ),
                "finacle_error_code": result.get(
                    "finacle_error_code",
                    "",
                ),
                "ubus_transaction_id": result.get(
                    "ubus_transaction_id",
                    "",
                ),
                "host_transaction_id": result.get(
                    "host_transaction_id",
                    "",
                ),
            })

        except Exception:
            failed_count += 1

            traceback = frappe.get_traceback()

            frappe.log_error(
                traceback,
                (
                    "Bulk Commission Payment Failed - "
                    f"{payment_name}"
                ),
            )

            results.append({
                "payment_name": payment_name,
                "status": "error",
                "message": _(
                    "Unhandled error. Check Error Log."
                ),
                "transaction_id": "",
                "finacle_error_code": "",
                "ubus_transaction_id": "",
                "host_transaction_id": "",
            })

    frappe.db.set_single_value(
        "Commission Settings",
        "last_payment_run",
        now(),
    )

    frappe.db.commit()

    return {
        "status": (
            "success"
            if failed_count == 0
            else "warning"
        ),
        "message": _(
            "Bulk commission payment completed. Processed: {0}, "
            "Success: {1}, Failed: {2}, Skipped: {3}."
        ).format(
            processed_count,
            success_count,
            failed_count,
            skipped_count,
        ),
        "processed_count": processed_count,
        "success_count": success_count,
        "failed_count": failed_count,
        "skipped_count": skipped_count,
        "results": results,
    }


@frappe.whitelist()
def get_linked_commission_records(payment_name=None, agent_code=None, creation=None):
    """
    Fetch all Commission records linked to a Commission Payment record:
    1. Commission.agent_code matches Commission Payment.agent_code
    2. Commission.creation is in the same month and year as Commission Payment.creation
    """
    payment_doc = None
    if payment_name and frappe.db.exists("Commission Payment", payment_name):
        payment_doc = frappe.get_doc("Commission Payment", payment_name)
        agent_code = (agent_code or payment_doc.agent_code or "").strip()
        creation_val = payment_doc.creation
    elif agent_code:
        agent_code = str(agent_code).strip()
        creation_val = creation or now_datetime()
    else:
        return {
            "records": [],
            "count": 0,
            "agent_code": None,
            "period_display": "",
            "totals": {},
        }

    if not agent_code:
        return {
            "records": [],
            "count": 0,
            "agent_code": None,
            "period_display": "",
            "totals": {},
        }

    try:
        creation_dt = frappe.utils.get_datetime(creation_val) if creation_val else now_datetime()
    except Exception:
        creation_dt = now_datetime()

    target_year = creation_dt.year
    target_month = creation_dt.month
    month_name = creation_dt.strftime("%B")
    period_display = f"{month_name} {target_year}"

    records = frappe.db.sql(
        """
        SELECT
            name,
            creation,
            agent_code,
            agent_name,
            customer_account_number,
            customer_account_name,
            scheme_code,
            scheme_description,
            sol_id,
            sol_description,
            deposit_amount,
            collection,
            demand,
            eligible_amount,
            commission_amount,
            tds,
            security_deposit,
            netpay,
            deduction,
            final_net_pay
        FROM `tabCommission`
        WHERE agent_code = %(agent_code)s
          AND YEAR(creation) = %(year)s
          AND MONTH(creation) = %(month)s
          AND docstatus < 2
        ORDER BY creation DESC, name DESC
        """,
        {
            "agent_code": agent_code,
            "year": target_year,
            "month": target_month,
        },
        as_dict=True,
    )

    def _to_flt(val):
        try:
            return float(str(val).strip()) if val not in (None, "") else 0.0
        except (ValueError, TypeError):
            return 0.0

    total_gross = sum(_to_flt(r.get("commission_amount")) for r in records)
    total_tds = sum(_to_flt(r.get("tds")) for r in records)
    total_security = sum(_to_flt(r.get("security_deposit")) for r in records)
    total_netpay = sum(_to_flt(r.get("netpay")) for r in records)
    total_deposit = sum(_to_flt(r.get("deposit_amount")) for r in records)

    # Pick single final_net_pay value without summing
    single_final_netpay = None
    if payment_doc:
        single_final_netpay = _to_flt(payment_doc.final_netpay)
    if not single_final_netpay:
        for r in records:
            if r.get("final_net_pay") not in (None, ""):
                single_final_netpay = _to_flt(r.get("final_net_pay"))
                break
    if single_final_netpay is None:
        single_final_netpay = 0.0

    formatted_records = []
    for r in records:
        rec = dict(r)
        if rec.get("creation"):
            rec["creation_str"] = str(rec["creation"])
            rec["creation_formatted"] = frappe.utils.format_datetime(
                rec["creation"], "yyyy-MM-dd HH:mm"
            )
        else:
            rec["creation_str"] = ""
            rec["creation_formatted"] = "-"
        formatted_records.append(rec)

    return {
        "records": formatted_records,
        "count": len(formatted_records),
        "agent_code": agent_code,
        "month": target_month,
        "month_name": month_name,
        "year": target_year,
        "period_display": period_display,
        "totals": {
            "gross_commission": total_gross,
            "tds": total_tds,
            "security_deposit": total_security,
            "netpay": total_netpay,
            "final_netpay": single_final_netpay,
            "deposit_amount": total_deposit,
        },
    }


def mark_previous_month_pending_commissions_due():
    """Update previous month's Pending Commission Payment records to Due on month change."""
    from frappe.utils import add_months, get_first_day, get_last_day, nowdate

    prev_month_date = add_months(nowdate(), -1)
    prev_start = get_first_day(prev_month_date)
    prev_end = get_last_day(prev_month_date)

    pending_names = frappe.get_all(
        "Commission Payment",
        filters={
            "payment_status": "Pending",
            "commission_creation_date": ("between", [prev_start, prev_end]),
            "docstatus": ("<", 2),
        },
        pluck="name",
    )

    for name in pending_names:
        frappe.db.set_value("Commission Payment", name, "payment_status", "Due")

    if pending_names:
        frappe.db.sql(
            """
            UPDATE `tabCommission Item`
            SET status = 'Due'
            WHERE payment_reference IN %(payment_names)s
              AND docstatus < 2
            """,
            {"payment_names": tuple(pending_names)},
        )
        frappe.db.commit()


def db_connection():
    """Connect to external PostgreSQL using Finacle DB Credentials."""
    import psycopg2
    try:
        creds = frappe.get_single("Finacle DB Credentials")

        port = int(creds.db_port) if creds.db_port else 5432

        return psycopg2.connect(
            host=creds.db_host,
            port=port,
            user=creds.db_user,
            password=creds.get_password("db_password"),
            database=creds.db_name,
        )

    except Exception:
        frappe.log_error(
            frappe.get_traceback(),
            "PostgreSQL Connection Failed",
        )
        frappe.throw(_("Database Connection Error"))


def _is_finacle_account_valid(cursor, account_no, is_security=False):
    """Run the exact Finacle GAM query for account_no and validate all required statuses."""
    acct = str(account_no or "").strip()
    if not acct:
        return False

    query = """
SELECT
    g.cif_id,
    g.foracid                                                   AS account_no,
    g.acct_name,
    g.sol_id,
    g.schm_code,
    g.schm_type,
    g.acct_opn_date::date                                       AS acct_opn_date,
    g.clr_bal_amt,
    -- 1. Verified Status
    g.entity_cre_flg,
    CASE
        WHEN g.entity_cre_flg = 'Y' THEN 'Verified'
        ELSE 'Unverified'
    END                                                         AS verified_status,
    -- 2. Closed Status
    g.acct_cls_flg,
    g.acct_cls_date::date                                       AS acct_cls_date,
    CASE
        WHEN g.acct_cls_flg = 'Y' THEN 'Closed'
        ELSE 'Open'
    END                                                         AS close_status,
    -- 3. Freeze Status
    g.frez_code,
    g.frez_reason_code,
    g.last_frez_date::date                                      AS last_frez_date,
    CASE TRIM(COALESCE(g.frez_code, ''))
        WHEN 'D' THEN 'Debit Freeze'
        WHEN 'C' THEN 'Credit Freeze'
        WHEN 'T' THEN 'Total Freeze'
        ELSE 'No Freeze'
    END                                                         AS freeze_status,
    -- 4. Lien Status
    COALESCE(g.lien_amt, 0)                                     AS lien_amt,
    CASE
        WHEN COALESCE(g.lien_amt, 0) > 0 THEN 'Lien Marked'
        ELSE 'No Lien'
    END                                                         AS lien_status,
    -- 5. Active / Inactive / Dormant Status
    COALESCE(smt.acct_status, tam.acct_status, g.active_status) AS raw_acct_status,
    CASE
        WHEN g.acct_cls_flg = 'Y' THEN 'Closed (Not Active)'
        WHEN COALESCE(smt.acct_status, tam.acct_status, g.active_status) = 'A' THEN 'Active'
        WHEN COALESCE(smt.acct_status, tam.acct_status, g.active_status) = 'I' THEN 'Inactive'
        WHEN COALESCE(smt.acct_status, tam.acct_status, g.active_status) = 'D' THEN 'Dormant'
        ELSE 'Active'
    END                                                         AS active_status,
    -- 6. Overall Combined Summary Status
    CASE
        WHEN g.entity_cre_flg <> 'Y' THEN 'Unverified'
        WHEN g.acct_cls_flg = 'Y'    THEN 'Closed'
        WHEN TRIM(COALESCE(g.frez_code, '')) IN ('D', 'C', 'T')
             AND COALESCE(g.lien_amt, 0) > 0 THEN 'Freeze & Lien'
        WHEN TRIM(COALESCE(g.frez_code, '')) IN ('D', 'C', 'T') THEN 'Frozen (' || TRIM(g.frez_code) || ')'
        WHEN COALESCE(g.lien_amt, 0) > 0 THEN 'Lien Marked'
        WHEN COALESCE(smt.acct_status, tam.acct_status, g.active_status) = 'D' THEN 'Dormant'
        WHEN COALESCE(smt.acct_status, tam.acct_status, g.active_status) = 'I' THEN 'Inactive'
        ELSE 'Active & Clear'
    END                                                         AS overall_status
FROM tbaadm.gam g
LEFT JOIN tbaadm.smt smt
    ON g.acid = smt.acid
LEFT JOIN tbaadm.tam tam
    ON g.acid = tam.acid
WHERE g.del_flg = 'N'
  AND g.entity_cre_flg = 'Y'
  AND g.foracid = %s
  AND g.schm_type IN ('SBA', 'CAA')
ORDER BY g.sol_id, g.foracid;
"""
    cursor.execute(query, (acct,))
    row = cursor.fetchone()
    if not row:
        return False

    allowed_freeze = ("No Freeze", "Debit Freeze") if is_security else ("No Freeze",)
    return (
        row.get("entity_cre_flg") == "Y"
        and row.get("verified_status") == "Verified"
        and row.get("acct_cls_flg") == "N"
        and row.get("close_status") == "Open"
        and row.get("lien_status") == "No Lien"
        and row.get("freeze_status") in allowed_freeze
    )


@frappe.whitelist()
def verify_commission_payment_accounts():
    """Verify agent_security_account and agent_saving_account for Pending/Due Commission Payments."""
    import psycopg2.extras

    payments = frappe.get_all(
        "Commission Payment",
        filters={
            # "payment_status": ["in", ["Pending", "Due"]],
            "payment_status": ["in", ["Due"]],
            "docstatus": ["<", 2],
        },
        fields=["name", "agent_security_account", "agent_saving_account"],
    )

    checked = len(payments)
    held = 0
    if not payments:
        return {"checked": 0, "held": 0}

    batch_size = cint(
        frappe.db.get_single_value("Commission Settings", "verify_account_limit") or 100
    )
    if batch_size <= 0:
        batch_size = 100

    conn = db_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
            for i in range(0, checked, batch_size):
                batch = payments[i : i + batch_size]
                for cp in batch:
                    sec_ok = _is_finacle_account_valid(cursor, cp.agent_security_account, is_security=True)
                    sav_ok = _is_finacle_account_valid(cursor, cp.agent_saving_account)
                    if sec_ok and sav_ok:
                        frappe.db.set_value("Commission Payment", cp.name, "is_account_verified", 1)
                    else:
                        frappe.db.set_value(
                            "Commission Payment",
                            cp.name,
                            {"payment_status": "Hold", "is_account_verified": 0},
                        )
                        held += 1
                frappe.db.commit()
    finally:
        conn.close()

    return {"checked": checked, "held": held}


@frappe.whitelist()
def download_commission_hold_template():
    import os

    file_path = frappe.get_app_path(
        "banking_api",
        "banking_api",
        "doctype",
        "commission_payment",
        "commission_hold_excel.xlsx",
    )
    if not os.path.exists(file_path):
        frappe.throw(_("Template file commission_hold_excel.xlsx not found."))

    with open(file_path, "rb") as f:
        frappe.local.response.filename = "commission_hold_excel.xlsx"
        frappe.local.response.filecontent = f.read()
        frappe.local.response.type = "download"


@frappe.whitelist()
def bulk_hold_commission_payments(file_url):
    import re
    from datetime import datetime
    import openpyxl
    from frappe.utils.file_manager import get_file_path

    if not file_url:
        frappe.throw(_("Please upload an Excel file."))

    file_path = get_file_path(file_url)
    wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
    ws = wb.active

    expected_headers = [
        "Agent Code",
        "Commission Creation Date",
        "Payment Type",
        "Payment Year",
        "Payment Status",
    ]

    rows_iter = ws.iter_rows(values_only=True)
    first_row = next(rows_iter, None)
    if not first_row or [str(c).strip() if c is not None else "" for c in first_row[:5]] != expected_headers:
        wb.close()
        frappe.throw(
            _("Invalid Excel headers. Expected exact order: {0}").format(
                ", ".join(expected_headers)
            )
        )

    parsed_rows = []
    for row_idx, row in enumerate(rows_iter, start=2):
        if not row or all(c is None or str(c).strip() == "" for c in row[:5]):
            continue

        agent_code = str(row[0]).strip() if row[0] is not None else ""
        raw_date = row[1]
        payment_type = str(row[2]).strip() if row[2] is not None else ""
        raw_year = row[3]
        payment_status = str(row[4]).strip() if row[4] is not None else ""

        if not agent_code:
            wb.close()
            frappe.throw(_("Row {0}: Agent Code is required.").format(row_idx))

        if isinstance(raw_date, datetime):
            comm_date = raw_date.strftime("%Y-%m-%d")
        else:
            date_str = str(raw_date).strip() if raw_date is not None else ""
            if not re.match(r"^\d{2}-\d{2}-\d{4}$", date_str):
                wb.close()
                frappe.throw(
                    _("Row {0}: Commission Creation Date must be in dd-mm-yyyy format (e.g. 01-12-2026).").format(row_idx)
                )
            try:
                comm_date = datetime.strptime(date_str, "%d-%m-%Y").strftime("%Y-%m-%d")
            except ValueError:
                wb.close()
                frappe.throw(_("Row {0}: Invalid Commission Creation Date '{1}'.").format(row_idx, date_str))

        if payment_type not in ("Normal", "Deferred"):
            wb.close()
            frappe.throw(_("Row {0}: Payment Type must be Normal or Deferred.").format(row_idx))

        year_str = str(int(raw_year)) if isinstance(raw_year, (int, float)) and raw_year == int(raw_year) else (str(raw_year).strip() if raw_year is not None else "")
        if not re.match(r"^[1-9]$", year_str):
            wb.close()
            frappe.throw(_("Row {0}: Payment Year must be a single digit from 1 to 9.").format(row_idx))

        if payment_status != "Hold":
            wb.close()
            frappe.throw(_("Row {0}: Payment Status must be Hold.").format(row_idx))

        parsed_rows.append((row_idx, agent_code, comm_date, payment_type, int(year_str)))

    wb.close()

    if not parsed_rows:
        frappe.throw(_("No data rows found in the uploaded Excel file."))

    agent_codes = list({r[1] for r in parsed_rows})
    comm_dates = list({r[2] for r in parsed_rows})

    candidates = frappe.get_all(
        "Commission Payment",
        filters={
            "agent_code": ["in", agent_codes],
            "commission_creation_date": ["in", comm_dates],
            "payment_type": ["in", ["Normal", "Deferred"]],
            "docstatus": ["<", 2],
        },
        fields=[
            "name",
            "agent_code",
            "commission_creation_date",
            "payment_type",
            "payment_year",
            "payment_status",
            "transaction_id",
            "gl_distribution_transaction_id",
            "gl_distribution_sje",
            "agent_payment_sje",
            "payment_initiated_on",
            "paid_on",
            "cp_sje_reference",
            "cp_commission_request_reference",
        ],
    )

    paid_tracking_fields = (
        "transaction_id",
        "gl_distribution_transaction_id",
        "gl_distribution_sje",
        "agent_payment_sje",
        "payment_initiated_on",
        "paid_on",
        "cp_sje_reference",
        "cp_commission_request_reference",
    )

    lookup = {}
    for c in candidates:
        key = (
            str(c.agent_code).strip(),
            str(c.commission_creation_date),
            str(c.payment_type).strip(),
            int(c.payment_year or 0),
        )
        lookup.setdefault(key, []).append(c)

    to_update = set()
    not_found_rows = []
    skipped_paid_rows = []
    for row_idx, agent_code, comm_date, payment_type, payment_year in parsed_rows:
        matched_docs = lookup.get((agent_code, comm_date, payment_type, payment_year))
        if not matched_docs:
            not_found_rows.append(row_idx)
            continue

        for doc in matched_docs:
            is_paid_with_details = doc.payment_status == "Paid" and any(
                doc.get(f) for f in paid_tracking_fields
            )
            if is_paid_with_details:
                skipped_paid_rows.append(row_idx)
            else:
                to_update.add(doc.name)

    if to_update:
        frappe.db.sql(
            """
            UPDATE `tabCommission Payment`
            SET payment_status = 'Hold', modified = NOW(), modified_by = %s
            WHERE name IN %s
            """,
            (frappe.session.user, tuple(to_update)),
        )
        frappe.db.commit()

    return {
        "total_rows": len(parsed_rows),
        "updated_count": len(to_update),
        "not_found_count": len(not_found_rows),
        "not_found_rows": not_found_rows,
        "skipped_paid_count": len(skipped_paid_rows),
        "skipped_paid_rows": skipped_paid_rows,
    }
