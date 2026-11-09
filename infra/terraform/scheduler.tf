locals {
  sweep_jobs = {
    requeue-stale-inbox   = { service = "event-worker", schedule = "*/5 * * * *" }
    requeue-stale-outbox  = { service = "messaging-worker", schedule = "*/5 * * * *" }
    requeue-stale-sending = { service = "messaging-worker", schedule = "*/5 * * * *" }
    purge-whatsapp-access = { service = "messaging-worker", schedule = "*/5 * * * *" }
    rollup-usage          = { service = "event-worker", schedule = "0 * * * *" }
    ensure-partitions     = { service = "event-worker", schedule = "0 2 * * *" }
    silence-check         = { service = "event-worker", schedule = "*/5 * * * *" }
    retention             = { service = "event-worker", schedule = "0 3 * * *" }
  }
}

resource "google_service_account" "scheduler" {
  project      = var.project_id
  account_id   = "lockus-scheduler"
  display_name = "Lockus scheduler invoker"
  depends_on   = [google_project_service.apis["iam.googleapis.com"]]
}

resource "google_cloud_run_v2_service_iam_member" "scheduler_invoker" {
  for_each = toset(["event-worker", "messaging-worker"])
  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_service.services[each.key].name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.scheduler.email}"
}

resource "google_cloud_scheduler_job" "sweeps" {
  for_each  = local.sweep_jobs
  project   = var.project_id
  region    = var.region
  name      = "${local.prefix}-${each.key}"
  schedule  = each.value.schedule
  time_zone = "Etc/UTC"

  http_target {
    http_method = "POST"
    uri         = "${google_cloud_run_v2_service.services[each.value.service].uri}/internal/sweeps/${each.key}"
    oidc_token {
      service_account_email = google_service_account.scheduler.email
      audience              = google_cloud_run_v2_service.services[each.value.service].uri
    }
  }
  depends_on = [google_project_service.apis["cloudscheduler.googleapis.com"], google_cloud_run_v2_service_iam_member.scheduler_invoker]
}
