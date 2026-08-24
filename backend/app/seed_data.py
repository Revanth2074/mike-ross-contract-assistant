"""
Starter content for the two RAG-grounded knowledge bases. In a real
deployment, PLAYBOOK_RULES would be authored by the legal team and
PRECEDENTS would be pulled from the firm's actual contract history — this
seed is enough to make the pipeline behave correctly end-to-end and to
give the capstone evaluation something real to score against.
"""

PLAYBOOK_RULES = [
    dict(clause_type="Limitation of Liability", severity_band="high",
         rule_text="Liability must be capped at a defined multiple of fees paid (typically 12 months' fees). "
                    "Uncapped or unlimited liability for either party is a red flag requiring legal review.",
         red_flag_pattern="liabilit(?:y|ies).{0,100}(?:unlimited|uncapped|no limitation)|unlimited liability|uncapped"),
    dict(clause_type="Limitation of Liability", severity_band="medium",
         rule_text="Mutual liability caps are preferred over one-sided caps that only protect the vendor.",
         red_flag_pattern="vendor's liability shall not exceed|company shall have no liability"),
    dict(clause_type="Indemnification", severity_band="high",
         rule_text="Indemnification obligations should be mutual. One-sided indemnification (only the customer "
                    "indemnifies the vendor) shifts disproportionate risk and requires legal review.",
         red_flag_pattern="customer shall indemnify|client agrees to indemnify and hold harmless"),
    dict(clause_type="Indemnification", severity_band="medium",
         rule_text="Missing indemnification clause entirely (no IP-infringement or third-party-claim protection) "
                    "is a moderate risk that should be flagged for procurement follow-up.",
         red_flag_pattern=None),
    dict(clause_type="Termination", severity_band="medium",
         rule_text="Termination-for-convenience notice periods under 30 days are a moderate risk — insufficient "
                    "time to transition vendors or find alternatives.",
         red_flag_pattern="terminate.{0,100}(immediately|without notice|5 days|10 days|15 days)"),
    dict(clause_type="Termination", severity_band="high",
         rule_text="Silent or automatic renewal clauses without a clear opt-out notice window (60+ days) are a "
                    "high-severity trap — they lock the company into unwanted renewal terms.",
         red_flag_pattern="automatically renew|auto-renewal|shall automatically extend"),
    dict(clause_type="Payment Terms", severity_band="medium",
         rule_text="Payment terms shorter than Net 30 (e.g. Net 10, due on receipt) should be flagged for "
                    "procurement review as they deviate from standard vendor terms.",
         red_flag_pattern="due on receipt|net 10|net 15"),
    dict(clause_type="Payment Terms", severity_band="high",
         rule_text="Late-payment penalty or interest rates above 1.5% per month (18% annualized) are excessive "
                    "and should be flagged as high severity.",
         red_flag_pattern="interest.{0,20}(2%|3%|per month)"),
    dict(clause_type="Data Protection", severity_band="high",
         rule_text="Any contract involving personal or customer data must include a data-processing addendum "
                    "or equivalent data-protection clause. Its absence is a high-severity compliance risk.",
         red_flag_pattern=None),
    dict(clause_type="Data Protection", severity_band="medium",
         rule_text="Data-breach notification windows longer than 72 hours fall short of typical regulatory "
                    "expectations (e.g. GDPR) and should be flagged.",
         red_flag_pattern="notify.{0,30}(5 days|7 days|10 days|30 days)"),
    dict(clause_type="Confidentiality", severity_band="medium",
         rule_text="Confidentiality obligations that survive termination for less than 2 years are weaker than "
                    "the company's standard and should be flagged for review.",
         red_flag_pattern="survive.{0,20}(6 months|1 year)"),
    dict(clause_type="Intellectual Property", severity_band="high",
         rule_text="Work-product / IP ownership clauses that assign ownership of company-commissioned "
                    "deliverables to the vendor (rather than the company) are a high-severity risk.",
         red_flag_pattern="vendor shall own all|supplier retains ownership of all deliverables"),
    dict(clause_type="Governing Law", severity_band="medium",
         rule_text="Governing law set to a jurisdiction outside the company's standard list (or missing "
                    "entirely) should be flagged for legal review before signature.",
         red_flag_pattern=None),
    dict(clause_type="Dispute Resolution", severity_band="medium",
         rule_text="Mandatory arbitration clauses that waive the right to jury trial or class action should be "
                    "flagged so legal can assess whether that trade-off is acceptable for this deal size.",
         red_flag_pattern="waive.{0,20}(jury trial|class action)|binding arbitration"),
    dict(clause_type="Service Levels", severity_band="medium",
         rule_text="SLA commitments without a defined remedy (service credits, termination right) for missed "
                    "targets are effectively unenforceable and should be flagged.",
         red_flag_pattern=None),
    dict(clause_type="Service Levels", severity_band="low",
         rule_text="Uptime commitments below 99.5% for a production-critical vendor are below the company's "
                    "preferred baseline.",
         red_flag_pattern="99(\\.0|\\.1|\\.2|\\.3)?%\\s*uptime"),
    dict(clause_type="Insurance Requirements", severity_band="medium",
         rule_text="Vendor contracts involving on-site work or data handling should require proof of general "
                    "liability and cyber-liability insurance; its absence should be flagged.",
         red_flag_pattern=None),
    dict(clause_type="Assignment", severity_band="low",
         rule_text="Assignment clauses that let the vendor assign the contract to a third party without the "
                    "company's consent are a lower-severity but worth-flagging risk (loss of vendor control).",
         red_flag_pattern="may assign.{0,30}without.{0,20}consent"),
    dict(clause_type="Change Management", severity_band="low",
         rule_text="Absence of a defined change-order / change-request process for scope changes is a "
                    "lower-severity gap that increases scope-creep risk over the contract lifetime.",
         red_flag_pattern=None),
    dict(clause_type="Warranty", severity_band="medium",
         rule_text="Contracts disclaiming all warranties ('as-is', no implied warranties of merchantability or "
                    "fitness) shift significant risk to the company and should be flagged.",
         red_flag_pattern="as-is|no warranties.{0,20}(express or implied|of any kind)"),
]

