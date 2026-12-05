resource "google_compute_disk" "data" {
  name = "citiflow-data"
  type = "pd-balanced"
  size = var.data_disk_gb
}

resource "google_compute_instance" "citiflow" {
  name         = "citiflow"
  machine_type = var.machine_type

  boot_disk {
    initialize_params {
      image = "debian-cloud/debian-12"
      size  = 30
    }
  }

  attached_disk {
    source      = google_compute_disk.data.id
    device_name = "citiflow-data"
  }

  network_interface {
    subnetwork = google_compute_subnetwork.citiflow.id
  }

  metadata = {
    enable-oslogin = "TRUE"
  }

  service_account {
    email  = google_service_account.runtime.email
    scopes = ["cloud-platform"]
  }

  shielded_instance_config {
    enable_secure_boot = true
  }
}
