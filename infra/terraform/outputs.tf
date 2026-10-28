output "cloudsql_instance_connection_name" {
  description = "Cloud SQL Auth Proxy and Cloud Run connection name."
  value       = google_sql_database_instance.main.connection_name
}

output "artifact_repo" {
  description = "Docker repository prefix used by deploy.sh."
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.lockus.repository_id}"
}

output "service_urls" {
  description = "Private Cloud Run services; the application image is deployed by scripts/deploy.sh (step 4)."
  value       = { for name, service in google_cloud_run_v2_service.services : name => service.uri }
}
