import json

import frappe

POLICY_NAME = "LIP-2026-V1"

PRODUCT_GL_MAP = {
	"DD": {"product_group": "DD", "variant": "Daily Deposit", "min_tenure_months": 0},
	"SMBG": {"product_group": "SMBG", "variant": "SMBG", "min_tenure_months": 0},
	"RD": {"product_group": "RD", "variant": "Recurring Deposit", "min_tenure_months": 0},
	"FD": {"product_group": "FD", "variant": "Fixed Deposit", "min_tenure_months": 12},
}

GATE_RULES = [
	{
		"gate_code": "MIN_SERVICE_MONTHS",
		"scope": "Common",
		"target_ref": "",
		"metric": "Month",
		"operator": ">=",
		"threshold_value": 3,
		"window_months": 1,
		"fail_reason_code": "SERVICE_LT_3M",
		"is_active": 1,
	},
	{
		"gate_code": "MIN_ATTENDANCE",
		"scope": "Common",
		"target_ref": "",
		"metric": "Percentage",
		"operator": ">=",
		"threshold_value": 80,
		"window_months": 1,
		"fail_reason_code": "ATTENDANCE_BELOW_80",
		"is_active": 1,
	},
	{
		"gate_code": "MIN_INSTALMENT_RD_SMBG",
		"scope": "Product",
		"target_ref": "RD,SMBG",
		"metric": "Count",
		"operator": ">=",
		"threshold_value": 3,
		"window_months": 1,
		"fail_reason_code": "INSTALMENT_LT_3",
		"is_active": 1,
	},
	{
		"gate_code": "MIN_FD_TENURE",
		"scope": "Product",
		"target_ref": "FD",
		"metric": "Month",
		"operator": ">=",
		"threshold_value": 12,
		"window_months": 1,
		"fail_reason_code": "FD_TENURE_LT_12M",
		"is_active": 1,
	},
	{
		"gate_code": "MIN_DD_D2C_RATIO",
		"scope": "Product",
		"target_ref": "DD",
		"metric": "Percentage",
		"operator": ">=",
		"threshold_value": 50,
		"window_months": 3,
		"fail_reason_code": "DD_D2C_BELOW_50",
		"is_active": 1,
	},
	{
		"gate_code": "UPLINE_EXCLUDE_BDO",
		"scope": "Role",
		"target_ref": "BDO",
		"metric": "Month",
		"operator": ">=",
		"threshold_value": 3,
		"window_months": 1,
		"fail_reason_code": "BDO_UNDER_3M_EXCLUDED",
		"is_active": 1,
	},
]

