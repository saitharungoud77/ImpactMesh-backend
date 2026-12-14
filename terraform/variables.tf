variable "project" {
  description = "Name used in every resource name and tag."
  type        = string
  default     = "impactmesh"
}

variable "region" {
  description = "AWS region for the EC2 instance, RDS and the docs bucket."
  type        = string
  default     = "ap-south-1"
}

# --- EC2 (FastAPI backend + the three mock APIs)
variable "instance_type" {
  description = "Needs about 3 GB of memory. m7i-flex.large (2 vCPU, 8 GB) is allowed on the AWS Free plan; on a Paid plan t3.medium also works."
  type        = string
  default     = "m7i-flex.large"
}

variable "root_volume_gb" {
  description = "Disk for the OS, Python packages (torch is large) and the knowledge index."
  type        = number
  default     = 30
}

variable "repo_url" {
  description = "Git URL the instance clones the code from (for a private repo use an HTTPS URL with a read-only token)."
  type        = string
}

variable "repo_branch" {
  description = "Branch or tag to deploy."
  type        = string
  default     = "main"
}

variable "ssh_cidr" {
  description = "Your IP range for SSH (for example 203.0.113.10/32). Leave null to allow no SSH: use SSM Session Manager."
  type        = string
  default     = null
}

variable "web_cidr" {
  description = "Who may open the website (ports 80 and 443, web.sh): 0.0.0.0/0 for anyone (needed for the certificate), or your IP as x.x.x.x/32. null = closed."
  type        = string
  default     = null
}

variable "web_domain" {
  description = "Domain for the HTTPS website (its DNS must point at the Elastic IP). null = <ip with dashes>.sslip.io, a free name that always points at that IP."
  type        = string
  default     = null
}

variable "key_name" {
  description = "Existing EC2 key pair name, only needed if ssh_cidr is set."
  type        = string
  default     = null
}

# --- RDS PostgreSQL
variable "db_engine_version" {
  description = "PostgreSQL major version on RDS."
  type        = string
  default     = "16"
}

variable "db_instance_class" {
  type    = string
  default = "db.t4g.micro"
}

variable "db_backup_retention_days" {
  description = "Days of automatic backups. The AWS Free plan allows at most 1; raise it (e.g. 7) on a Paid plan."
  type        = number
  default     = 1
}

variable "db_storage_type" {
  description = "gp2 is covered by the Free plan; gp3 on a Paid plan."
  type        = string
  default     = "gp2"
}

variable "db_storage_gb" {
  type    = number
  default = 20
}

variable "db_deletion_protection" {
  description = "Set true for anything other than a throwaway demo."
  type        = bool
  default     = false
}

variable "db_skip_final_snapshot" {
  description = "true deletes the database without a last snapshot on destroy (demo only)."
  type        = bool
  default     = true
}

variable "load_carsales" {
  description = "Create the carsales database, load the sample data and register it as a data source."
  type        = bool
  default     = true
}

# --- App settings (stored as SSM SecureString parameters, read by the instance at boot)
variable "admin_username" {
  description = "First admin, created by the backend on start."
  type        = string
  default     = "admin"
}

variable "admin_password" {
  description = "8+ characters, letters with numbers or symbols."
  type        = string
  sensitive   = true
}

variable "openai_api_key" {
  description = "Optional. Without it (and without Ollama) root-cause text uses a template and the chat bot is off."
  type        = string
  default     = ""
  sensitive   = true
}

variable "openai_model" {
  type    = string
  default = "gpt-4o-mini"
}

variable "cors_origins" {
  description = "Frontend address(es). Not needed when the frontend calls /api through CloudFront (same origin)."
  type        = string
  default     = "http://localhost:5173"
}
