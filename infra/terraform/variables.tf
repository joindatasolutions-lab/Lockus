variable "project_id" {
  description = "New, isolated GCP project that holds the single Lockus environment; never an existing project."
  type        = string
  nullable    = false

  validation {
    condition = (
      can(regex("^[a-z][a-z0-9-]{4,28}[a-z0-9]$", var.project_id)) &&
      !contains(["flora-471805", "unset-project"], var.project_id)
    )
    error_message = "Use the ID of a new, isolated project; flora-471805 is forbidden."
  }
}

variable "region" {
  description = "Region shared by all resources."
  type        = string
  default     = "us-central1"
}

variable "db_tier" {
  description = "Shared core; use db-custom-1-3840 if PostgreSQL 18 rejects db-g1-small (then update infra/connection_budget.json)."
  type        = string
  default     = "db-g1-small"

  validation {
    condition     = contains(["db-g1-small", "db-custom-1-3840"], var.db_tier)
    error_message = "Choose db-g1-small or its documented fallback db-custom-1-3840."
  }
}

variable "db_high_availability" {
  description = "Regional (HA) Cloud SQL; false by default, can be turned on later without redesign."
  type        = bool
  default     = false
}

locals {
  prefix            = "lockus"
  connection_budget = jsondecode(file("${path.module}/../connection_budget.json"))
  labels = {
    application = "lockus"
    environment = "cloud"
    managed_by  = "terraform"
  }
}
variable "notification_channel_id" {
  description = "Existing Cloud Monitoring notification channel resource name."
  type        = string
  nullable    = false
}

variable "billing_account_id" {
  description = "Billing account ID, without the billingAccounts/ prefix."
  type        = string
  nullable    = false
}

variable "budget_amount" {
  description = "Monthly budget in whole currency units."
  type        = number
  default     = 100
  validation {
    condition     = var.budget_amount > 0 && floor(var.budget_amount) == var.budget_amount
    error_message = "Budget must be a positive whole number."
  }
}

variable "budget_currency" {
  description = "ISO 4217 currency for the billing budget."
  type        = string
  default     = "USD"
}

variable "webhook_latency_seconds" {
  description = "Webhook acknowledgment latency threshold, in seconds."
  type        = number
  default     = 2
}

variable "wialon_silence_duration" {
  description = "Duration without Wialon webhook requests before alerting."
  type        = string
  default     = "1800s"
}