PRECEDENTS = [
    dict(clause_type="Limitation of Liability", source="standard_template_v3",
         text="In no event shall either party's aggregate liability arising out of this Agreement exceed the "
              "total fees paid by Customer in the twelve (12) months preceding the claim, except for breaches "
              "of confidentiality or indemnification obligations."),
    dict(clause_type="Indemnification", source="standard_template_v3",
         text="Each party shall indemnify, defend, and hold harmless the other party from third-party claims "
              "arising from the indemnifying party's breach of this Agreement, gross negligence, or willful "
              "misconduct."),
    dict(clause_type="Termination", source="standard_template_v3",
         text="Either party may terminate this Agreement for convenience upon sixty (60) days' prior written "
              "notice. This Agreement shall not automatically renew without both parties' written consent at "
              "least ninety (90) days before the then-current term expires."),
    dict(clause_type="Payment Terms", source="standard_template_v3",
         text="Customer shall pay all undisputed invoiced amounts within thirty (30) days of the invoice date. "
              "Late payments accrue interest at 1.0% per month or the maximum rate permitted by law, whichever "
              "is lower."),
    dict(clause_type="Data Protection", source="standard_template_v3",
         text="Vendor shall implement and maintain commercially reasonable administrative, technical, and "
              "physical safeguards to protect Customer Data, and shall notify Customer within seventy-two (72) "
              "hours of becoming aware of any data breach affecting Customer Data."),
    dict(clause_type="Confidentiality", source="standard_template_v3",
         text="Each party's confidentiality obligations under this Agreement shall survive termination or "
              "expiration of this Agreement for a period of three (3) years."),
    dict(clause_type="Intellectual Property", source="standard_template_v3",
         text="All work product, deliverables, and materials created by Vendor specifically for Customer under "
              "this Agreement shall be owned exclusively by Customer upon full payment."),
    dict(clause_type="Service Levels", source="standard_template_v3",
         text="Vendor shall maintain a minimum of 99.9% monthly uptime for the Service. For each full percentage "
              "point below this commitment, Customer shall receive a service credit equal to 5% of that month's "
              "fees, up to a maximum of 25%."),
    dict(clause_type="Governing Law", source="standard_template_v3",
         text="This Agreement shall be governed by and construed in accordance with the laws of the State of "
              "Delaware, without regard to its conflict-of-laws principles."),
    dict(clause_type="Insurance Requirements", source="standard_template_v3",
         text="Vendor shall maintain, at its own expense, commercial general liability insurance with limits of "
              "not less than $2,000,000 per occurrence, and cyber-liability insurance of not less than "
              "$1,000,000 per occurrence, for the duration of this Agreement."),
]
