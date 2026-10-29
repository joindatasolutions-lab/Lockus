resource "google_billing_budget" "monthly" {
  billing_account = var.billing_account_id
  display_name    = "Lockus monthly budget"
  budget_filter {
    projects = ["projects/${data.google_project.current.number}"]
  }
  amount {
    specified_amount {
      currency_code = var.budget_currency
      units         = tostring(var.budget_amount)
    }
  }
  threshold_rules { threshold_percent = 0.5 }
  threshold_rules { threshold_percent = 0.9 }
  threshold_rules { threshold_percent = 1.0 }
}

data "google_project" "current" {
  project_id = var.project_id
}
