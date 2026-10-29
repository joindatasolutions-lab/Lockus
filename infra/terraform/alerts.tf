resource "google_logging_metric" "webhook_latency" {
  project = var.project_id
  name    = "lockus_webhook_ack_latency_seconds"
  filter  = "resource.type=\"cloud_run_revision\" AND resource.labels.service_name=\"lockus-integration-ingress\" AND httpRequest.requestUrl=~\"/webhooks/\" AND httpRequest.latency=~\"^[0-9.]+s$\""
  metric_descriptor {
    metric_kind = "DELTA"
    value_type  = "DISTRIBUTION"
    unit        = "s"
  }
  value_extractor = "REGEXP_EXTRACT(httpRequest.latency, \"^([0-9.]+)s$\")"
  bucket_options {
    explicit_buckets {
      bounds = [0.1, 0.5, 1, 2, 5, 10, 30]
    }
  }
  depends_on = [google_project_service.apis["logging.googleapis.com"]]
}

resource "google_logging_metric" "wialon_requests" {
  project    = var.project_id
  name       = "lockus_wialon_webhook_requests"
  filter     = "resource.type=\"cloud_run_revision\" AND resource.labels.service_name=\"lockus-integration-ingress\" AND httpRequest.requestUrl=~\"/webhooks/wialon/\""
  depends_on = [google_project_service.apis["logging.googleapis.com"]]
}

resource "google_pubsub_subscription" "dlq_monitor" {
  project                    = var.project_id
  name                       = "lockus-dlq-monitor"
  topic                      = google_pubsub_topic.topics["lockus-dlq"].id
  message_retention_duration = "604800s"
  expiration_policy { ttl = "" }
}

resource "google_monitoring_uptime_check_config" "readyz" {
  project      = var.project_id
  display_name = "Lockus /readyz"
  timeout      = "10s"
  period       = "60s"
  http_check {
    path         = "/readyz"
    port         = 443
    use_ssl      = true
    validate_ssl = true
    service_agent_authentication {
      type = "OIDC_TOKEN"
    }
  }
  monitored_resource {
    type = "uptime_url"
    labels = {
      project_id = var.project_id
      host       = trimprefix(google_cloud_run_v2_service.services["platform-api"].uri, "https://")
    }
  }
  depends_on = [google_project_service.apis["monitoring.googleapis.com"]]
}

resource "google_monitoring_alert_policy" "webhook_latency" {
  project               = var.project_id
  display_name          = "Lockus webhook ack latency"
  combiner              = "OR"
  notification_channels = [var.notification_channel_id]
  conditions {
    display_name = "Webhook p95 latency"
    condition_threshold {
      filter          = "resource.type=\"cloud_run_revision\" AND metric.type=\"logging.googleapis.com/user/${google_logging_metric.webhook_latency.name}\""
      comparison      = "COMPARISON_GT"
      threshold_value = var.webhook_latency_seconds
      duration        = "300s"
      aggregations {
        alignment_period   = "60s"
        per_series_aligner = "ALIGN_PERCENTILE_95"
      }
    }
  }
}

resource "google_monitoring_alert_policy" "wialon_silence" {
  project               = var.project_id
  display_name          = "Lockus Wialon silence"
  combiner              = "OR"
  notification_channels = [var.notification_channel_id]
  conditions {
    display_name = "No Wialon webhooks"
    condition_absent {
      filter   = "resource.type=\"cloud_run_revision\" AND metric.type=\"logging.googleapis.com/user/${google_logging_metric.wialon_requests.name}\""
      duration = var.wialon_silence_duration
      aggregations {
        alignment_period   = "60s"
        per_series_aligner = "ALIGN_SUM"
      }
    }
  }
}

resource "google_monitoring_alert_policy" "dlq" {
  project               = var.project_id
  display_name          = "Lockus non-empty DLQ"
  combiner              = "OR"
  notification_channels = [var.notification_channel_id]
  conditions {
    display_name = "DLQ backlog"
    condition_threshold {
      filter          = "resource.type=\"pubsub_subscription\" AND resource.labels.subscription_id=\"${google_pubsub_subscription.dlq_monitor.name}\" AND metric.type=\"pubsub.googleapis.com/subscription/num_undelivered_messages\""
      comparison      = "COMPARISON_GT"
      threshold_value = 0
      duration        = "60s"
      aggregations {
        alignment_period   = "60s"
        per_series_aligner = "ALIGN_MAX"
      }
    }
  }
}

resource "google_monitoring_alert_policy" "server_errors" {
  project               = var.project_id
  display_name          = "Lockus Cloud Run 5xx"
  combiner              = "OR"
  notification_channels = [var.notification_channel_id]
  conditions {
    display_name = "5xx responses"
    condition_threshold {
      filter          = "resource.type=\"cloud_run_revision\" AND metric.type=\"run.googleapis.com/request_count\" AND metric.labels.response_code_class=\"5xx\""
      comparison      = "COMPARISON_GT"
      threshold_value = 0
      duration        = "60s"
      aggregations {
        alignment_period   = "60s"
        per_series_aligner = "ALIGN_DELTA"
      }
    }
  }
}

resource "google_monitoring_alert_policy" "uptime" {
  project               = var.project_id
  display_name          = "Lockus readiness uptime"
  combiner              = "OR"
  notification_channels = [var.notification_channel_id]
  conditions {
    display_name = "Readiness check failed"
    condition_threshold {
      filter          = "resource.type=\"uptime_url\" AND metric.type=\"monitoring.googleapis.com/uptime_check/check_passed\" AND metric.labels.check_id=\"${google_monitoring_uptime_check_config.readyz.uptime_check_id}\""
      comparison      = "COMPARISON_GT"
      threshold_value = 1
      duration        = "60s"
      aggregations {
        alignment_period     = "60s"
        per_series_aligner   = "ALIGN_NEXT_OLDER"
        cross_series_reducer = "REDUCE_COUNT_FALSE"
        group_by_fields      = ["resource.label.host"]
      }
    }
  }
}


resource "google_cloud_run_v2_service_iam_member" "uptime_invoker" {
  project    = var.project_id
  location   = var.region
  name       = google_cloud_run_v2_service.services["platform-api"].name
  role       = "roles/run.invoker"
  member     = "serviceAccount:service-${data.google_project.current.number}@gcp-sa-monitoring-notification.iam.gserviceaccount.com"
  depends_on = [google_monitoring_uptime_check_config.readyz]
}