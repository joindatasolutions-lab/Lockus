resource "google_pubsub_topic" "topics" {
  for_each = toset([
    "lockus-inbound-events",
    "lockus-outbound-events",
    "lockus-inbound-raw",
    "lockus-dlq",
  ])
  project = var.project_id
  name    = each.value
  labels  = local.labels

  depends_on = [google_project_service.apis["pubsub.googleapis.com"]]
}
