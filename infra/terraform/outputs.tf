output "instance_name" {
  value = google_compute_instance.citiflow.name
}

output "instance_zone" {
  value = google_compute_instance.citiflow.zone
}

output "backup_bucket" {
  value = var.backup_bucket_name
}