ROLE_RATE_RULES = [
	{
		"designation_code": "BDO",
		"policy_label": "Business Development Officer (BDO)",
		"eval_group": "A",
		"rule_type": "Account Mix",
		"min_total_accounts": 45,
		"min_product_group": "SMBG",
		"min_product_accounts": 40,
		"balance_product_groups": "RD,FD",
		"min_new_collection_amt": 0,
		"target_scope": "Self",
		"target_achievement_pct": 0,
		"applied_products": "RD,SMBG",
		"include_fd_old": 1,
		"new_rate_pct": 10,
		"old_rate_pct": 0.10,
		"first_instalment_only": 1,
		"hierarchy_level": 1,
		"is_active": 1,
	},
	{
		"designation_code": "BDE",
		"policy_label": "BDE Option A (Account Mix)",
		"eval_group": "A",
		"rule_type": "Account Mix",
		"min_total_accounts": 45,
		"min_product_group": "DD",
		"min_product_accounts": 40,
		"balance_product_groups": "FD",
		"min_new_collection_amt": 0,
		"target_scope": "Self",
		"target_achievement_pct": 0,
		"applied_products": "DD",
		"include_fd_old": 1,
		"new_rate_pct": 10,
		"old_rate_pct": 0.10,
		"first_instalment_only": 1,
		"hierarchy_level": 1,
		"is_active": 1,
	},
	{
		"designation_code": "BDE",
		"policy_label": "BDE Option B (New DD Collection)",
		"eval_group": "B",
		"rule_type": "New Collection",
		"min_total_accounts": 0,
		"min_product_group": "DD",
		"min_product_accounts": 0,
		"balance_product_groups": "",
		"min_new_collection_amt": 10000,
		"target_scope": "Self",
		"target_achievement_pct": 0,
		"applied_products": "DD",
		"include_fd_old": 1,
		"new_rate_pct": 10,
		"old_rate_pct": 0.10,
		"first_instalment_only": 1,
		"hierarchy_level": 1,
		"is_active": 1,
	},
	{
		"designation_code": "SMBG-TL",
		"policy_label": "SMBG Team Leader",
		"eval_group": "A",
		"rule_type": "Target Achievement",
		"target_scope": "Team",
		"target_achievement_pct": 60,
		"applied_products": "RD,SMBG",
		"include_fd_old": 1,
		"new_rate_pct": 0,
		"old_rate_pct": 0.05,
		"first_instalment_only": 0,
		"hierarchy_level": 2,
		"is_active": 1,
	},
	{
		"designation_code": "DDTL",
		"policy_label": "DD Team Leader",
		"eval_group": "A",
		"rule_type": "Target Achievement",
		"target_scope": "Team",
		"target_achievement_pct": 60,
		"applied_products": "DD",
		"include_fd_old": 1,
		"new_rate_pct": 0,
		"old_rate_pct": 0.05,
		"first_instalment_only": 0,
		"hierarchy_level": 2,
		"is_active": 1,
	},
	{
		"designation_code": "BCM",
		"policy_label": "BCM",
		"eval_group": "A",
		"rule_type": "Target Achievement",
		"target_scope": "Team",
		"target_achievement_pct": 60,
		"applied_products": "DD,RD,SMBG",
		"include_fd_old": 1,
		"new_rate_pct": 0,
		"old_rate_pct": 0.05,
		"first_instalment_only": 0,
		"hierarchy_level": 2,
		"is_active": 1,
	},
	{
		"designation_code": "DD-SM",
		"policy_label": "SM-DD / ASM-DD",
		"eval_group": "A",
		"rule_type": "Target Achievement",
		"target_scope": "Team",
		"target_achievement_pct": 60,
		"applied_products": "DD",
		"include_fd_old": 0,
		"new_rate_pct": 0,
		"old_rate_pct": 0.025,
		"first_instalment_only": 0,
		"hierarchy_level": 3,
		"is_active": 1,
	},
	{
		"designation_code": "SMBG-SM",
		"policy_label": "SMBG-SM / SMBG-ASM",
		"eval_group": "A",
		"rule_type": "Target Achievement",
		"target_scope": "Team",
		"target_achievement_pct": 60,
		"applied_products": "RD,SMBG",
		"include_fd_old": 0,
		"new_rate_pct": 0,
		"old_rate_pct": 0.025,
		"first_instalment_only": 0,
		"hierarchy_level": 3,
		"is_active": 1,
	},
	{
		"designation_code": "RCM",
		"policy_label": "Regional Channel Manager (RCM)",
		"eval_group": "A",
		"rule_type": "Target Achievement",
		"target_scope": "Team",
		"target_achievement_pct": 60,
		"applied_products": "DD,RD,SMBG",
		"include_fd_old": 0,
		"new_rate_pct": 0,
		"old_rate_pct": 0.025,
		"first_instalment_only": 0,
		"hierarchy_level": 3,
		"is_active": 1,
	},
	{
		"designation_code": "BRANCH MANAGER",
		"policy_label": "Branch Manager (BM)",
		"eval_group": "A",
		"rule_type": "Target Achievement",
		"target_scope": "Branch",
		"target_achievement_pct": 60,
		"applied_products": "BRANCH_COLLECTION",
		"include_fd_old": 1,
		"new_rate_pct": 0,
		"old_rate_pct": 0.10,
		"first_instalment_only": 0,
		"hierarchy_level": 4,
		"is_active": 1,
	},
	{
		"designation_code": "DH/ADH/CH",
		"policy_label": "DH / ADH / CH (confirm mapping)",
		"eval_group": "A",
		"rule_type": "Target Achievement",
		"target_scope": "Supervised Branches",
		"target_achievement_pct": 60,
		"applied_products": "BRANCH_COLLECTION",
		"include_fd_old": 1,
		"new_rate_pct": 0,
		"old_rate_pct": 0.025,
		"first_instalment_only": 0,
		"hierarchy_level": 5,
		"is_active": 1,
	},
	{
		"designation_code": "RM/ARM",
		"policy_label": "RM / ARM (confirm mapping)",
		"eval_group": "A",
		"rule_type": "Target Achievement",
		"target_scope": "Supervised Branches",
		"target_achievement_pct": 60,
		"applied_products": "BRANCH_COLLECTION",
		"include_fd_old": 1,
		"new_rate_pct": 0,
		"old_rate_pct": 0.025,
		"first_instalment_only": 0,
		"hierarchy_level": 5,
		"is_active": 1,
	},
]


def seed_liability_policy():
	if frappe.db.exists("Incentive Policy", POLICY_NAME):
		doc = frappe.get_doc("Incentive Policy", POLICY_NAME)
		doc.gate_rules = []
		doc.role_rate_rules = []
	else:
		doc = frappe.new_doc("Incentive Policy")
		doc.policy_name = POLICY_NAME

	doc.policy_category = "Liability"
	doc.version = "1.0"
	doc.status = "Active"
	doc.effective_from = "2026-07-01"
	doc.default_cap_basis = "Gross Monthly Salary"
	doc.enable_dedupe = 1
	doc.dedupe_keys = "customer_id,gl_code"
	doc.product_gl_map_json = json.dumps(PRODUCT_GL_MAP, indent=2)
	doc.notes = (
		"Ref: ADM/SMCCSL/Liability Incentive Policy_01/O.N-27/2026-2027 (Date: 21/07/2026). "
		"Replace placeholder GL keys in product_gl_map_json with actual Finacle GL codes."
	)

	for row in GATE_RULES:
		doc.append("gate_rules", row)

	for row in ROLE_RATE_RULES:
		doc.append("role_rate_rules", row)

	doc.save(ignore_permissions=True)
	frappe.db.commit()
	return {
		"policy": doc.name,
		"gate_rules": len(doc.gate_rules),
		"role_rate_rules": len(doc.role_rate_rules),
	}
