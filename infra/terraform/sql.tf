resource "google_sql_database_instance" "main" {
  project             = var.project_id
  name                = "${local.prefix}-db"
  region              = var.region
  database_version    = "POSTGRES_18"
  deletion_protection = true

  settings {
    edition               = "ENTERPRISE"
    tier                  = var.db_tier
    availability_type     = var.db_high_availability ? "REGIONAL" : "ZONAL"
    activation_policy     = "ALWAYS"
    disk_type             = "PD_SSD"
    disk_size             = 10
    disk_autoresize       = true
    disk_autoresize_limit = 20
    user_labels           = local.labels
    connector_enforcement = "REQUIRED"

    ip_configuration {
      ipv4_enabled = true
      # No authorized_networks blocks: only IAM-authenticated connectors can connect.
      ssl_mode = "ENCRYPTED_ONLY"
    }

    database_flags {
      name  = "max_connections"
      value = tostring(local.connection_budget.cloudsql.max_connections)
    }

    backup_configuration {
      enabled                        = true
      point_in_time_recovery_enabled = true
    }
  }

  lifecycle {
    # db_stop.sh/db_start.sh control compute cost independently of Terraform (stopping the only database takes the whole system down).
    ignore_changes = [settings[0].activation_policy]
  }

  depends_on = [google_project_service.apis["sqladmin.googleapis.com"]]
}

resource "google_sql_database" "application" {
  project  = var.project_id
  name     = "lockus"
  instance = google_sql_database_instance.main.name
}

resource "random_password" "database" {
  length      = 32
  special     = false
  min_lower   = 1
  min_upper   = 1
  min_numeric = 1
}

resource "google_sql_user" "app" {
  project  = var.project_id
  name     = "lockus_app"
  instance = google_sql_database_instance.main.name
  password = random_password.database.result
}
