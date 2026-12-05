resource "google_service_account" "runtime" {
  account_id   = "citiflow-runtime"
  display_name = "CitiFlow runtime"
}

resource "google_storage_bucket_iam_member" "backup_writer" {
  count  = var.backup_bucket_name == null ? 0 : 1
  bucket = google_storage_bucket.backup[0].name
  role   = "roles/storage.objectCreator"
  member = "serviceAccount:${google_service_account.runtime.email}"
}
