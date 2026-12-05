resource "google_storage_bucket" "backup" {
  count                       = var.backup_bucket_name == null ? 0 : 1
  name                        = var.backup_bucket_name
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"

  versioning {
    enabled = true
  }
}
