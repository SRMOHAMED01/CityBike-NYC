resource "google_compute_network" "citiflow" {
  name                    = "citiflow"
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "citiflow" {
  name                     = "citiflow"
  ip_cidr_range            = "10.40.0.0/24"
  network                  = google_compute_network.citiflow.id
  private_ip_google_access = true
}

resource "google_compute_firewall" "iap_ssh" {
  name                    = "citiflow-iap-ssh"
  network                 = google_compute_network.citiflow.id
  source_ranges           = ["35.235.240.0/20"]
  target_service_accounts = [google_service_account.runtime.email]
  allow {
    protocol = "tcp"
    ports    = ["22"]
  }
}

resource "google_compute_router" "egress" {
  name    = "citiflow"
  network = google_compute_network.citiflow.id
}

resource "google_compute_router_nat" "egress" {
  name                               = "citiflow"
  router                             = google_compute_router.egress.name
  nat_ip_allocate_option             = "AUTO_ONLY"
  source_subnetwork_ip_ranges_to_nat = "LIST_OF_SUBNETWORKS"

  subnetwork {
    name                    = google_compute_subnetwork.citiflow.id
    source_ip_ranges_to_nat = ["ALL_IP_RANGES"]
  }
}
