resource "google_secret_manager_secret" "database_password" {
  project   = var.project_id
  secret_id = "${local.prefix}-db-password"
  labels    = local.labels

  replication {
    auto {}
  }

  depends_on = [google_project_service.apis["secretmanager.googleapis.com"]]
}

resource "google_secret_manager_secret_version" "database_password" {
  secret      = google_secret_manager_secret.database_password.id
  secret_data = random_password.database.result
}

resource "google_secret_manager_secret_iam_member" "runtime_database_password" {
  project   = var.project_id
  secret_id = google_secret_manager_secret.database_password.secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${data.google_compute_default_service_account.runtime.email}"
}

resource "google_project_iam_member" "runtime_roles" {
  for_each = toset(["roles/cloudsql.client", "roles/run.builder"])
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${data.google_compute_default_service_account.runtime.email}"

  depends_on = [google_project_service.apis]
}
