resource "google_artifact_registry_repository" "lockus" {
  project       = var.project_id
  location      = var.region
  repository_id = "lockus"
  description   = "Lockus images built by Cloud Build"
  format        = "DOCKER"
  labels        = local.labels

  depends_on = [google_project_service.apis["artifactregistry.googleapis.com"]]
}
