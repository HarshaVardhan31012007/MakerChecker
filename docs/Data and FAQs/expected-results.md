# customer_maintenance_request

| request_id | customer_id | request_status | requestor_id | requestor_name | approver_id | scenario_key | scenario_title | scenario_description |
|---|---|---|---|---|---|---|---|---|
| REQ-1001 | CUST-9001 | COMPLETED | NAC101 | Alex Rivera | NAC900 | clean-match | Clean match | All request fields match the system implemented values. |
| REQ-1002 | CUST-9002 | COMPLETED_WITH_EXCEPTION | NAC120 | Jordan Lee | NAC901 | field-mismatch | Field mismatch | Settlement routing number requested does not match the system implemented value |
| REQ-1003 | CUST-9003 | COMPLETED_WITH_EXCEPTION | NAC130 | Priya Nair | NAC902 | missing-implementation | Missing implementation | A requested field change has no corresponding system implemented event. |
| REQ-1004 | CUST-9004 | COMPLETED_WITH_EXCEPTION | NAC140 | Morgan Diaz | NAC903 | unauthorized-change | Unauthorized change | A system implemented change has no corresponding requested field change. |
| REQ-1005 | CUST-9005 | COMPLETED_WITH_EXCEPTION | NAC150 | Taylor Brooks | NAC904 | missing-evidence | Missing evidence | A field requiring supporting-document evidence has no evidence on file. |
