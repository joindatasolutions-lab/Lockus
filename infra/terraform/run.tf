locals {
  always_on_services = ["integration-ingress", "event-worker", "messaging-worker"]
}

resource "google_cloud_run_v2_service" "services" {
  for_each = local.connection_budget.services
  project  = var.project_id
  name     = "${local.prefix}-${each.key}"
  location = var.region
  labels   = local.labels

  deletion_protection = false
  ingress             = "INGRESS_TRAFFIC_ALL"
  # No allUsers/allAuthenticatedUsers IAM grant: invocation requires authentication.

  template {
    service_account                  = data.google_compute_default_service_account.runtime.email
    max_instance_request_concurrency = each.value.concurrency

    scaling {
      # La ruta del chat de WhatsApp no tolera arranques en frio (~16 s): siempre encendida.
      min_instance_count = contains(local.always_on_services, each.key) ? 1 : 0
      max_instance_count = each.value.max_instances
    }

    containers {
      # Step 4 replaces this public sample with the single application image.
      image = "us-docker.pkg.dev/cloudrun/container/hello"
      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
        cpu_idle = true
      }
    }
  }

  lifecycle {
    ignore_changes = [
      template[0].containers[0].image,
      template[0].containers[0].env,
      template[0].volumes,
      template[0].containers[0].volume_mounts,
      client,
      client_version,
    ]
  }

  depends_on = [
    google_project_service.apis["run.googleapis.com"],
    google_project_iam_member.runtime_roles,
  ]
}
