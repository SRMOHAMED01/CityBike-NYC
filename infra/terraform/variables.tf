variable "project_id" {
  description = "Authorized GCP deployment project."
  type        = string
}

variable "region" {
  description = "Region for the subnet and optional backup storage."
  type        = string
}

variable "zone" {
  description = "Compute zone inside the deployment region."
  type        = string
}

variable "machine_type" {
  description = "Compute Engine machine type for the workload."
  type        = string
  default     = "e2-standard-4"
}

variable "backup_bucket_name" {
  description = "Optional globally unique name for private application backups."
  type        = string
  default     = null
}

variable "data_disk_gb" {
  description = "Persistent data disk size in GiB."
  type        = number
  default     = 100
}
